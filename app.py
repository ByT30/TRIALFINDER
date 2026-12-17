from __future__ import annotations

from io import BytesIO
from pathlib import Path
import base64
import hashlib

import pandas as pd
import streamlit as st
from st_aggrid import AgGrid, DataReturnMode, JsCode

from input_parser import parse_pasted_input
from mutation_finder_core import OPEN_STATUSES, result_rows_for_export, search_mutations
from pathology_filter import filter_rows_by_pathology, get_pathology_options
from country_filter import (
    GEOGRAPHIC_GROUPS,
    filter_results_by_country,
    filter_results_by_geographic_groups,
    get_country_options,
)
from results_grid import (
    URL_CELL_RENDERER_JS,
    build_results_grid_options,
    extract_grid_dataframe,
)

st.set_page_config(page_title="Mutation Finder", page_icon="🧬", layout="wide")

# Background only: keep all existing Streamlit widgets, panels, and selections unchanged.
_background_path = Path(__file__).parent / "kiwi_background.png"
if _background_path.exists():
    _background_base64 = base64.b64encode(_background_path.read_bytes()).decode("ascii")
    st.markdown(
        f"""
        <style>
        /* Fixed visual identity: force dark color-scheme independently of the visitor's OS/browser. */
        :root {{ color-scheme: dark !important; }}
        html, body, [data-testid="stAppViewContainer"], .stApp {{
            color-scheme: dark !important;
            background-color: #303030 !important;
        }}
        .stApp {{
            background-color: #303030 !important;
            background-image: url(\"data:image/png;base64,{_background_base64}\") !important;
            background-position: center center;
            background-repeat: no-repeat;
            background-size: cover;
            background-attachment: fixed;
        }}
        [data-testid=\"stAppViewContainer\"],
        [data-testid=\"stMain\"] {{
            background: transparent !important;
        }}

        /* One continuous central black panel; the decorative anthracite margins remain visible. */
        [data-testid="stMain"] .block-container {{
            position: relative !important;
            isolation: isolate !important;
        }}
        [data-testid="stMain"] .block-container::before {{
            content: "";
            position: absolute;
            z-index: -1;
            pointer-events: none;
            top: 0;
            bottom: 0;
            left: 50%;
            transform: translateX(-50%);
            width: min(95vw, 1600px);
            background: rgba(0, 0, 0, 0.60);
        }}
        @media (max-width: 700px) {{
            [data-testid="stMain"] .block-container::before {{
                width: calc(100% - 16px);
            }}
        }}
        /* Remove Streamlit's reserved top header space and move the full page content upward.
           Adjust --mf-main-top-offset below to fine-tune the vertical position. */
        :root {{ --mf-main-top-offset: +2.05rem; }}
        [data-testid="stDecoration"] {{
            display: none !important;
            height: 0 !important;
            min-height: 0 !important;
        }}
        header[data-testid="stHeader"],
        [data-testid="stHeader"] {{
            height: 0 !important;
            min-height: 0 !important;
            padding: 0 !important;
            margin: 0 !important;
            overflow: visible !important;
            background: transparent !important;
            box-shadow: none !important;
            border: 0 !important;
            outline: 0 !important;
        }}
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            padding-top: 0 !important;
            margin-top: 0 !important;
        }}
        [data-testid="stMainBlockContainer"],
        [data-testid="stMain"] .block-container,
        section.main > div.block-container {{
            padding-top: 0 !important;
            margin-top: var(--mf-main-top-offset) !important;
        }}
        [data-testid="stHeading"] h1,
        .stApp h1 {{
            margin-top: 0 !important;
            padding-top: 0 !important;
        }}

        /* High-contrast typography: use pure white for all ordinary page text. */
        .stApp,
        .stApp h1,
        .stApp h2,
        .stApp h3,
        .stApp h4,
        .stApp p,
        .stApp span,
        .stApp label,
        .stApp li,
        .stApp strong,
        .stApp em,
        .stApp [data-testid="stMarkdownContainer"],
        .stApp [data-testid="stMarkdownContainer"] *,
        .stApp [data-testid="stHeading"] *,
        .stApp [data-testid="stCaptionContainer"] *,
        .stApp [data-testid="stWidgetLabel"] *,
        .stApp [data-testid="stMetric"] *,
        .stApp [data-testid="stAlert"] *,
        .stApp [data-testid="stCheckbox"] *,
        .stApp [data-testid="stRadio"] *,
        .stApp [data-baseweb="select"] *,
        .stApp input,
        .stApp textarea,
        .stApp [data-testid="stDataFrame"] {{
            color: #FFFFFF !important;
        }}
        /* Streamlit's canvas-based dataframe uses these text tokens. */
        .stApp [data-testid="stDataFrame"] {{
            --gdg-text-dark: #FFFFFF;
            --gdg-text-medium: #FFFFFF;
            --gdg-text-light: #FFFFFF;
        }}
        /* Keep dark text on the pale-green primary action buttons. */
        .stApp [data-testid="stBaseButton-primary"] *,
        .stApp [data-testid="stButton"] button[kind="primary"] *,
        .stApp [data-testid="stDownloadButton"] button *,
        .stApp .stButton button[kind="primary"] *,
        .stApp .stDownloadButton button * {{
            color: #101508 !important;
        }}

        /* Deterministic banners: explicit colors instead of theme-dependent Streamlit alerts. */
        .mf-alert {{
            display: block;
            width: fit-content;
            max-width: 100%;
            box-sizing: border-box;
            padding: 0.65rem 0.85rem;
            margin: 0.35rem 0 0.6rem 0;
            border-radius: 0.5rem;
            font-size: 0.95rem;
            line-height: 1.45;
            font-weight: 500;
        }}
        .mf-alert-success {{
            background: #DCEFD5 !important;
            border: 1px solid #A8D66D !important;
            color: #28652D !important;
        }}
        .mf-alert-info {{
            background: #172C35 !important;
            border: 1px solid #477C8D !important;
            color: #FFFFFF !important;
        }}
        .mf-alert strong, .mf-alert span {{ color: inherit !important; }}
        /* Remove the generic black Markdown backing around the custom alert itself. */
        .stApp [data-testid="stMarkdownContainer"]:has(.mf-alert) {{
            display: block !important;
            width: 100% !important;
            max-width: none !important;
            background: transparent !important;
            background-color: transparent !important;
            padding: 0 !important;
            margin: 0 !important;
            border-radius: 0 !important;
        }}
        .stApp [data-testid="stMarkdownContainer"] .mf-alert-success,
        .stApp [data-testid="stMarkdownContainer"] .mf-alert-success * {{
            color: #28652D !important;
        }}
        .stApp [data-testid="stMarkdownContainer"] .mf-alert-info,
        .stApp [data-testid="stMarkdownContainer"] .mf-alert-info * {{
            color: #FFFFFF !important;
        }}

        /* All page content sits on one continuous central panel.
           Individual text, heading, label and metric elements stay transparent:
           no separate black banners or rounded backing boxes. */
        [data-testid="stMarkdownContainer"],
        [data-testid="stHeading"],
        [data-testid="stCaptionContainer"],
        [data-testid="stWidgetLabel"],
        [data-testid="stWidgetLabel"] > div,
        [data-testid="stMetric"] {{
            background: transparent !important;
            background-color: transparent !important;
            border: 0 !important;
            border-radius: 0 !important;
            box-shadow: none !important;
        }}
        [data-testid="stMarkdownContainer"],
        [data-testid="stWidgetLabel"] > div {{
            padding: 0 !important;
        }}
        [data-testid="stHeading"] {{
            padding: 0 !important;
            margin-bottom: 0 !important;
        }}
        [data-testid="stCaptionContainer"] {{
            padding: 0 !important;
            margin-top: -0.55rem !important;
        }}
        [data-testid="stMetric"] {{
            padding: 8px 10px;
        }}

        /* Softer site accent for selected settings and primary actions. */
        :root {{ --mf-soft-green: #A8D66D; --mf-soft-green-hover: #B8E47F; }}
        input[type="checkbox"] {{ accent-color: var(--mf-soft-green) !important; }}
        [data-baseweb="checkbox"] input:checked + div,
        [data-testid="stCheckbox"] input:checked {{ accent-color: var(--mf-soft-green) !important; }}
        [data-baseweb="checkbox"] div[role="checkbox"][aria-checked="true"],
        [data-testid="stCheckbox"] div[role="checkbox"][aria-checked="true"] {{
            background-color: var(--mf-soft-green) !important;
            border-color: var(--mf-soft-green) !important;
            box-shadow: none !important;
        }}
        [data-baseweb="checkbox"] div[role="checkbox"][aria-checked="true"] svg,
        [data-testid="stCheckbox"] div[role="checkbox"][aria-checked="true"] svg {{
            color: #101508 !important;
            fill: #101508 !important;
            stroke: #101508 !important;
        }}

        /* One consistent pale-green style for search and both export actions. */
        [data-testid="stBaseButton-primary"],
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="stDownloadButton"] button,
        .stButton button[kind="primary"],
        .stDownloadButton button {{
            background: var(--mf-soft-green) !important;
            background-color: var(--mf-soft-green) !important;
            border: 1px solid var(--mf-soft-green) !important;
            color: #101508 !important;
            box-shadow: none !important;
        }}
        [data-testid="stBaseButton-primary"]:hover,
        [data-testid="stButton"] button[kind="primary"]:hover,
        [data-testid="stDownloadButton"] button:hover,
        .stButton button[kind="primary"]:hover,
        .stDownloadButton button:hover {{
            background: var(--mf-soft-green-hover) !important;
            background-color: var(--mf-soft-green-hover) !important;
            border-color: var(--mf-soft-green-hover) !important;
            color: #101508 !important;
        }}

        /* The global black text masks must not appear inside button labels. */
        [data-testid="stBaseButton-primary"] [data-testid="stMarkdownContainer"],
        [data-testid="stButton"] button [data-testid="stMarkdownContainer"],
        [data-testid="stDownloadButton"] button [data-testid="stMarkdownContainer"],
        .stButton button [data-testid="stMarkdownContainer"],
        .stDownloadButton button [data-testid="stMarkdownContainer"] {{
            display: inline !important;
            max-width: none !important;
            background: transparent !important;
            background-color: transparent !important;
            color: #101508 !important;
            padding: 0 !important;
            margin: 0 !important;
            border-radius: 0 !important;
        }}
        [data-testid="stBaseButton-primary"] *,
        [data-testid="stButton"] button[kind="primary"] *,
        [data-testid="stDownloadButton"] button *,
        .stButton button[kind="primary"] *,
        .stDownloadButton button * {{
            color: #101508 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

st.title("Trial Mutation Finder v1.17")
st.caption("Ricerca di trial su ClinicalTrials.gov")

with st.expander("Come funziona il matching", expanded=False):
    st.markdown(
        """
        - **Variante esatta**: la variante cDNA (`c.`), la variante proteica HGVS (`p.`) e le eventuali forme abbreviate tra parentesi (ad es. `R1534*`) vengono cercate come termini separati, senza includere le parentesi. Il termine deve comparire vicino al gene nello stesso campo testuale.
        - **Gene-level**: il gene compare in titolo, criteri, descrizione, sintesi, patologie o interventi.

        La ricerca è **pan-tumorale** e comprende studi **INTERVENTIONAL** in tutto il mondo.
        L'obiettivo è produrre **suggerimenti esplorativi per la discussione interna**: non viene applicato un filtro
        di plausibilità biologica o di coerenza con la patologia. Possono quindi comparire associazioni deboli,
        indirette o non pertinenti, che dovranno essere valutate dai clinici.
        Il matching molecolare è testuale e non dimostra l'eleggibilità: verificare sempre il record originale e i centri partecipanti.
        """
    )

st.subheader("Incolla geni o profilo molecolare")
st.markdown(
    "Puoi incollare una semplice lista di geni (uno per riga) **oppure** copiare direttamente da Excel l'intera "
    "tabella NGS, includendo la riga delle intestazioni. Per il matching variante-specifico usa la tabella completa."
)
placeholder = """Gene\tVariante cDNA\tVariante aminoacidica\tFrequenza allelica\tClassificazione\tESCAT
KMT2C\tc.14068C>T\tp.Arg4690Ter (R4690*)\t33%\tPathogenic\tX-not actionable
TP53\tc.321C>G\tp.Tyr107Ter (Y107*)\t46%\tPathogenic\tIIIB-Mutation repurposing
AKT1\tc.968A>G\tp.Asp323Gly (D323G)\t34%\tLikely pathogenic\tIIIA-Cancer repurposing
"""
pasted_text = st.text_area(
    "Lista di geni / tabella NGS",
    key="mf_pasted_text",
    height=260,
    placeholder=placeholder,
)

# Clear results and all result filters when a new molecular input is pasted.
input_signature = hashlib.sha256(pasted_text.encode("utf-8")).hexdigest()
if st.session_state.get("mf_input_signature") != input_signature:
    for key in [
        "mf_results", "mf_summary", "mf_input", "mf_input_mode", "mf_mode",
        "mf_pathology_filter", "mf_country_filter",
    ]:
        st.session_state.pop(key, None)
    st.session_state["mf_input_signature"] = input_signature

input_df = None
input_mode = None
if pasted_text.strip():
    try:
        input_df, input_mode = parse_pasted_input(pasted_text)
        genes_count = input_df["gene"].nunique()
        a, b = st.columns(2)
        a.metric("Righe riconosciute", len(input_df))
        b.metric("Geni distinti", genes_count)
        if input_mode == "gene_list":
            st.markdown(
                '<div class="mf-alert mf-alert-info">Riconosciuta una lista di geni: il sistema eseguirà il matching gene-level. Per cercare varianti esatte, incolla anche le colonne cDNA e aminoacidica.</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="mf-alert mf-alert-success">Riconosciuta una tabella molecolare con intestazioni: saranno cercati i geni e, localmente, le varianti cDNA, proteiche e le forme abbreviate riportate tra parentesi.</div>',
                unsafe_allow_html=True,
            )

        display_input = input_df.rename(columns={
            "gene": "Gene", "cdna": "Variante cDNA", "protein": "Variante aminoacidica",
            "vaf": "Frequenza allelica", "classification": "Classificazione", "escat": "ESCAT",
        })
        st.dataframe(display_input, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error(str(exc))

st.subheader("Impostazioni")
st.markdown("**Stati dello studio da includere**")
status_labels = {
    "RECRUITING": "Recruiting",
    "NOT_YET_RECRUITING": "Not yet recruiting",
    "ENROLLING_BY_INVITATION": "Enrolling by invitation",
    "ACTIVE_NOT_RECRUITING": "Active, not recruiting",
    "SUSPENDED": "Suspended",
}
status_columns = st.columns(len(OPEN_STATUSES))
selected_statuses = []
for status_column, status_code in zip(status_columns, OPEN_STATUSES):
    with status_column:
        if st.checkbox(
            status_labels.get(status_code, status_code),
            value=True,
            key=f"mf_include_status_{status_code}",
        ):
            selected_statuses.append(status_code)

st.markdown("**Paesi selezionati**")
geography_columns = st.columns(len(GEOGRAPHIC_GROUPS))
selected_geographic_groups = []
for geography_column, group_name in zip(geography_columns, GEOGRAPHIC_GROUPS):
    with geography_column:
        if st.checkbox(
            group_name,
            value=True,
            key=f"mf_include_geography_{group_name}",
        ):
            selected_geographic_groups.append(group_name)

status_signature = tuple(selected_statuses)
if st.session_state.get("mf_status_signature") != status_signature:
    for key in [
        "mf_results", "mf_summary", "mf_input", "mf_input_mode",
        "mf_pathology_filter", "mf_country_filter",
    ]:
        st.session_state.pop(key, None)
    st.session_state["mf_status_signature"] = status_signature

geography_signature = tuple(selected_geographic_groups)
if st.session_state.get("mf_geography_signature") != geography_signature:
    for key in [
        "mf_results", "mf_summary", "mf_input", "mf_input_mode",
        "mf_pathology_filter", "mf_country_filter",
    ]:
        st.session_state.pop(key, None)
    st.session_state["mf_geography_signature"] = geography_signature

if not selected_statuses:
    st.warning("Seleziona almeno uno stato per avviare la ricerca.")
if not selected_geographic_groups:
    st.warning("Seleziona almeno un ambito geografico per avviare la ricerca.")

run_disabled = (
    input_df is None or input_df.empty or not selected_statuses or not selected_geographic_groups
)
if st.button("Avvia ricerca", type="primary", use_container_width=True, disabled=run_disabled):
    st.session_state.pop("mf_pathology_filter", None)
    st.session_state.pop("mf_country_filter", None)
    progress = st.progress(0)
    status_text = st.empty()

    def update_progress(p):
        page_fraction = (p.page_number / p.page_total) if p.page_total else 0.0
        fraction = min(1.0, (p.completed + page_fraction) / max(p.total, 1))
        progress.progress(fraction)
        page_info = f"pagina {p.page_number}/{p.page_total}" if p.page_total else f"pagina {p.page_number}"
        status_text.text(
            f"Gene/termine {min(p.completed + 1, p.total)}/{p.total}: {p.current_term} — "
            f"{page_info}; {p.term_total:,} record nella query; "
            f"{p.studies_found:,} studi unici elaborati"
        )

    try:
        with st.spinner("Ricerca completa degli studi Interventional in tutto il mondo..."):
            results, summary = search_mutations(
                input_df,
                statuses=selected_statuses,
                progress_callback=update_progress,
            )
        st.session_state["mf_results"] = results
        st.session_state["mf_summary"] = summary
        st.session_state["mf_input"] = input_df.copy()
        st.session_state["mf_input_mode"] = input_mode
        progress.progress(1.0)
        status_text.text("Ricerca completata: tutte le pagine disponibili sono state elaborate.")
    except Exception as exc:
        st.error(f"Errore durante la ricerca: {exc}")

results = st.session_state.get("mf_results")
summary = st.session_state.get("mf_summary")

if results is not None and summary is not None:
    st.subheader("Risultati della ricerca molecolare")
    m1, m2, m3 = st.columns(3)
    m1.metric("Studi Interventional aperti nel mondo", summary["studies_retrieved"])
    m2.metric("Corrispondenze", len(results))
    m3.metric("Geni interrogati", len(summary["terms"]))

    if summary["query_errors"]:
        st.error(
            f"{len(summary['query_errors'])} query non sono riuscite. "
            "Le altre query sono state completate; consulta il log nell'esportazione. "
            "In presenza di errori, la ricerca complessiva non è completa."
        )

    if results:
        flat = result_rows_for_export(results)
        # For gene-level matches, keep the cDNA column empty so the table does not
        # imply that a specific variant was involved in that match.
        for item in flat:
            if item.get("Matching") == "Gene-level":
                item["Variante cDNA"] = ""

        preferred = [
            "URL", "Matching", "Gene", "Variante cDNA", "NCT ID", "Patologie", "Titolo",
            "Stato (IT)", "Fase", "Interventi", "Variante esatta nei criteri",
            "Gene nei criteri", "Città dei centri", "Centri (max 10)",
            "Ultimo aggiornamento",
        ]
        cols = [c for c in preferred if c in (flat[0].keys() if flat else [])]

        rows_per_page = 60
        visible_rows = 15
        geographic_results = filter_results_by_geographic_groups(
            results, selected_geographic_groups
        )
        geographic_flat = result_rows_for_export(geographic_results)
        pathology_options = get_pathology_options(geographic_flat)
        country_options = get_country_options(geographic_results)

        # The two local selectors sit beside each other; export actions remain at the right.
        control_cols = st.columns([2.3, 2.3, 0.9, 0.9], gap="small", vertical_alignment="bottom")
        with control_cols[0]:
            if pathology_options:
                st.multiselect(
                    "Patologie",
                    options=pathology_options,
                    key="mf_pathology_filter",
                    placeholder="Tutte le patologie",
                )
            else:
                st.multiselect(
                    "Patologie",
                    options=[],
                    disabled=True,
                    placeholder="Nessuna patologia disponibile",
                )
        with control_cols[1]:
            if country_options:
                st.multiselect(
                    "Paesi dei centri",
                    options=country_options,
                    key="mf_country_filter",
                    placeholder="Tutti i Paesi",
                )
            else:
                st.multiselect(
                    "Paesi dei centri",
                    options=[],
                    disabled=True,
                    placeholder="Nessun Paese disponibile",
                )

        excel_slot = control_cols[2].empty()
        csv_slot = control_cols[3].empty()

        selected_pathologies = st.session_state.get("mf_pathology_filter", []) or []
        selected_countries = st.session_state.get("mf_country_filter", []) or []
        country_filtered_results = filter_results_by_country(geographic_results, selected_countries)
        country_filtered_flat = result_rows_for_export(country_filtered_results)
        filtered_rows = filter_rows_by_pathology(country_filtered_flat, selected_pathologies)
        display_to_show = pd.DataFrame(
            filtered_rows,
            columns=list(country_filtered_flat[0].keys()) if country_filtered_flat else cols,
        )[cols]

        # Every result column has its own client-side text filter in the header.
        # Filters search the full pathology-filtered dataset, not only the visible page.
        grid_options = build_results_grid_options(cols, page_size=rows_per_page)

        # Compact first-column link to the official ClinicalTrials.gov record.
        # Return HTML as a string (not a DOM element) to avoid React error #31
        # when AG Grid mounts virtualized rows while scrolling.
        url_renderer = JsCode(r"""
        function(params) {
            if (!params.value) return "";
            const rawUrl = String(params.value).trim();
            let parsedUrl;
            try {
                parsedUrl = new URL(rawUrl);
            } catch (error) {
                return "";
            }
            if (parsedUrl.protocol !== "https:" || parsedUrl.hostname.toLowerCase() !== "clinicaltrials.gov") {
                return "";
            }
            const safeHref = parsedUrl.href
                .replace(/&/g, "&amp;")
                .replace(/\"/g, "&quot;")
                .replace(/</g, "&lt;")
                .replace(/>/g, "&gt;");
            return '<a href="' + safeHref + '" target="_blank" rel="noopener noreferrer" ' +
                'title="Apri lo studio su ClinicalTrials.gov" aria-label="Apri lo studio su ClinicalTrials.gov" ' +
                'style="display:inline-flex;align-items:center;justify-content:center;width:100%;' +
                'color:#A8D66D;text-decoration:none;font-size:19px;font-weight:700;line-height:1;">↗</a>';
        }
        """)
        for column_def in grid_options["columnDefs"]:
            if column_def.get("field") == "URL":
                column_def.update({
                    "width": 64,
                    "minWidth": 64,
                    "maxWidth": 64,
                    "resizable": False,
                    "suppressSizeToFit": True,
                    "cellStyle": {
                        "textAlign": "center",
                        "paddingLeft": "0px",
                        "paddingRight": "0px",
                    },
                    "headerTooltip": "Apri lo studio su ClinicalTrials.gov",
                })
                column_def["cellRenderer"] = url_renderer
        grid_height = visible_rows * 35 + 38 + 46
        pathology_token = hashlib.sha256(
            "|".join(sorted(selected_pathologies)).encode("utf-8")
        ).hexdigest()[:10]
        country_token = hashlib.sha256(
            "|".join(sorted(selected_countries)).encode("utf-8")
        ).hexdigest()[:10]
        results_token = str(pd.util.hash_pandas_object(display_to_show, index=True).sum())
        grid_key = f"mf_results_grid_{input_signature[:8]}_{pathology_token}_{country_token}_{results_token[:10]}"

        grid_response = AgGrid(
            display_to_show,
            gridOptions=grid_options,
            height=grid_height,
            theme="streamlit",
            custom_css={
                ".ag-root-wrapper": {"background-color": "#000000", "border": "1px solid #333333"},
                ".ag-header": {"background-color": "#111111", "color": "#FFFFFF"},
                ".ag-header-cell-text": {"color": "#FFFFFF", "font-weight": "600"},
                ".ag-cell": {"color": "#FFFFFF", "font-size": "13px"},
                ".ag-row": {"background-color": "#050505", "border-bottom": "1px solid #262626"},
                ".ag-row-odd": {"background-color": "#111111"},
                ".ag-paging-panel": {"background-color": "#101010", "color": "#FFFFFF"},
                ".ag-menu": {"background-color": "#111111", "color": "#FFFFFF"},
                ".ag-menu-option-text": {"color": "#FFFFFF"},
                ".ag-input-field-input": {"background-color": "#202020", "color": "#FFFFFF"},
                ".ag-text-field-input": {"background-color": "#202020", "color": "#FFFFFF"},
            },
            data_return_mode=DataReturnMode.FILTERED_AND_SORTED,
            update_on=["filterChanged", "sortChanged"],
            allow_unsafe_jscode=True,
            enable_enterprise_modules=False,
            key=grid_key,
            show_toolbar=False,
            show_search=False,
            show_download_button=False,
        )

        export_df = extract_grid_dataframe(grid_response, display_to_show)
        # The returned grid data is filtered and sorted; preserve the intended visible column order.
        export_df = export_df.reindex(columns=cols)

        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            export_df.to_excel(writer, sheet_name="Matches", index=False)
            st.session_state["mf_input"].to_excel(writer, sheet_name="Input", index=False)
            pd.DataFrame(summary["search_log"]).to_excel(writer, sheet_name="Search log", index=False)
            pd.DataFrame(summary["query_errors"]).to_excel(writer, sheet_name="Query errors", index=False)
        with excel_slot.container():
            st.download_button(
                "Esporta Excel",
                data=output.getvalue(),
                file_name="mutation_finder_results.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
                key="mf_export_excel",
            )
        csv_bytes = export_df.to_csv(index=False).encode("utf-8-sig")
        with csv_slot.container():
            st.download_button(
                "Esporta CSV",
                data=csv_bytes,
                file_name="mutation_finder_results.csv",
                mime="text/csv",
                type="primary",
                use_container_width=True,
                key="mf_export_csv",
            )

    else:
        st.info("Nessuna corrispondenza testuale trovata nei record recuperati. Questo non dimostra l'assenza di trial pertinenti: la nomenclatura delle varianti nei registri non è uniforme.")

    if summary["query_errors"]:
        with st.expander("Dettaglio errori API"):
            st.dataframe(pd.DataFrame(summary["query_errors"]), use_container_width=True, hide_index=True)
