"""AG Grid configuration for interactive study-result column filters."""

from __future__ import annotations

from typing import Iterable

import pandas as pd


URL_CELL_RENDERER_JS = r"""
function(params) {
    if (!params.value) return "";
    const rawUrl = String(params.value).trim();
    let parsedUrl;
    try {
        parsedUrl = new URL(rawUrl);
    } catch (error) {
        return "";
    }
    // Only render links to the official ClinicalTrials.gov study pages.
    if (parsedUrl.protocol !== "https:" || parsedUrl.hostname.toLowerCase() !== "clinicaltrials.gov") {
        return "";
    }
    const safeHref = parsedUrl.href
        .replace(/&/g, "&amp;")
        .replace(/\"/g, "&quot;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    // Return HTML markup as a string. Returning an HTMLAnchorElement causes
    // React error #31 in the Streamlit-AgGrid component when virtualized rows mount.
    return '<a href="' + safeHref + '" target="_blank" rel="noopener noreferrer" ' +
        'style="color:#A8D66D;text-decoration:underline;">Apri trial</a>';
}
"""


def build_results_grid_options(columns: Iterable[str], page_size: int = 60) -> dict:
    """Build a Community AG Grid with a text filter on the study-title header only."""
    column_defs = []
    for column in columns:
        definition = {
            "field": column,
            "headerName": column,
            "sortable": True,
            "resizable": True,
            "filter": False,
            "wrapHeaderText": True,
            "autoHeaderHeight": True,
        }
        if column == "Titolo":
            definition.update({
                "filter": "agTextColumnFilter",
                "filterParams": {
                    "filterOptions": ["contains"],
                    "defaultOption": "contains",
                    "maxNumConditions": 1,
                    "buttons": ["reset", "apply"],
                    "debounceMs": 300,
                },
                # In AG Grid Community, this header filter button opens the
                # text-filter popup. It is separate from the Enterprise column menu.
                "suppressHeaderFilterButton": False,
                "floatingFilter": False,
            })
        elif column == "URL":
            definition["filter"] = False
        column_defs.append(definition)

    return {
        "columnDefs": column_defs,
        "defaultColDef": {
            "sortable": True,
            "resizable": True,
            "filter": False,
            "suppressMovable": False,
        },
        "pagination": True,
        "paginationPageSize": int(page_size),
        "paginationPageSizeSelector": False,
        "rowHeight": 35,
        "headerHeight": 38,
        "animateRows": False,
        "enableCellTextSelection": True,
        "suppressCellFocus": True,
    }


def extract_grid_dataframe(grid_response, fallback: pd.DataFrame) -> pd.DataFrame:
    """Return filtered/sorted rows from AgGrid; fall back safely if unavailable."""
    data = getattr(grid_response, "data", None)
    if data is None and isinstance(grid_response, dict):
        data = grid_response.get("data")
    if data is None:
        return fallback.copy()
    if isinstance(data, pd.DataFrame):
        return data.copy()
    try:
        return pd.DataFrame(data)
    except (TypeError, ValueError):
        return fallback.copy()
