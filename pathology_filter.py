"""Utilities for filtering trial results by the conditions listed in ClinicalTrials.gov."""

from __future__ import annotations

import re
from typing import Iterable, Mapping, Sequence


def split_pathologies(value: object) -> list[str]:
    """Split the semicolon-delimited Conditions field into individual labels.

    ClinicalTrials.gov stores conditions as a list; Mutation Finder serializes
    that list with semicolons. Commas are deliberately not treated as
    separators because they may be part of a condition name.
    """
    if value is None:
        return []
    text = str(value).strip()
    if not text:
        return []

    parts = re.split(r"\s*;\s*|\s*\n+\s*", text)
    labels: list[str] = []
    seen: set[str] = set()
    for part in parts:
        label = re.sub(r"\s+", " ", part).strip()
        if not label:
            continue
        key = label.casefold()
        if key not in seen:
            labels.append(label)
            seen.add(key)
    return labels


def get_pathology_options(rows: Iterable[Mapping[str, object]]) -> list[str]:
    """Return sorted, unique individual pathology labels from result rows."""
    unique: dict[str, str] = {}
    for row in rows:
        for pathology in split_pathologies(row.get("Patologie", "")):
            unique.setdefault(pathology.casefold(), pathology)
    return sorted(unique.values(), key=str.casefold)


def filter_rows_by_pathology(
    rows: Sequence[Mapping[str, object]],
    selected_pathologies: Sequence[str] | None = None,
) -> list[Mapping[str, object]]:
    """Keep rows matching any selected pathology; empty selection returns all rows."""
    selected = {str(item).strip().casefold() for item in (selected_pathologies or []) if str(item).strip()}
    if not selected:
        return list(rows)

    filtered = []
    for row in rows:
        row_pathologies = {item.casefold() for item in split_pathologies(row.get("Patologie", ""))}
        if row_pathologies.intersection(selected):
            filtered.append(row)
    return filtered


def filter_rows_by_study_name(
    rows: Sequence[Mapping[str, object]],
    query: str | None = None,
) -> list[Mapping[str, object]]:
    """Filter study rows by a case-insensitive substring in title or NCT ID."""
    needle = str(query or "").strip().casefold()
    if not needle:
        return list(rows)

    filtered = []
    for row in rows:
        title = str(row.get("Titolo", "") or "").casefold()
        nct_id = str(row.get("NCT ID", "") or "").casefold()
        if needle in title or needle in nct_id:
            filtered.append(row)
    return filtered
