import json

import pytest

from pathology_matching import (
    ALL_PATHOLOGY_LABELS,
    PATHOLOGY_CATEGORIES,
    _build_prompt,
    _evidence_is_literal,
    _extract_response_text,
    analyze_pathology,
    build_unique_trial_payloads,
)


def _sample_results():
    payload = {
        "title": "A study of intrahepatic cholangiocarcinoma",
        "conditions": "Cholangiocarcinoma; Biliary Tract Cancer",
        "brief_summary": "Study in participants with advanced biliary tract cancer.",
        "detailed_description": "The study includes patients with intrahepatic disease.",
        "eligibility_criteria": "Histologically confirmed cholangiocarcinoma.",
        "interventions": "Investigational drug",
    }
    return [
        {"NCT ID": "NCT00000001", "Titolo": "Study 1", "Patologie": "Cholangiocarcinoma", "Interventi": "Drug A", "_ai_payload": payload, "Gene": "TP53"},
        {"NCT ID": "NCT00000001", "Titolo": "Study 1", "Patologie": "Cholangiocarcinoma", "Interventi": "Drug A", "_ai_payload": payload, "Gene": "KRAS"},
        {"NCT ID": "NCT00000002", "Titolo": "Study 2", "Patologie": "Biliary Tract Cancer", "Interventi": "Drug B", "_ai_payload": {**payload, "title": "Study 2"}, "Gene": "KRAS"},
    ]


def test_build_unique_trial_payloads_deduplicates_by_nct():
    trials = build_unique_trial_payloads(_sample_results())
    assert len(trials) == 2
    assert {x["nct_id"] for x in trials} == {"NCT00000001", "NCT00000002"}


def test_build_payload_truncates_long_sections():
    row = {"NCT ID": "NCT00000003", "_ai_payload": {"detailed_description": "a" * 5000}}
    payload = build_unique_trial_payloads([row])[0]
    assert len(payload["detailed_description"]) <= 3520
    assert "testo abbreviato" in payload["detailed_description"]


def test_prompt_defines_distinct_pathology_categories():
    prompt = _build_prompt("Small-duct intrahepatic cholangiocarcinoma", build_unique_trial_payloads(_sample_results()))
    for category in PATHOLOGY_CATEGORIES:
        assert category in prompt
    assert "Non omettere studi" in prompt


def test_extract_response_text_reads_gemini_interaction_step():
    payload = {"steps": [{"type": "model_output", "content": [{"type": "text", "text": '{"matches": []}'}]}]}
    assert _extract_response_text(payload) == '{"matches": []}'


def test_extract_response_text_reads_gemini_candidate_compatibility_shape():
    payload = {"candidates": [{"content": {"parts": [{"text": '{"matches": []}'}]}}]}
    assert _extract_response_text(payload) == '{"matches": []}'


def test_extract_response_text_rejects_empty_response():
    with pytest.raises(ValueError):
        _extract_response_text({"candidates": []})


def test_literal_evidence_validation():
    trial = {"title": "A study of intrahepatic cholangiocarcinoma", "conditions": "Biliary tract cancer"}
    assert _evidence_is_literal("intrahepatic cholangiocarcinoma", trial)
    assert not _evidence_is_literal("small-duct cancer", trial)


class _MockResponse:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data

    def raise_for_status(self):
        return None


class _MockSession:
    def __init__(self, data):
        self.data = data
        self.calls = []

    def post(self, url, headers, json, timeout):
        self.calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _MockResponse(self.data)


def test_analyze_pathology_calls_gemini_once_per_batch_and_maps_by_nct():
    response_json = {
        "candidates": [{"content": {"parts": [{"text": json.dumps({"matches": [
            {
                "nct_id": "NCT00000001",
                "category": "Equivalente",
                "rationale": "Lo studio include il colangiocarcinoma intraepatico.",
                "evidence": "intrahepatic cholangiocarcinoma",
                "evidence_section": "Titolo",
            },
            {
                "nct_id": "NCT00000002",
                "category": "Correlata",
                "rationale": "La condizione è più ampia.",
                "evidence": "Biliary Tract Cancer",
                "evidence_section": "Conditions",
            },
        ]})}]}}]
    }
    session = _MockSession(response_json)
    mapping, errors = analyze_pathology(
        pathology="Colangiocarcinoma intraepatico a piccoli dotti",
        results=_sample_results(),
        api_key="test-key",
        pause_seconds=0,
        session=session,
    )
    assert not errors
    assert len(session.calls) == 1
    assert mapping["NCT00000001"]["Matching istopatologico"] == "Equivalente"
    assert mapping["NCT00000002"]["Matching istopatologico"] == "Correlata"
    assert mapping["NCT00000001"]["Evidenza AI"] == "intrahepatic cholangiocarcinoma"
    assert session.calls[0]["headers"]["x-goog-api-key"] == "test-key"
    assert session.calls[0]["url"].endswith("/v1beta/interactions")
    assert session.calls[0]["json"]["model"] == "gemini-3.8-flash"
    assert session.calls[0]["json"]["store"] is False
    assert session.calls[0]["json"]["response_format"]["mime_type"] == "application/json"


def test_analyze_pathology_marks_missing_model_items_as_not_evaluated():
    response_json = {"candidates": [{"content": {"parts": [{"text": json.dumps({"matches": []})}]}}]}
    session = _MockSession(response_json)
    mapping, errors = analyze_pathology("Cholangiocarcinoma", _sample_results(), "key", pause_seconds=0, session=session)
    assert not errors
    assert set(mapping) == {"NCT00000001", "NCT00000002"}
    assert all(v["Matching istopatologico"] == "Non valutato" for v in mapping.values())
    assert "Non valutato" in ALL_PATHOLOGY_LABELS


def test_analyze_pathology_marks_rate_limited_batch_as_not_evaluated():
    class RateLimited:
        status_code = 429
        def post(self, *args, **kwargs):
            return self
        def json(self):
            return {"error": {"message": "quota exceeded"}}
        def raise_for_status(self):
            return None
    session = RateLimited()
    mapping, errors = analyze_pathology("Cholangiocarcinoma", _sample_results(), "key", pause_seconds=0, session=session)
    assert len(errors) == 1
    assert all(v["Matching istopatologico"] == "Non valutato" for v in mapping.values())
    assert "HTTP 429" in errors[0]["errore"]


def test_analyze_pathology_requires_query_and_key():
    with pytest.raises(ValueError, match="diagnosi"):
        analyze_pathology("", _sample_results(), "key", pause_seconds=0)
    with pytest.raises(ValueError, match="Chiave"):
        analyze_pathology("Cholangiocarcinoma", _sample_results(), "", pause_seconds=0)


def test_private_ai_payload_is_not_included_in_export_rows():
    from mutation_finder_core import result_rows_for_export

    rows = [{
        "NCT ID": "NCT00000001",
        "Gene": "TP53",
        "_ai_payload": {"eligibility_criteria": "internal text"},
        "locations": [{"facility": "Ospedale Test", "city": "Milano", "country": "Italy", "status": "RECRUITING"}],
    }]
    exported = result_rows_for_export(rows)
    assert len(exported) == 1
    assert "_ai_payload" not in exported[0]
    assert "eligibility_criteria" not in str(exported[0])
