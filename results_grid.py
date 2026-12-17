"""AG Grid configuration with text filters on every result column."""

from __future__ import annotations

from typing import Iterable

import pandas as pd


URL_CELL_RENDERER_JS = r"""
class UrlCellRenderer {
    init(params) {
        // AG Grid expects the class instance to expose getGui(); React must
        // never receive a raw HTMLAnchorElement as the renderer return value.
        this.eGui = document.createElement("span");
        this.eGui.style.display = "inline-flex";
        this.eGui.style.alignItems = "center";
        this.eGui.style.justifyContent = "center";
        this.eGui.style.width = "100%";
        this.eGui.style.height = "100%";

        const rawUrl = params && params.value != null ? String(params.value).trim() : "";
        if (!rawUrl) return;

        let parsedUrl;
        try {
            parsedUrl = new URL(rawUrl);
        } catch (error) {
            return;
        }

        // Only allow HTTPS links to the official ClinicalTrials.gov domain.
        if (parsedUrl.protocol !== "https:" || parsedUrl.hostname.toLowerCase() !== "clinicaltrials.gov") {
            return;
        }

        const link = document.createElement("a");
        link.href = parsedUrl.href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.title = "Apri lo studio su ClinicalTrials.gov";
        link.setAttribute("aria-label", "Apri lo studio su ClinicalTrials.gov");
        link.textContent = "↗";
        link.style.display = "inline-flex";
        link.style.alignItems = "center";
        link.style.justifyContent = "center";
        link.style.width = "100%";
        link.style.color = "#A8D66D";
        link.style.textDecoration = "none";
        link.style.fontSize = "19px";
        link.style.fontWeight = "700";
        link.style.lineHeight = "1";
        link.addEventListener("click", function(event) {
            event.stopPropagation();
        });
        this.eGui.appendChild(link);
    }

    getGui() {
        return this.eGui;
    }

    refresh(params) {
        return false;
    }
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
