from results_grid import build_results_grid_options, extract_grid_dataframe
import pandas as pd


def test_title_column_has_contains_text_filter_in_header_menu():
    options = build_results_grid_options(["Matching", "Gene", "Titolo", "NCT ID"])
    title = next(c for c in options["columnDefs"] if c["field"] == "Titolo")
    assert title["filter"] == "agTextColumnFilter"
    assert title["filterParams"]["filterOptions"] == ["contains"]
    assert title["suppressHeaderFilterButton"] is False
    assert title["floatingFilter"] is False


def test_other_columns_do_not_get_text_filter():
    options = build_results_grid_options(["Gene", "Titolo", "NCT ID"])
    gene = next(c for c in options["columnDefs"] if c["field"] == "Gene")
    nct = next(c for c in options["columnDefs"] if c["field"] == "NCT ID")
    assert gene["filter"] is False
    assert nct["filter"] is False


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
