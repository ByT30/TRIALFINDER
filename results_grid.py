"""AG Grid configuration with text filters on every result column."""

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
        'title="Apri lo studio su ClinicalTrials.gov" aria-label="Apri lo studio su ClinicalTrials.gov" ' +
        'style="display:inline-flex;align-items:center;justify-content:center;width:100%;' +
        'color:#A8D66D;text-decoration:none;font-size:19px;font-weight:700;line-height:1;">↗</a>';
}
"""


def build_results_grid_options(columns: Iterable[str], page_size: int = 60) -> dict:
    """Build a Community AG Grid with a text filter in every column header.

    All result fields are intentionally filtered as text: this provides the same
    Contains search interaction for identifiers, genes, variants, trial status,
    phase, pathology, centers, dates, and the underlying ClinicalTrials.gov URL.
    """
    column_defs = []
    common_filter_params = {
        "filterOptions": ["contains"],
        "defaultOption": "contains",
        "maxNumConditions": 1,
        "buttons": ["reset", "apply"],
        "debounceMs": 300,
    }

    for column in columns:
        definition = {
            "field": column,
            "headerName": column,
            "sortable": True,
            "resizable": True,
            "filter": "agTextColumnFilter",
            "filterParams": dict(common_filter_params),
            "suppressHeaderFilterButton": False,
            "floatingFilter": False,
            "wrapHeaderText": True,
            "autoHeaderHeight": True,
        }
        if column == "URL":
            # Keep the link column first and compact (about 1 cm); it remains
            # filterable through the header menu but cannot be resized wider.
            definition.update({
                "width": 64,
                "minWidth": 64,
                "maxWidth": 64,
                "resizable": False,
                "suppressSizeToFit": True,
                "cellStyle": {"textAlign": "center", "paddingLeft": "0px", "paddingRight": "0px"},
                "headerTooltip": "Apri lo studio su ClinicalTrials.gov",
            })
        if column == "URL":
            # Compact first column: clickable link icon, fixed width, still filterable.
            definition.update({
                "width": 64,
                "minWidth": 64,
                "maxWidth": 64,
                "resizable": False,
                "suppressSizeToFit": True,
                "cellStyle": {"textAlign": "center", "paddingLeft": "0px", "paddingRight": "0px"},
                "headerTooltip": "Apri lo studio su ClinicalTrials.gov",
            })
        column_defs.append(definition)

    return {
        "columnDefs": column_defs,
        "defaultColDef": {
            "sortable": True,
            "resizable": True,
            "filter": "agTextColumnFilter",
            "filterParams": dict(common_filter_params),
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
