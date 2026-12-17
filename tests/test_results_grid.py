import pandas as pd

from results_grid import build_results_grid_options, extract_grid_dataframe


def test_every_column_has_a_contains_text_filter_in_its_header():
    columns = [
        "Matching",
        "Gene",
        "Variante cDNA",
        "NCT ID",
        "Patologie",
        "Titolo",
        "Stato (IT)",
        "Fase",
        "Interventi",
        "Variante esatta nei criteri",
        "Gene nei criteri",
        "Città dei centri",
        "Centri (max 10)",
        "Ultimo aggiornamento",
        "URL",
    ]
    options = build_results_grid_options(columns)

    assert [c["field"] for c in options["columnDefs"]] == columns
    for column in options["columnDefs"]:
        assert column["filter"] == "agTextColumnFilter", column["field"]
        assert column["filterParams"]["filterOptions"] == ["contains"]
        assert column["filterParams"]["defaultOption"] == "contains"
        assert column["suppressHeaderFilterButton"] is False
        assert column["floatingFilter"] is False


def test_url_column_is_filterable_even_with_custom_cell_renderer():
    options = build_results_grid_options(["Titolo", "URL"])
    url = next(c for c in options["columnDefs"] if c["field"] == "URL")
    assert url["filter"] == "agTextColumnFilter"
    assert url["filterParams"]["filterOptions"] == ["contains"]


def test_grid_keeps_60_rows_per_page():
    options = build_results_grid_options(["Titolo"], page_size=60)
    assert options["pagination"] is True
    assert options["paginationPageSize"] == 60
    assert options["paginationPageSizeSelector"] is False


def test_extract_filtered_dataframe_uses_component_data():
    fallback = pd.DataFrame([{"Titolo": "Uno"}, {"Titolo": "Due"}])
    filtered = pd.DataFrame([{"Titolo": "Due"}])

    class Response:
        data = filtered

    actual = extract_grid_dataframe(Response(), fallback)
    assert actual.to_dict("records") == [{"Titolo": "Due"}]


def test_extract_filtered_dataframe_falls_back_when_no_data():
    fallback = pd.DataFrame([{"Titolo": "Uno"}])
    actual = extract_grid_dataframe(object(), fallback)
    assert actual.equals(fallback)


def test_url_cell_renderer_returns_html_string_not_dom_element():
    from results_grid import URL_CELL_RENDERER_JS

    assert "document.createElement" not in URL_CELL_RENDERER_JS
    assert "return anchor" not in URL_CELL_RENDERER_JS
    assert "return '<a href=\"'" in URL_CELL_RENDERER_JS
    assert "clinicaltrials.gov" in URL_CELL_RENDERER_JS


def test_url_cell_renderer_validates_official_https_host():
    from results_grid import URL_CELL_RENDERER_JS

    assert 'parsedUrl.protocol !== "https:"' in URL_CELL_RENDERER_JS
    assert 'parsedUrl.hostname.toLowerCase() !== "clinicaltrials.gov"' in URL_CELL_RENDERER_JS


def test_url_column_is_compact_fixed_width_and_first_when_requested():
    options = build_results_grid_options(["URL", "Matching", "Gene"])
    assert options["columnDefs"][0]["field"] == "URL"
    url = options["columnDefs"][0]
    assert url["width"] == 64
    assert url["minWidth"] == 64
    assert url["maxWidth"] == 64
    assert url["resizable"] is False
    assert url["filter"] == "agTextColumnFilter"


def test_url_renderer_uses_compact_clickable_external_link_symbol():
    from results_grid import URL_CELL_RENDERER_JS

    assert "↗" in URL_CELL_RENDERER_JS
    assert "target=\"_blank\"" in URL_CELL_RENDERER_JS
    assert "aria-label" in URL_CELL_RENDERER_JS
