from pathology_filter import (
    filter_rows_by_pathology,
    get_pathology_options,
    split_pathologies,
)


def _rows():
    return [
        {"NCT ID": "NCT1", "Patologie": "Cholangiocarcinoma; Biliary Tract Cancer"},
        {"NCT ID": "NCT2", "Patologie": "Pancreatic Cancer"},
        {"NCT ID": "NCT3", "Patologie": "Biliary Tract Cancer; Liver Cancer"},
        {"NCT ID": "NCT4", "Patologie": ""},
    ]


def test_split_pathologies_treats_semicolon_separated_conditions_individually():
    assert split_pathologies("Cholangiocarcinoma; Biliary Tract Cancer") == [
        "Cholangiocarcinoma",
        "Biliary Tract Cancer",
    ]


def test_split_pathologies_collapses_spaces_and_duplicates_case_insensitively():
    assert split_pathologies("Cholangiocarcinoma; cholangiocarcinoma ;  Biliary  Tract Cancer") == [
        "Cholangiocarcinoma",
        "Biliary Tract Cancer",
    ]


def test_get_pathology_options_returns_unique_sorted_individual_conditions():
    assert get_pathology_options(_rows()) == [
        "Biliary Tract Cancer",
        "Cholangiocarcinoma",
        "Liver Cancer",
        "Pancreatic Cancer",
    ]


def test_empty_selection_returns_all_rows():
    rows = _rows()
    assert filter_rows_by_pathology(rows, []) == rows
    assert filter_rows_by_pathology(rows, None) == rows


def test_single_pathology_selection_matches_individual_condition_not_full_cell():
    filtered = filter_rows_by_pathology(_rows(), ["Cholangiocarcinoma"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1"]


def test_multiple_selected_pathologies_use_or_logic():
    filtered = filter_rows_by_pathology(_rows(), ["Pancreatic Cancer", "Liver Cancer"])
    assert [row["NCT ID"] for row in filtered] == ["NCT2", "NCT3"]


def test_pathology_selection_is_case_insensitive():
    filtered = filter_rows_by_pathology(_rows(), ["cholangiocarcinoma"])
    assert [row["NCT ID"] for row in filtered] == ["NCT1"]


def test_empty_pathology_values_do_not_match_a_selected_condition():
    filtered = filter_rows_by_pathology(_rows(), ["Liver Cancer"])
    assert [row["NCT ID"] for row in filtered] == ["NCT3"]


def test_filter_rows_by_study_name_matches_title_case_insensitively():
    from pathology_filter import filter_rows_by_study_name

    rows = _rows()
    rows[0]["Titolo"] = "A Phase 2 Study in Cholangiocarcinoma"
    rows[1]["Titolo"] = "Pancreatic Cancer Trial"
    assert [row["NCT ID"] for row in filter_rows_by_study_name(rows, "CHOLANGIO")] == ["NCT1"]


def test_filter_rows_by_study_name_also_matches_nct_id():
    from pathology_filter import filter_rows_by_study_name

    rows = _rows()
    rows[2]["NCT ID"] = "NCT01234567"
    assert [row["NCT ID"] for row in filter_rows_by_study_name(rows, "nct0123")] == ["NCT01234567"]


def test_empty_study_name_filter_returns_all_rows():
    from pathology_filter import filter_rows_by_study_name

    rows = _rows()
    assert filter_rows_by_study_name(rows, "") == rows
    assert filter_rows_by_study_name(rows, None) == rows
