from country_filter import filter_results_by_country, get_country_options


def _row(nct, countries):
    return {
        "NCT ID": nct,
        "locations": [
            {"country": country, "city": f"City-{country}", "facility": f"Hospital-{country}"}
            for country in countries
        ],
    }


def test_get_country_options_returns_sorted_unique_country_names():
    rows = [
        _row("NCT1", ["Italy", "France"]),
        _row("NCT2", ["France", "Japan"]),
        _row("NCT3", ["italy"]),
    ]
    assert get_country_options(rows) == ["France", "Italy", "Japan"]


def test_empty_country_selection_keeps_all_results_and_locations():
    rows = [_row("NCT1", ["Italy", "France"]), _row("NCT2", ["Japan"])]
    filtered = filter_results_by_country(rows, [])
    assert [row["NCT ID"] for row in filtered] == ["NCT1", "NCT2"]
    assert len(filtered[0]["locations"]) == 2


def test_country_selection_keeps_matching_trials_and_only_selected_sites():
    rows = [_row("NCT1", ["Italy", "France"]), _row("NCT2", ["Japan"]), _row("NCT3", ["Canada"])]
    filtered = filter_results_by_country(rows, ["France", "Japan"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1", "NCT2"]
    assert [loc["country"] for loc in filtered[0]["locations"]] == ["France"]
    assert [loc["country"] for loc in filtered[1]["locations"]] == ["Japan"]


def test_country_filter_is_case_insensitive():
    rows = [_row("NCT1", ["Italy"])]
    assert len(filter_results_by_country(rows, ["italy"])) == 1


def test_studies_without_locations_are_kept_when_no_country_is_selected_only():
    rows = [{"NCT ID": "NCT1", "locations": []}]
    assert len(filter_results_by_country(rows, [])) == 1
    assert filter_results_by_country(rows, ["Italy"]) == []
