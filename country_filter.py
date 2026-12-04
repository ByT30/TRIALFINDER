"""Utilities for extracting and filtering trial results by site country."""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence


def _country_key(value: object) -> str:
    return str(value or "").strip().casefold()


def get_country_options(rows: Iterable[Mapping[str, object]]) -> list[str]:
    """Return unique country names found in a collection of raw trial result rows."""
    unique: dict[str, str] = {}
    for row in rows:
        locations = row.get("locations", []) or []
        if not isinstance(locations, (list, tuple)):
            continue
        for location in locations:
            if not isinstance(location, Mapping):
                continue
            country = str(location.get("country", "") or "").strip()
            if country:
                unique.setdefault(_country_key(country), country)
    return sorted(unique.values(), key=str.casefold)


def filter_results_by_country(
    rows: Sequence[Mapping[str, object]],
    selected_countries: Sequence[str] | None = None,
) -> list[dict]:
    """Keep studies with a site in any selected country and retain matching sites only.

    An empty selection means all countries. For a selected country, the row is
    copied with its location list narrowed to the selected countries, so city
    and center exports describe the selected geography rather than every site
    in the multinational study.
    """
    selected = {_country_key(country) for country in (selected_countries or []) if _country_key(country)}
    if not selected:
        return [dict(row) for row in rows]

    filtered: list[dict] = []
    for row in rows:
        locations = row.get("locations", []) or []
        if not isinstance(locations, (list, tuple)):
            locations = []
        matching_locations = [
            dict(location)
            for location in locations
            if isinstance(location, Mapping) and _country_key(location.get("country")) in selected
        ]
        if matching_locations:
            item = dict(row)
            item["locations"] = matching_locations
            filtered.append(item)
    return filtered
