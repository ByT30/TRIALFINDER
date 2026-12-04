from country_filter import (
    GEOGRAPHIC_GROUPS,
    classify_geographic_group,
    filter_results_by_geographic_groups,
)


def _row(nct, countries):
    return {
        "NCT ID": nct,
        "locations": [
            {"country": country, "city": f"City-{country}", "facility": f"Hospital-{country}"}
            for country in countries
        ],
    }


def test_geography_classifies_italy_separately_and_europe_geographically():
    assert classify_geographic_group("Italy") == "Italia"
    assert classify_geographic_group("France") == "Europa"
    assert classify_geographic_group("United Kingdom") == "Europa"
    assert classify_geographic_group("Switzerland") == "Europa"
    assert classify_geographic_group("Norway") == "Europa"
    assert classify_geographic_group("Turkey") == "Europa"
    assert classify_geographic_group("Türkiye") == "Europa"
    assert classify_geographic_group("Russia") == "Europa"
    assert classify_geographic_group("Russian Federation") == "Europa"
    assert classify_geographic_group("Kazakhstan") == "Europa"
    assert classify_geographic_group("Armenia") == "Resto del mondo"
    assert classify_geographic_group("Cyprus") == "Resto del mondo"
    assert classify_geographic_group("Japan") == "Resto del mondo"
    assert classify_geographic_group("United States") == "Resto del mondo"


def test_italy_filter_keeps_only_italian_locations():
    rows = [_row("NCT1", ["Italy", "France", "Japan"]), _row("NCT2", ["Germany"])]
    filtered = filter_results_by_geographic_groups(rows, ["Italia"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1"]
    assert [loc["country"] for loc in filtered[0]["locations"]] == ["Italy"]


def test_europe_filter_uses_geographic_europe_not_eu_membership():
    rows = [
        _row("NCT1", ["France", "United Kingdom", "Switzerland"]),
        _row("NCT2", ["Japan"]),
        _row("NCT3", ["Italy"]),
    ]
    filtered = filter_results_by_geographic_groups(rows, ["Europa"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1"]
    assert {loc["country"] for loc in filtered[0]["locations"]} == {
        "France", "United Kingdom", "Switzerland"
    }


def test_rest_of_world_excludes_italy_and_geographic_europe():
    rows = [_row("NCT1", ["Italy", "France", "Japan"]), _row("NCT2", ["Canada"])]
    filtered = filter_results_by_geographic_groups(rows, ["Resto del mondo"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1", "NCT2"]
    assert [loc["country"] for loc in filtered[0]["locations"]] == ["Japan"]


def test_multiple_selected_geographic_groups_are_unioned():
    rows = [
        _row("NCT1", ["Italy", "France", "Japan"]),
        _row("NCT2", ["Japan"]),
        _row("NCT3", ["Germany"]),
    ]
    filtered = filter_results_by_geographic_groups(rows, ["Italia", "Europa"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1", "NCT3"]
    assert {loc["country"] for loc in filtered[0]["locations"]} == {"Italy", "France"}


def test_all_groups_selected_preserves_worldwide_rows_including_unknown_locations():
    rows = [_row("NCT1", ["Italy", "France", "Japan"]), {"NCT ID": "NCT2", "locations": []}]
    filtered = filter_results_by_geographic_groups(rows, GEOGRAPHIC_GROUPS)
    assert [row["NCT ID"] for row in filtered] == ["NCT1", "NCT2"]
    assert len(filtered[0]["locations"]) == 3


def test_no_geographic_group_selected_returns_no_rows():
    assert filter_results_by_geographic_groups([_row("NCT1", ["Italy"])], []) == []
