"""Core functions for Mutation Finder (ClinicalTrials.gov API v2).

This module deliberately uses deterministic text matching rather than an LLM.
It is a discovery/pre-screening aid, not an eligibility decision system.
"""
from __future__ import annotations

import re
import time
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_BASE = "https://clinicaltrials.gov/api/v2"
API_STUDIES = f"{API_BASE}/studies"

# Stati non conclusi inclusi nella ricerca. UNKNOWN è escluso: ClinicalTrials.gov
# considera gli studi con stato sconosciuto come studi chiusi. SUSPENDED è incluso
# separatamente perché lo studio potrebbe riprendere, pur non reclutando al momento.
OPEN_STATUSES = [
    "RECRUITING",
    "NOT_YET_RECRUITING",
    "ENROLLING_BY_INVITATION",
    "ACTIVE_NOT_RECRUITING",
    "SUSPENDED",
]

PAGE_SIZE = 100
COUNTRY_FILTER = "Italy"
STUDY_TYPE_FILTER = "INTERVENTIONAL"
ADVANCED_FILTER = 'AREA[StudyType]INTERVENTIONAL AND AREA[LocationCountry]"Italy"'
REQUEST_TIMEOUT = (10, 60)
REQUEST_PAUSE_SECONDS = 0.08

# Campi necessari per il matching e per il report: evitare di scaricare l'intero
# record (che può contenere moduli di risultati molto voluminosi).
API_FIELDS = [
    "NCTId", "BriefTitle", "OfficialTitle", "Acronym", "OverallStatus",
    "Phase", "StudyType", "Condition", "BriefSummary", "DetailedDescription",
    "EligibilityCriteria", "InterventionName", "InterventionDescription",
    "InterventionOtherName", "PrimaryOutcomeMeasure", "PrimaryOutcomeDescription",
    "SecondaryOutcomeMeasure", "SecondaryOutcomeDescription",
    "LastUpdatePostDate", "StudyFirstPostDate", "LocationFacility",
    "LocationCity", "LocationCountry", "LocationStatus",
]

STATUS_LABELS = {
    "RECRUITING": "In reclutamento",
    "NOT_YET_RECRUITING": "Non ancora in reclutamento",
    "ACTIVE_NOT_RECRUITING": "Attivo, non arruolante",
    "ENROLLING_BY_INVITATION": "Arruolamento su invito",
    "SUSPENDED": "Sospeso temporaneamente",
    "TERMINATED": "Terminato",
    "COMPLETED": "Completato",
    "WITHDRAWN": "Ritirato",
    "UNKNOWN": "Stato sconosciuto (escluso)",
}

AA3_TO_1 = {
    "Ala": "A", "Arg": "R", "Asn": "N", "Asp": "D", "Cys": "C",
    "Gln": "Q", "Glu": "E", "Gly": "G", "His": "H", "Ile": "I",
    "Leu": "L", "Lys": "K", "Met": "M", "Phe": "F", "Pro": "P",
    "Ser": "S", "Thr": "T", "Trp": "W", "Tyr": "Y", "Val": "V",
    "Ter": "*", "Stop": "*",
}

HEADER_ALIASES = {
    "gene": {"gene", "genesymbol", "symbol", "genename"},
    "cdna": {
        "variantecdna", "variantacdna", "cdna", "cdnavariant", "hgvs_c",
        "hgvs_coding", "codingvariant", "variantcoding",
    },
    "protein": {
        "varianteaminoacidica", "varianteaminoacidica", "proteinvariant",
        "aminoacidvariant", "protein", "hgvs_p", "hgvsprotein",
    },
    "vaf": {"frequenzaallelica", "vaf", "allelefrequency", "variantallelefrequency"},
    "classification": {"classificazione", "classification", "clinicalsignificance", "pathogenicity"},
    "escat": {"escat", "escatclassification", "escatlevel"},
}


@dataclass
class SearchProgress:
    completed: int
    total: int
    current_term: str
    studies_found: int
    page_number: int = 0
    page_total: int = 0
    term_total: int = 0


def _get(d: dict, *path: str, default=None):
    cur: Any = d
    for key in path:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return default if cur is None else cur


def canonical_header(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def normalize_input_columns(df):
    """Rename common Italian/English headers to canonical internal names."""
    import pandas as pd

    if df is None or df.empty:
        raise ValueError("Il file non contiene righe.")

    aliases_to_canonical = {
        alias: canonical
        for canonical, aliases in HEADER_ALIASES.items()
        for alias in aliases | {canonical}
    }
    rename = {}
    for col in df.columns:
        key = canonical_header(col)
        if key in aliases_to_canonical:
            rename[col] = aliases_to_canonical[key]
    result = df.rename(columns=rename).copy()

    if "gene" not in result.columns:
        raise ValueError("Non trovo la colonna Gene. Controlla l'intestazione del file.")

    for col in ["cdna", "protein", "vaf", "classification", "escat"]:
        if col not in result.columns:
            result[col] = ""

    result = result[["gene", "cdna", "protein", "vaf", "classification", "escat"]]
    result = result.fillna("")
    for col in result.columns:
        result[col] = result[col].astype(str).str.strip()
    result = result[(result != "").any(axis=1)].reset_index(drop=True)

    # This version searches genes and sequence variants only. TMB-H is a
    # tumor-level biomarker, not a gene, and is intentionally excluded.
    normalized_gene = result["gene"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    result = result[~normalized_gene.isin({"TMB", "TMBH", "TMBHIGH"})].reset_index(drop=True)
    if result.empty:
        raise ValueError("Non ho trovato geni da ricercare. TMB-H non è incluso in questa versione.")
    return result


def _three_to_one_protein(text: str) -> str:
    """Convert common three-letter HGVS protein notation to one-letter form."""
    out = text
    for aa3, aa1 in AA3_TO_1.items():
        out = re.sub(rf"(?<![A-Za-z]){aa3}(?=\d|[a-z]|$)", aa1, out)
    # HGVS frameshift termination notation variants.
    out = re.sub(r"(?i)fsTer", "fs*", out)
    out = re.sub(r"(?i)Ter", "*", out)
    out = re.sub(r"(?i)Stop", "*", out)
    return out


def variant_aliases(protein: str, cdna: str) -> list[str]:
    """Return independent cDNA/protein variant terms for local text matching.

    For a protein cell such as ``p.Arg1534Ter (R1534*)``, retain the canonical
    HGVS form, generate its one-letter HGVS equivalent, and extract the
    parenthetical shorthand as a separate term without the parentheses.
    The API query itself still uses gene symbols only; these aliases are
    searched locally in the retrieved study text.
    """
    aliases: list[str] = []
    protein_text = str(protein or "").strip()
    cdna_text = str(cdna or "").strip()

    # Canonical three-letter protein HGVS notation.
    protein_match = re.search(r"(?i)p\.[A-Za-z0-9_*]+", protein_text)
    if protein_match:
        canonical_protein = protein_match.group(0)
        aliases.append(canonical_protein)
        converted = _three_to_one_protein(canonical_protein)
        if converted and converted.casefold() != canonical_protein.casefold():
            aliases.append(converted)

    # Each parenthetical notation is a separate alias. The captured content
    # does not contain the enclosing parentheses, so the search term is e.g.
    # R1534*, not (R1534*). Keep short forms too: the user explicitly wants
    # the exact notation used in trial records to be discoverable.
    for parenthetical in re.findall(r"\(([^()]*)\)", protein_text):
        shorthand = parenthetical.strip()
        if shorthand:
            # Remove any accidental nested bracket characters and whitespace,
            # but otherwise preserve the notation exactly as supplied.
            shorthand = shorthand.strip("()[]{} \t\r\n")
            if shorthand:
                aliases.append(shorthand)
                # If the shorthand is unprefixed (e.g. R1534*), also allow the
                # common HGVS form (e.g. p.R1534*) in trial records.
                if not shorthand.casefold().startswith("p."):
                    aliases.append(f"p.{shorthand}")

    cdna_match = re.search(r"(?i)c\.[A-Za-z0-9_>+\-*]+", cdna_text)
    if cdna_match:
        aliases.append(cdna_match.group(0))

    unique: list[str] = []
    seen: set[str] = set()
    for alias in aliases:
        # Defensive guarantee: enclosing parentheses are never part of a term.
        alias = alias.strip().strip("()")
        if not alias:
            continue
        key = alias.casefold()
        if key not in seen:
            unique.append(alias)
            seen.add(key)
    return unique


def _contains_phrase(text: str, phrase: str) -> bool:
    """Conservative text match: punctuation-insensitive, token-boundary aware."""
    if not text or not phrase:
        return False
    # First try an exact, case-insensitive substring.
    if phrase.casefold() in text.casefold():
        return True
    # Then compare alphanumeric-normalized strings. This handles p.Arg... versus spacing.
    norm_text = re.sub(r"[^a-z0-9*]+", "", text.casefold())
    norm_phrase = re.sub(r"[^a-z0-9*]+", "", phrase.casefold())
    return bool(norm_phrase and norm_phrase in norm_text)


def _gene_present(text: str, gene: str) -> bool:
    if not text or not gene:
        return False
    # Gene symbols are standardized in uppercase; case-sensitive matching avoids
    # false positives for short symbols that are ordinary words (e.g. MET, SET).
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(gene.upper())}(?![A-Za-z0-9])", text) is not None


def _variant_near_gene(text: str, gene: str, aliases: list[str], max_distance: int = 500) -> str | None:
    """Return a variant alias only when it occurs near its gene in the same section."""
    if not text or not gene or not aliases:
        return None
    gene_matches = list(re.finditer(
        rf"(?<![A-Za-z0-9]){re.escape(gene.upper())}(?![A-Za-z0-9])", text
    ))
    if not gene_matches:
        return None

    for alias in aliases:
        for variant_match in re.finditer(re.escape(alias), text, flags=re.IGNORECASE):
            distance = min(
                0 if gene_match.start() <= variant_match.start() <= gene_match.end() else
                min(abs(gene_match.start() - variant_match.end()), abs(variant_match.start() - gene_match.end()))
                for gene_match in gene_matches
            )
            if distance <= max_distance:
                return alias
    return None


def _study_text_sections(study: dict) -> dict[str, str]:
    proto = study.get("protocolSection", {}) or {}
    ident = proto.get("identificationModule", {}) or {}
    desc = proto.get("descriptionModule", {}) or {}
    elig = proto.get("eligibilityModule", {}) or {}
    cond = proto.get("conditionsModule", {}) or {}
    arms = proto.get("armsInterventionsModule", {}) or {}
    outcomes = proto.get("outcomesModule", {}) or {}

    intervention_parts = []
    for item in arms.get("interventions", []) or []:
        if isinstance(item, dict):
            intervention_parts.extend([
                str(item.get("name", "")),
                str(item.get("description", "")),
                " ".join(map(str, item.get("otherNames", []) or [])),
            ])

    condition_parts = cond.get("conditions", []) or []
    outcome_parts = []
    for item in outcomes.get("primaryOutcomes", []) or []:
        if isinstance(item, dict):
            outcome_parts.extend([str(item.get("measure", "")), str(item.get("description", ""))])
    for item in outcomes.get("secondaryOutcomes", []) or []:
        if isinstance(item, dict):
            outcome_parts.extend([str(item.get("measure", "")), str(item.get("description", ""))])

    return {
        "Titolo": " ".join(str(ident.get(k, "")) for k in ["briefTitle", "officialTitle", "acronym"]),
        "Criteri di eleggibilità": str(elig.get("eligibilityCriteria", "")),
        "Descrizione": str(desc.get("detailedDescription", "")),
        "Sintesi": str(desc.get("briefSummary", "")),
        "Patologie": " ".join(map(str, condition_parts)),
        "Interventi": " ".join(intervention_parts),
        "Outcome": " ".join(outcome_parts),
    }


def _extract_locations(study: dict) -> list[dict[str, str]]:
    module = _get(study, "protocolSection", "contactsLocationsModule", default={}) or {}
    items = module.get("locations", []) or []
    out = []
    for loc in items:
        if not isinstance(loc, dict):
            continue
        country = str(loc.get("country", ""))
        city = str(loc.get("city", ""))
        facility = str(loc.get("facility", ""))
        status = str(loc.get("status", ""))
        address = ", ".join(part for part in [facility, city, country] if part)
        out.append({"facility": facility, "city": city, "country": country, "status": status, "label": address})
    return out


def _metadata(study: dict) -> dict:
    proto = study.get("protocolSection", {}) or {}
    ident = proto.get("identificationModule", {}) or {}
    status = proto.get("statusModule", {}) or {}
    design = proto.get("designModule", {}) or {}
    arms = proto.get("armsInterventionsModule", {}) or {}
    conditions = proto.get("conditionsModule", {}) or {}

    nct = ident.get("nctId", "")
    phase = design.get("phases", []) or []
    if isinstance(phase, list):
        phase = ", ".join(phase)
    else:
        phase = str(phase)

    interventions = []
    for item in arms.get("interventions", []) or []:
        if isinstance(item, dict) and item.get("name"):
            interventions.append(str(item["name"]))

    return {
        "NCT ID": nct,
        "Titolo": ident.get("briefTitle", "") or ident.get("officialTitle", ""),
        "Stato": status.get("overallStatus", ""),
        "Stato (IT)": STATUS_LABELS.get(status.get("overallStatus", ""), status.get("overallStatus", "")),
        "Fase": phase,
        "Tipologia studio": design.get("studyType", ""),
        "Patologie": "; ".join(map(str, conditions.get("conditions", []) or [])),
        "Interventi": "; ".join(interventions),
        "Ultimo aggiornamento": _get(status, "lastUpdatePostDateStruct", "date", default="") or _get(status, "studyFirstPostDateStruct", "date", default=""),
        "URL": f"https://clinicaltrials.gov/study/{nct}" if nct else "",
        # Keep only Italian sites in the visible report. The API query already
        # restricts studies to records with an Italian location; this local
        # projection prevents foreign sites from cluttering the Italy-only output.
        "locations": [
            loc for loc in _extract_locations(study)
            if str(loc.get("country", "")).strip().casefold() == "italy"
        ],
    }


def _make_search_terms(input_df) -> list[str]:
    """Create one ClinicalTrials.gov query term per unique gene symbol."""
    terms = []
    seen = set()

    for _, row in input_df.iterrows():
        gene = re.sub(r"\s+", " ", str(row.get("gene", "") or "")).strip().upper()
        gene_key = re.sub(r"[^A-Z0-9]", "", gene)
        if not gene or gene_key in {"TMB", "TMBH", "TMBHIGH"}:
            continue
        key = gene.casefold()
        if key not in seen:
            terms.append(gene)
            seen.add(key)
    return terms


def build_api_session() -> requests.Session:
    """Create a polite, retry-enabled session for transient API failures."""
    session = requests.Session()
    retry = Retry(
        total=4,
        connect=3,
        read=2,
        status=3,
        backoff_factor=0.6,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=4)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": "MutationFinder/0.6 (local research utility)"})
    return session


def iter_studies_for_term(
    term: str,
    statuses: list[str] | None = None,
    page_size: int = PAGE_SIZE,
    timeout: tuple[int, int] | int = REQUEST_TIMEOUT,
    session: requests.Session | None = None,
    request_pause: float = REQUEST_PAUSE_SECONDS,
) -> Iterator[tuple[list[dict], int, int, int]]:
    """Yield API result pages as (studies, page_number, page_total, total_count).

    All pages are followed until ClinicalTrials.gov stops returning nextPageToken.
    Processing page-by-page prevents retaining thousands of full study records in RAM.
    """
    http = session or build_api_session()
    params: dict[str, Any] = {
        "query.term": term,
        "pageSize": page_size,
        "format": "json",
        "countTotal": "true",
        "fields": ",".join(API_FIELDS),
    }
    if statuses is not None:
        params["filter.overallStatus"] = ",".join(statuses)
    # ClinicalTrials.gov uses the Essie advanced filter for study type and
    # country-specific site locations; local checks below enforce the same rule.
    params["filter.advanced"] = ADVANCED_FILTER

    next_token = None
    seen_tokens: set[str] = set()
    page_number = 0
    total_count = 0
    while True:
        if next_token:
            if next_token in seen_tokens:
                raise RuntimeError(f"ClinicalTrials.gov ha restituito un pageToken ripetuto per '{term}'.")
            seen_tokens.add(next_token)
            params["pageToken"] = next_token
        else:
            params.pop("pageToken", None)

        response = http.get(API_STUDIES, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        page_number += 1
        if page_number == 1:
            total_count = int(payload.get("totalCount", 0) or 0)
        page_total = max(1, (total_count + page_size - 1) // page_size) if total_count else 0
        yield payload.get("studies", []) or [], page_number, page_total, total_count

        next_token = payload.get("nextPageToken")
        if not next_token:
            break
        if request_pause:
            time.sleep(request_pause)


def fetch_studies_for_term(
    term: str,
    statuses: list[str] | None = None,
    page_size: int = PAGE_SIZE,
    timeout: tuple[int, int] | int = REQUEST_TIMEOUT,
    session: requests.Session | None = None,
) -> tuple[list[dict], int]:
    """Compatibility helper: fetch all pages for a term (not used by the UI)."""
    all_studies: list[dict] = []
    total_count = 0
    for studies, _page, _page_total, total in iter_studies_for_term(
        term, statuses=statuses, page_size=page_size, timeout=timeout, session=session
    ):
        all_studies.extend(studies)
        total_count = total
    return all_studies, total_count


def _match_row_to_study(row: dict, sections: dict[str, str]) -> dict | None:
    """Match one input gene/variant against the text sections of a study."""
    gene = str(row.get("gene", "")).strip().upper()
    gene_key = re.sub(r"[^A-Z0-9]", "", gene)
    if not gene or gene_key in {"TMB", "TMBH", "TMBHIGH"}:
        return None

    exact_terms = variant_aliases(row.get("protein", ""), row.get("cdna", ""))
    gene_areas: list[str] = []
    exact_areas: list[str] = []

    for area, text in sections.items():
        if not text or area == "Outcome":
            continue
        if _variant_near_gene(text, gene, exact_terms):
            exact_areas.append(area)
        if _gene_present(text, gene):
            gene_areas.append(area)

    if not gene_areas and not exact_areas:
        return None

    match_level = "Variante esatta" if exact_areas else "Gene-level"
    is_exact = match_level == "Variante esatta"
    return {
        "Gene": gene,
        # Never expose an input variant for a gene-level result: it did not
        # contribute to that match.
        "Variante cDNA": row.get("cdna", "") if is_exact else "",
        "Variante aminoacidica": row.get("protein", "") if is_exact else "",
        "Matching": match_level,
        "Variante esatta nei criteri": "Sì" if "Criteri di eleggibilità" in exact_areas else "No",
        "Gene nei criteri": "Sì" if "Criteri di eleggibilità" in gene_areas else "No",
    }


def _is_italian_interventional_open_study(study: dict, statuses: list[str] | None) -> bool:
    """Defensive local enforcement of the requested trial filters."""
    proto = study.get("protocolSection", {}) or {}
    status = _get(proto, "statusModule", "overallStatus", default="")
    study_type = _get(proto, "designModule", "studyType", default="")
    locations = _extract_locations(study)
    has_italian_site = any(
        str(loc.get("country", "")).strip().casefold() == "italy"
        for loc in locations
    )
    if statuses is not None and status not in statuses:
        return False
    if str(study_type).upper() != STUDY_TYPE_FILTER:
        return False
    if not has_italian_site:
        return False
    return True


def collapse_results_by_study_gene_matching(results: list[dict]) -> list[dict]:
    """Collapse duplicate rows by NCT ID + gene + matching category.

    Exact matches for different variants of the same gene are grouped into one
    row, with all distinct cDNA/protein variants retained. Gene-level matches
    are grouped separately and never display input variants. If the same study
    and gene has both exact and gene-level matches, two rows are preserved.
    Different genes are always kept on separate rows.
    """
    grouped: dict[tuple[str, str, str], dict] = {}

    def _append_unique(target: list[str], value: object) -> None:
        text = str(value or "").strip()
        if text and text not in target:
            target.append(text)

    for source in results:
        nct_id = str(source.get("NCT ID", "") or "").strip()
        gene = str(source.get("Gene", "") or "").strip().upper()
        matching = str(source.get("Matching", "") or "").strip()
        key = (nct_id, gene, matching)

        if key not in grouped:
            row = dict(source)
            row["_cdna_values"] = []
            row["_protein_values"] = []
            grouped[key] = row

        target = grouped[key]
        if matching == "Variante esatta":
            _append_unique(target["_cdna_values"], source.get("Variante cDNA", ""))
            _append_unique(target["_protein_values"], source.get("Variante aminoacidica", ""))
        else:
            # This also covers Gene-level: no variant is attributed to it.
            target["Variante cDNA"] = ""
            target["Variante aminoacidica"] = ""

        for flag in ("Variante esatta nei criteri", "Gene nei criteri"):
            if str(source.get(flag, "")).strip().casefold() == "sì":
                target[flag] = "Sì"
            elif flag not in target:
                target[flag] = str(source.get(flag, "") or "No")

    collapsed: list[dict] = []
    for row in grouped.values():
        cdna_values = row.pop("_cdna_values", [])
        protein_values = row.pop("_protein_values", [])
        if row.get("Matching") == "Variante esatta":
            row["Variante cDNA"] = "; ".join(cdna_values)
            row["Variante aminoacidica"] = "; ".join(protein_values)
        else:
            row["Variante cDNA"] = ""
            row["Variante aminoacidica"] = ""
        collapsed.append(row)

    return collapsed


def search_mutations(
    input_df,
    statuses: list[str] | None = OPEN_STATUSES,
    progress_callback: Callable[[SearchProgress], None] | None = None,
    request_pause: float = REQUEST_PAUSE_SECONDS,
    page_size: int = PAGE_SIZE,
) -> tuple[list[dict], dict]:
    """Search all matching open studies, page-by-page, then match input variants locally.

    `statuses` defaults to all non-closed statuses selected for Mutation Finder.
    The API receives gene symbols only, never VAF, classification, ESCAT,
    cDNA/protein variants, or patient identifiers.
    """
    terms = _make_search_terms(input_df)
    processed_nct_ids: set[str] = set()
    unique_results_by_key: dict[tuple, dict] = {}
    query_errors = []
    search_log = []
    session = build_api_session()

    for idx, term in enumerate(terms, start=1):
        term_count = 0
        pages_downloaded = 0
        total_for_term = 0
        try:
            for studies, page_no, page_total, total in iter_studies_for_term(
                term=term,
                statuses=statuses,
                page_size=page_size,
                session=session,
                request_pause=request_pause,
            ):
                pages_downloaded = page_no
                total_for_term = total
                for study in studies:
                    # Defensively enforce status, study type, and at least one Italian
                    # site locally as well as through the API filters.
                    if not _is_italian_interventional_open_study(study, statuses):
                        continue
                    nct = _get(study, "protocolSection", "identificationModule", "nctId", default="")
                    if not nct or nct in processed_nct_ids:
                        continue
                    processed_nct_ids.add(nct)
                    term_count += 1
                    sections = _study_text_sections(study)
                    meta = _metadata(study)
                    for _, row in input_df.iterrows():
                        match = _match_row_to_study(row.to_dict(), sections)
                        if match is None:
                            continue
                        result = {**meta, **match}
                        key = (
                            result.get("NCT ID"), result.get("Gene"),
                            result.get("Variante cDNA"), result.get("Variante aminoacidica"),
                            result.get("Matching"),
                        )
                        unique_results_by_key.setdefault(key, result)

                if progress_callback:
                    progress_callback(SearchProgress(
                        completed=idx - 1,
                        total=len(terms),
                        current_term=term,
                        studies_found=len(processed_nct_ids),
                        page_number=page_no,
                        page_total=page_total,
                        term_total=total,
                    ))

            search_log.append({
                "Termine interrogato": term,
                "Risultati dichiarati da CT.gov": total_for_term,
                "Record unici elaborati in questa query": term_count,
                "Pagine scaricate": pages_downloaded,
                "Tutte le pagine recuperate": "Sì",
                "Stati inclusi": ", ".join(statuses or []),
                "Paese centri": COUNTRY_FILTER,
                "Tipologia studio": STUDY_TYPE_FILTER,
            })
        except requests.RequestException as exc:
            query_errors.append({"term": term, "error": str(exc)})
        except (ValueError, KeyError, RuntimeError) as exc:
            query_errors.append({"term": term, "error": str(exc)})

        if progress_callback:
            progress_callback(SearchProgress(
                completed=idx, total=len(terms), current_term=term,
                studies_found=len(processed_nct_ids), page_number=0,
                page_total=0, term_total=total_for_term,
            ))
        if request_pause and idx < len(terms):
            time.sleep(request_pause)

    unique_results = collapse_results_by_study_gene_matching(
        list(unique_results_by_key.values())
    )
    level_order = {"Variante esatta": 0, "Gene-level": 1}
    unique_results.sort(key=lambda r: (
        level_order.get(r.get("Matching", ""), 9),
        r.get("Gene", ""),
        r.get("Titolo", ""),
    ))

    summary = {
        "terms": terms,
        "studies_retrieved": len(processed_nct_ids),
        "results": len(unique_results),
        "query_errors": query_errors,
        "search_log": search_log,
        "statuses_included": statuses or [],
        "country_filter": COUNTRY_FILTER,
        "study_type_filter": STUDY_TYPE_FILTER,
        "page_size": page_size,
        "all_pages_requested": True,
    }
    return unique_results, summary


def result_rows_for_export(results: list[dict]) -> list[dict]:
    """Flatten location lists for Excel/CSV exports."""
    flattened = []
    for row in results:
        # Internal underscore-prefixed fields are never exported.
        item = {k: v for k, v in row.items() if k != "locations" and not str(k).startswith("_")}
        locs = row.get("locations", []) or []
        countries = sorted({x.get("country", "") for x in locs if x.get("country")})
        item["Paesi dei centri"] = "; ".join(countries)
        visible_locations = locs[:10]
        cities = [str(loc.get("city", "")).strip() for loc in visible_locations]
        item["Città dei centri"] = "; ".join(city for city in cities if city)
        item["Centri (max 10)"] = " | ".join(
            (x.get("facility") or x.get("label", ""))
            + (f" [{x.get('status')}]" if x.get("status") else "")
            for x in visible_locations
        )
        flattened.append(item)
    return flattened
