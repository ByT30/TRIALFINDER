"""AI-assisted pathology matching for trials already retrieved by Mutation Finder.

This module does not query ClinicalTrials.gov. It sends only the already retrieved
trial text and the user-entered pathology to the Gemini API, then validates and
normalizes the returned classifications.
"""
from __future__ import annotations

import json
import re
import time
from typing import Callable

import requests

GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
BATCH_SIZE = 5
BATCH_PAUSE_SECONDS = 4.0

PATHOLOGY_CATEGORIES = [
    "Equivalente",
    "Molto affine",
    "Correlata",
    "Non identificata",
]
ALL_PATHOLOGY_LABELS = PATHOLOGY_CATEGORIES + ["Non valutato"]

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "matches": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "nct_id": {"type": "STRING"},
                    "category": {"type": "STRING", "enum": PATHOLOGY_CATEGORIES},
                    "rationale": {"type": "STRING"},
                    "evidence": {"type": "STRING"},
                    "evidence_section": {"type": "STRING"},
                },
                "required": ["nct_id", "category", "rationale", "evidence", "evidence_section"],
            },
        }
    },
    "required": ["matches"],
}


def _limit_text(value: object, max_chars: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if len(text) > max_chars:
        return text[:max_chars].rsplit(" ", 1)[0] + " [testo abbreviato]"
    return text


def build_unique_trial_payloads(results: list[dict]) -> list[dict]:
    """Return one compact pathology payload for each unique NCT ID."""
    by_nct: dict[str, dict] = {}
    for row in results or []:
        nct_id = str(row.get("NCT ID", "")).strip()
        if not nct_id or nct_id in by_nct:
            continue
        raw = row.get("_ai_payload", {}) or {}
        by_nct[nct_id] = {
            "nct_id": nct_id,
            "title": _limit_text(raw.get("title") or row.get("Titolo", ""), 600),
            "conditions": _limit_text(raw.get("conditions") or row.get("Patologie", ""), 1200),
            "brief_summary": _limit_text(raw.get("brief_summary", ""), 2500),
            "detailed_description": _limit_text(raw.get("detailed_description", ""), 3500),
            "eligibility_criteria": _limit_text(raw.get("eligibility_criteria", ""), 4500),
            "interventions": _limit_text(raw.get("interventions") or row.get("Interventi", ""), 1500),
        }
    return list(by_nct.values())


def _build_prompt(pathology: str, trials: list[dict]) -> str:
    trials_json = json.dumps(trials, ensure_ascii=False, separators=(",", ":"))
    return f"""Sei un assistente che classifica la relazione ISTOPATOLOGICA tra una diagnosi fornita e studi clinici già recuperati.

DIAGNOSI DI RIFERIMENTO:
{pathology}

STUDI DA CLASSIFICARE (JSON):
{trials_json}

Per ciascuno studio restituisci una sola categoria:
- Equivalente: la patologia dello studio è la stessa diagnosi, un sinonimo riconosciuto o una denominazione sostanzialmente equivalente.
- Molto affine: lo studio riguarda un sottotipo, una variante istologica o una forma strettamente correlata, ma non perfettamente equivalente.
- Correlata: lo studio indica una categoria oncologica più ampia che può comprendere la diagnosi, oppure una patologia chiaramente correlata ma non equivalente.
- Non identificata: il testo disponibile non supporta una relazione istopatologica riconoscibile.

ISTRUZIONI:
1. Valuta ogni NCT ID separatamente. Non omettere studi.
2. Usa soprattutto conditions, titolo, sintesi e descrizione. Consulta criteri di eleggibilità e interventi come contesto aggiuntivo.
3. Non classificare come equivalente una categoria più ampia. Per esempio, una categoria tumorale d'organo o di distretto può essere soltanto "Correlata" se non specifica il sottotipo.
4. Non dedurre una relazione solo dal trattamento o dal gene. La classificazione deve essere supportata dal testo dello studio.
5. Non valutare l'eleggibilità del paziente e non formulare raccomandazioni terapeutiche.
6. Fornisci una motivazione breve e concreta in italiano.
7. "evidence" deve contenere una breve citazione letterale copiata dal testo dello studio, senza modificarla. Se non trovi una frase che supporti la classificazione, restituisci stringa vuota. "evidence_section" deve indicare una tra: Conditions, Titolo, Sintesi, Descrizione, Criteri di eleggibilità, Interventi oppure vuoto.
8. Rispetta esattamente ogni NCT ID fornito. Non inventare trial o informazioni.
"""


def _extract_response_text(payload: dict) -> str:
    # Current Gemini Interactions REST response: output_text may be supplied
    # directly by some SDK surfaces, while REST returns model_output steps.
    direct_text = payload.get("output_text")
    text_parts = [str(direct_text)] if direct_text else []
    for step in payload.get("steps", []) or []:
        if step.get("type") != "model_output":
            continue
        for part in step.get("content", []) or []:
            if part.get("type") == "text" and part.get("text"):
                text_parts.append(str(part["text"]))
    # Compatibility with the GenerateContent response shape for easier testing
    # and resilience if Google exposes the same model through that endpoint.
    for candidate in payload.get("candidates", []) or []:
        parts = ((candidate.get("content") or {}).get("parts") or [])
        text_parts.extend(str(part.get("text", "")) for part in parts if part.get("text"))
    text = "\n".join(part for part in text_parts if part).strip()
    if not text:
        raise ValueError("Gemini ha restituito una risposta vuota o non completata.")
    # Defensive handling in case the service wraps JSON in a Markdown fence.
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    return text.strip()


def _call_gemini(
    pathology: str,
    trials: list[dict],
    api_key: str,
    timeout: tuple[int, int] = (15, 120),
    session=None,
) -> list[dict]:
    http = session or requests
    body = {
        "model": GEMINI_MODEL,
        "input": _build_prompt(pathology, trials),
        "store": False,
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": RESPONSE_SCHEMA,
        },
    }
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    response = http.post(GEMINI_ENDPOINT, headers=headers, json=body, timeout=timeout)
    if response.status_code == 429:
        raise RuntimeError("Limite gratuito Gemini raggiunto (HTTP 429). Attendi il ripristino della quota e ripeti l'analisi.")
    if response.status_code in (401, 403):
        raise RuntimeError("Gemini ha rifiutato la chiave API (HTTP {}). Verifica GEMINI_API_KEY nelle Secrets di Streamlit.".format(response.status_code))
    if response.status_code == 404:
        raise RuntimeError(f"Modello Gemini non disponibile (HTTP 404): {GEMINI_MODEL}. Verifica il modello abilitato per la tua API key.")
    response.raise_for_status()
    raw = _extract_response_text(response.json())
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Risposta Gemini non interpretabile come JSON: {exc}") from exc
    matches = parsed.get("matches")
    if not isinstance(matches, list):
        raise ValueError("Risposta Gemini priva dell'elenco 'matches'.")
    return matches


def _evidence_is_literal(evidence: str, trial: dict) -> bool:
    if not evidence:
        return False
    source = "\n".join(str(trial.get(k, "")) for k in (
        "title", "conditions", "brief_summary", "detailed_description", "eligibility_criteria", "interventions"
    ))
    return evidence.casefold() in source.casefold()


def analyze_pathology(
    pathology: str,
    results: list[dict],
    api_key: str,
    progress_callback: Callable[[int, int, str], None] | None = None,
    batch_size: int = BATCH_SIZE,
    pause_seconds: float = BATCH_PAUSE_SECONDS,
    session=None,
) -> tuple[dict[str, dict], list[dict]]:
    """Classify all unique already-retrieved trials; never queries ClinicalTrials.gov."""
    pathology = str(pathology or "").strip()
    if not pathology:
        raise ValueError("Inserisci una diagnosi istopatologica.")
    if not api_key:
        raise ValueError("Chiave Gemini API mancante.")

    trials = build_unique_trial_payloads(results)
    if not trials:
        raise ValueError("Non ci sono studi recuperati da analizzare.")

    by_nct: dict[str, dict] = {}
    errors: list[dict] = []
    total_batches = (len(trials) + batch_size - 1) // batch_size

    for batch_idx in range(total_batches):
        batch = trials[batch_idx * batch_size:(batch_idx + 1) * batch_size]
        expected_ids = {item["nct_id"] for item in batch}
        try:
            returned = _call_gemini(pathology, batch, api_key, session=session)
            batch_map: dict[str, dict] = {}
            for item in returned:
                nct_id = str(item.get("nct_id", "")).strip()
                if nct_id not in expected_ids:
                    continue
                category = str(item.get("category", "")).strip()
                if category not in PATHOLOGY_CATEGORIES:
                    category = "Non identificata"
                evidence = str(item.get("evidence", "")).strip()
                trial = next(x for x in batch if x["nct_id"] == nct_id)
                if evidence and not _evidence_is_literal(evidence, trial):
                    evidence = ""
                batch_map[nct_id] = {
                    "Matching istopatologico": category,
                    "Motivazione AI": str(item.get("rationale", "")).strip(),
                    "Evidenza AI": evidence,
                    "Sezione evidenza": str(item.get("evidence_section", "")).strip(),
                }
            for nct_id in expected_ids:
                if nct_id in batch_map:
                    by_nct[nct_id] = batch_map[nct_id]
                else:
                    by_nct[nct_id] = {
                        "Matching istopatologico": "Non valutato",
                        "Motivazione AI": "Nessuna classificazione restituita per questo studio; ripetere l'analisi.",
                        "Evidenza AI": "",
                        "Sezione evidenza": "",
                    }
        except Exception as exc:
            message = str(exc)
            errors.append({
                "batch": batch_idx + 1,
                "studi": ", ".join(sorted(expected_ids)),
                "errore": message,
            })
            for nct_id in expected_ids:
                by_nct[nct_id] = {
                    "Matching istopatologico": "Non valutato",
                    "Motivazione AI": f"Analisi non completata: {message}",
                    "Evidenza AI": "",
                    "Sezione evidenza": "",
                }
            # A quota/authentication failure is unlikely to resolve in later batches.
            if any(code in message for code in ("HTTP 400", "HTTP 429", "HTTP 401", "HTTP 403", "HTTP 404")) or "400 Client Error" in message:
                for remaining in trials[(batch_idx + 1) * batch_size:]:
                    by_nct[remaining["nct_id"]] = {
                        "Matching istopatologico": "Non valutato",
                        "Motivazione AI": "Analisi non eseguita perché l'API ha restituito un errore in un batch precedente.",
                        "Evidenza AI": "",
                        "Sezione evidenza": "",
                    }
                break

        if progress_callback:
            progress_callback(batch_idx + 1, total_batches, batch[-1]["nct_id"])
        if pause_seconds and batch_idx + 1 < total_batches:
            time.sleep(pause_seconds)

    return by_nct, errors
