"""Utilities for extracting and filtering trial results by site country."""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence


def _country_key(value: object) -> str:
    return str(value or "").strip().casefold()


GEOGRAPHIC_GROUPS = ("Italia", "Europa", "Resto del mondo")

# Countries whose territory lies wholly or partly in geographic Europe.
# Italy is handled separately because it has its own setting. This is a
# geographic grouping, not the European Union membership list. Transcontinental
# countries with territory in Europe (Russia, Türkiye, Kazakhstan, Georgia,
# Azerbaijan) are included in Europa. Cyprus is not included geographically.
_EUROPEAN_COUNTRIES = {
    "albania", "andorra", "austria", "azerbaijan", "belarus",
    "belgium", "bosnia and herzegovina", "bulgaria", "croatia", "czechia",
    "denmark", "estonia", "finland", "france", "georgia", "germany",
    "greece", "hungary", "iceland", "ireland", "kazakhstan", "kosovo",
    "latvia", "liechtenstein", "lithuania", "luxembourg", "malta",
    "moldova", "monaco", "montenegro", "netherlands", "north macedonia",
    "norway", "poland", "portugal", "romania", "russia", "san marino",
    "serbia", "slovakia", "slovenia", "spain", "sweden", "switzerland",
    "turkey", "ukraine", "united kingdom", "vatican city",
}

_COUNTRY_ALIASES = {
    "czech republic": "czechia",
    "russian federation": "russia",
    "türkiye": "turkey",
    "turkiye": "turkey",
    "u.k.": "united kingdom",
    "uk": "united kingdom",
    "great britain": "united kingdom",
    "england": "united kingdom",
    "scotland": "united kingdom",
    "wales": "united kingdom",
    "northern ireland": "united kingdom",
    "republic of moldova": "moldova",
    "macedonia": "north macedonia",
    "bosnia-herzegovina": "bosnia and herzegovina",
    "moldova, republic of": "moldova",
    "holy see": "vatican city",
}


def classify_geographic_group(country: object) -> str:
    """Classify a ClinicalTrials.gov country name into one geographic group."""
    key = _country_key(country)
    key = _COUNTRY_ALIASES.get(key, key)
    if key in {"italy", "italia"}:
        return "Italia"
    if key in _EUROPEAN_COUNTRIES:
        return "Europa"
    return "Resto del mondo"


def filter_results_by_geographic_groups(
    rows: Sequence[Mapping[str, object]],
    selected_groups: Sequence[str] | None = None,
) -> list[dict]:
    """Keep studies with sites in selected geographic groups, retaining only those sites.

    If all three groups are selected, the original worldwide result set is preserved,
    including records without published locations. If a subset is selected, studies
    without a location in one of those groups are excluded.
    """
    selected = {str(group).strip() for group in (selected_groups or []) if str(group).strip()}
    if not selected:
        return []
    if set(GEOGRAPHIC_GROUPS).issubset(selected):
        return [dict(row) for row in rows]

    filtered: list[dict] = []
    for row in rows:
        locations = row.get("locations", []) or []
        if not isinstance(locations, (list, tuple)):
            locations = []
        matching_locations = [
            dict(location)
            for location in locations
            if isinstance(location, Mapping)
            and classify_geographic_group(location.get("country")) in selected
        ]
        if matching_locations:
            item = dict(row)
            item["locations"] = matching_locations
            filtered.append(item)
    return filtered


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
