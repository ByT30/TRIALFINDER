from __future__ import annotations

import pandas as pd

from mutation_finder_core import (
    ADVANCED_FILTER,
    API_FIELDS,
    OPEN_STATUSES,
    _is_italian_interventional_open_study,
    iter_studies_for_term,
)


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append({"url": url, "params": dict(params), "timeout": timeout})
        return FakeResponse(self.payloads.pop(0))


def make_study(nct, status="ACTIVE_NOT_RECRUITING", study_type="INTERVENTIONAL", country="Italy", eligibility="TP53 mutation is required."):
    return {
        "protocolSection": {
            "identificationModule": {"nctId": nct, "briefTitle": f"{nct} TP53 study"},
            "statusModule": {"overallStatus": status},
            "designModule": {"studyType": study_type},
            "eligibilityModule": {"eligibilityCriteria": eligibility},
            "contactsLocationsModule": {
                "locations": [{"facility": "Hospital", "city": "Milan", "country": country, "status": "ACTIVE_NOT_RECRUITING"}]
            },
        }
    }


def test_open_statuses_include_active_not_recruiting_and_suspended_but_exclude_closed():
    assert "ACTIVE_NOT_RECRUITING" in OPEN_STATUSES
    assert "SUSPENDED" in OPEN_STATUSES
    assert "RECRUITING" in OPEN_STATUSES
    assert "NOT_YET_RECRUITING" in OPEN_STATUSES
    assert "ENROLLING_BY_INVITATION" in OPEN_STATUSES
    assert "COMPLETED" not in OPEN_STATUSES
    assert "TERMINATED" not in OPEN_STATUSES
    assert "WITHDRAWN" not in OPEN_STATUSES
    assert "UNKNOWN" not in OPEN_STATUSES


def test_iter_studies_for_term_passes_country_and_interventional_filters_and_paginates():
    page1 = {
        "totalCount": 3,
        "studies": [{"protocolSection": {"identificationModule": {"nctId": "NCT00000001"}}}],
        "nextPageToken": "next-page-token",
    }
    page2 = {
        "studies": [
            {"protocolSection": {"identificationModule": {"nctId": "NCT00000002"}}},
            {"protocolSection": {"identificationModule": {"nctId": "NCT00000003"}}},
        ]
    }
    fake = FakeSession([page1, page2])

    pages = list(iter_studies_for_term(
        "TP53", statuses=OPEN_STATUSES, page_size=1, session=fake, request_pause=0
    ))

    assert len(pages) == 2
    assert [len(page[0]) for page in pages] == [1, 2]
    assert pages[0][1:] == (1, 3, 3)
    assert pages[1][1:] == (2, 3, 3)
    assert len(fake.calls) == 2
    first_params = fake.calls[0]["params"]
    second_params = fake.calls[1]["params"]
    assert first_params["filter.overallStatus"] == ",".join(OPEN_STATUSES)
    assert first_params["filter.advanced"] == ADVANCED_FILTER
    assert "AREA[StudyType]INTERVENTIONAL" in first_params["filter.advanced"]
    assert 'AREA[LocationCountry]"Italy"' in first_params["filter.advanced"]
    assert first_params["fields"] == ",".join(API_FIELDS)
    assert second_params["pageToken"] == "next-page-token"


def test_iter_studies_for_term_stops_only_when_no_next_page_token():
    fake = FakeSession([{"totalCount": 1, "studies": []}])
    pages = list(iter_studies_for_term("TP53", statuses=OPEN_STATUSES, session=fake, request_pause=0))
    assert len(pages) == 1
    assert pages[0][0] == []


def test_local_study_filter_requires_open_interventional_and_italian_site():
    assert _is_italian_interventional_open_study(make_study("NCT1"), OPEN_STATUSES)
    assert not _is_italian_interventional_open_study(make_study("NCT2", country="France"), OPEN_STATUSES)
    assert not _is_italian_interventional_open_study(make_study("NCT3", study_type="OBSERVATIONAL"), OPEN_STATUSES)
    assert not _is_italian_interventional_open_study(make_study("NCT4", status="COMPLETED"), OPEN_STATUSES)


def test_search_mutations_includes_only_italian_interventional_open_trials(monkeypatch):
    import mutation_finder_core as core

    studies = [
        make_study("NCT00000011", status="ACTIVE_NOT_RECRUITING", country="Italy"),
        make_study("NCT00000012", status="RECRUITING", country="France"),
        make_study("NCT00000013", status="RECRUITING", country="Italy", study_type="OBSERVATIONAL"),
        make_study("NCT00000014", status="COMPLETED", country="Italy"),
    ]
    fake = FakeSession([{"totalCount": len(studies), "studies": studies}])
    monkeypatch.setattr(core, "build_api_session", lambda: fake)

    variants = pd.DataFrame([{
        "gene": "TP53", "cdna": "c.524G>A", "protein": "p.Arg175His (R175H)",
        "classification": "Pathogenic", "escat": "IIIB", "vaf": "20%",
    }])
    results, summary = core.search_mutations(variants, statuses=OPEN_STATUSES, request_pause=0)

    assert summary["studies_retrieved"] == 1
    assert len(results) == 1
    assert results[0]["NCT ID"] == "NCT00000011"
    assert results[0]["Stato"] == "ACTIVE_NOT_RECRUITING"
    assert results[0]["Tipologia studio"] == "INTERVENTIONAL"
    from mutation_finder_core import result_rows_for_export
    exported = result_rows_for_export(results)[0]
    assert exported["Paesi dei centri"] == "Italy"
    assert exported["Città dei centri"] == "Milan"
    assert "Hospital" in exported["Centri (max 10)"]
    assert "Milan" not in exported["Centri (max 10)"]
    assert "Sponsor" not in exported
    assert summary["country_filter"] == "Italy"
    assert summary["study_type_filter"] == "INTERVENTIONAL"
    assert summary["query_errors"] == []


def test_export_lists_only_italian_locations():
    from mutation_finder_core import _metadata, result_rows_for_export

    study = make_study("NCT00000021", country="Italy")
    study["protocolSection"]["contactsLocationsModule"]["locations"].extend([
        {"facility": "Hospital Rome", "city": "Rome", "country": "Italy", "status": "RECRUITING"},
        {"facility": "Hospital Paris", "city": "Paris", "country": "France", "status": "RECRUITING"},
    ])
    metadata = _metadata(study)
    assert len(metadata["locations"]) == 2
    assert all(location["country"] == "Italy" for location in metadata["locations"])
    flattened = result_rows_for_export([metadata])[0]
    assert flattened["Paesi dei centri"] == "Italy"
    assert flattened["Città dei centri"] == "Milan; Rome"
    assert "Paris" not in flattened["Centri (max 10)"]
    assert "Hospital Rome" in flattened["Centri (max 10)"]


def test_custom_status_selection_can_limit_search_to_selected_open_states():
    selected = ["RECRUITING", "SUSPENDED"]
    assert _is_italian_interventional_open_study(
        make_study("NCT1", status="RECRUITING"), selected
    )
    assert _is_italian_interventional_open_study(
        make_study("NCT2", status="SUSPENDED"), selected
    )
    assert not _is_italian_interventional_open_study(
        make_study("NCT3", status="ACTIVE_NOT_RECRUITING"), selected
    )

def test_iter_studies_for_term_passes_only_selected_statuses_to_api():
    selected = ["RECRUITING", "SUSPENDED"]
    fake = FakeSession([{"totalCount": 0, "studies": []}])
    list(iter_studies_for_term(
        "TP53", statuses=selected, session=fake, request_pause=0
    ))
    assert fake.calls[0]["params"]["filter.overallStatus"] == "RECRUITING,SUSPENDED"
