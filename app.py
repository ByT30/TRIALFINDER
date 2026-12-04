from __future__ import annotations

from io import BytesIO
import hashlib
import math
import os

import pandas as pd
import streamlit as st

from input_parser import parse_pasted_input
from mutation_finder_core import OPEN_STATUSES, result_rows_for_export, search_mutations
from pathology_matching import (
    ALL_PATHOLOGY_LABELS,
    GEMINI_MODEL,
    analyze_pathology,
)

st.set_page_config(page_title="Mutation Finder", page_icon="🧬", layout="wide")


def _get_gemini_api_key() -> str:
    """Read the Gemini key from Streamlit Secrets or an environment variable."""
    try:
        value = st.secrets.get("GEMINI_API_KEY", "")
        if value:
            return str(value).strip()
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY", "").strip()


st.title("Mutation Finder v1.0")
st.caption("Ricerca di trial interventional con almeno un centro in Italia su ClinicalTrials.gov")

with st.expander("Come funziona il matching", expanded=False):
    st.markdown(
        """
        - **Variante esatta**: la variante cDNA (`c.`), la variante proteica HGVS (`p.`) e le eventuali forme abbreviate tra parentesi (ad es. `R1534*`) vengono cercate come termini separati, senza includere le parentesi. Il termine deve comparire vicino al gene nello stesso campo testuale.
        - **Gene-level**: il gene compare in titolo, criteri, descrizione, sintesi, patologie o interventi.

        La ricerca è **pan-tumorale**, ma limitata a studi **INTERVENTIONAL** con almeno una sede in **Italia**.
        L'obiettivo è produrre **suggerimenti esplorativi per la discussione interna**: non viene applicato un filtro
        di plausibilità biologica o di coerenza con la patologia. Possono quindi comparire associazioni deboli,
        indirette o non pertinenti, che dovranno essere valutate dai clinici.
        Il matching molecolare è testuale e non dimostra l'eleggibilità: verificare sempre il record originale e il centro italiano.
        """
    )

st.subheader("1. Incolla geni o profilo molecolare")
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

# Avoid showing results from an earlier profile after the user pastes a new one.
input_signature = hashlib.sha256(pasted_text.encode("utf-8")).hexdigest()
if st.session_state.get("mf_input_signature") != input_signature:
    for key in [
        "mf_results", "mf_summary", "mf_input", "mf_input_mode", "mf_mode", "mf_results_page",
        "mf_pathology_results", "mf_pathology_errors", "mf_pathology_signature",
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
            st.info("Riconosciuta una lista di geni: il sistema eseguirà il matching gene-level. Per cercare varianti esatte, incolla anche le colonne cDNA e aminoacidica.")
        else:
            st.success("Riconosciuta una tabella molecolare con intestazioni: saranno cercati i geni e, localmente, le varianti cDNA, proteiche e le forme abbreviate riportate tra parentesi.")

        display_input = input_df.rename(columns={
            "gene": "Gene", "cdna": "Variante cDNA", "protein": "Variante aminoacidica",
            "vaf": "Frequenza allelica", "classification": "Classificazione", "escat": "ESCAT",
        })
        st.dataframe(display_input, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error(str(exc))

st.subheader("2. Impostazioni")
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

status_signature = tuple(selected_statuses)
if st.session_state.get("mf_status_signature") != status_signature:
    for key in [
        "mf_results", "mf_summary", "mf_input", "mf_input_mode", "mf_results_page",
        "mf_pathology_results", "mf_pathology_errors", "mf_pathology_signature",
    ]:
        st.session_state.pop(key, None)
    st.session_state["mf_status_signature"] = status_signature

if not selected_statuses:
    st.warning("Seleziona almeno uno stato per avviare la ricerca.")

run_disabled = input_df is None or input_df.empty or not selected_statuses
if st.button("Avvia ricerca", type="primary", use_container_width=True, disabled=run_disabled):
    st.session_state["mf_results_page"] = 1
    for key in ["mf_pathology_results", "mf_pathology_errors", "mf_pathology_signature"]:
        st.session_state.pop(key, None)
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
        with st.spinner("Ricerca completa degli studi Interventional con sedi in Italia..."):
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
    st.divider()
    st.subheader("3. Risultati della ricerca molecolare")
    m1, m2, m3 = st.columns(3)
    m1.metric("Studi italiani Interventional aperti", summary["studies_retrieved"])
    m2.metric("Corrispondenze", len(results))
    m3.metric("Geni interrogati", len(summary["terms"]))

    if summary["query_errors"]:
        st.error(
            f"{len(summary['query_errors'])} query non sono riuscite. "
            "Le altre query sono state completate; consulta il log nell'esportazione. "
            "In presenza di errori, la ricerca complessiva non è completa."
        )

    pathology_results = st.session_state.get("mf_pathology_results")
    pathology_errors = st.session_state.get("mf_pathology_errors", [])

    if results:
        st.divider()
        st.subheader("4. Affina i risultati per istopatologia con AI")
        st.markdown(
            "Inserisci la diagnosi istopatologica: l'AI analizzerà **soltanto gli studi già recuperati** "
            "nella fase molecolare. Non verranno eseguite nuove ricerche su ClinicalTrials.gov."
        )
        pathology_query = st.text_area(
            "Diagnosi istopatologica",
            key="mf_pathology_query_input",
            height=90,
            placeholder="Es. Colangiocarcinoma intraepatico a piccoli dotti",
        )
        pathology_signature = hashlib.sha256(pathology_query.strip().encode("utf-8")).hexdigest()
        if st.session_state.get("mf_pathology_signature") not in (None, pathology_signature):
            st.session_state.pop("mf_pathology_results", None)
            st.session_state.pop("mf_pathology_errors", None)
            pathology_results = None
            pathology_errors = []
        gemini_key = _get_gemini_api_key()
        with st.expander("Configurazione Gemini API", expanded=not bool(gemini_key)):
            if gemini_key:
                st.success(f"Chiave API rilevata. Modello configurato: `{GEMINI_MODEL}`.")
            else:
                st.markdown(
                    "Per attivare l'analisi, crea una chiave in [Google AI Studio](https://aistudio.google.com/api-keys) "
                    "e aggiungila alle **Secrets** dell'app Streamlit."
                )
                st.code('GEMINI_API_KEY = "inserisci_la_tua_chiave"', language="toml")
                st.caption("In Streamlit Cloud: Manage app → Settings → Secrets. Non inserire la chiave nel codice o in GitHub.")
        analyze_clicked = st.button(
            "Analizza gli studi con AI",
            type="primary",
            use_container_width=True,
            disabled=(not pathology_query.strip() or not gemini_key),
        )
        if analyze_clicked:
            ai_progress = st.progress(0)
            ai_status = st.empty()

            def update_ai_progress(done: int, total: int, last_nct: str):
                ai_progress.progress(done / max(total, 1))
                ai_status.text(f"Analisi AI: gruppo {done}/{total} completato (ultimo studio: {last_nct}).")

            try:
                with st.spinner("Gemini sta classificando gli studi già recuperati..."):
                    pathology_results, pathology_errors = analyze_pathology(
                        pathology=pathology_query.strip(),
                        results=results,
                        api_key=gemini_key,
                        progress_callback=update_ai_progress,
                    )
                st.session_state["mf_pathology_results"] = pathology_results
                st.session_state["mf_pathology_errors"] = pathology_errors
                st.session_state["mf_pathology_signature"] = pathology_signature
                ai_progress.progress(1.0)
                ai_status.text("Analisi istopatologica completata.")
            except Exception as exc:
                st.error(f"Errore durante l'analisi AI: {exc}")

        pathology_results = st.session_state.get("mf_pathology_results")
        pathology_errors = st.session_state.get("mf_pathology_errors", [])
        if pathology_results:
            counts = {label: 0 for label in ALL_PATHOLOGY_LABELS}
            for item in pathology_results.values():
                category = item.get("Matching istopatologico", "Non valutato")
                counts[category] = counts.get(category, 0) + 1
            st.markdown("**Riepilogo matching istopatologico**")
            metric_cols = st.columns(5)
            for col, label in zip(metric_cols, ALL_PATHOLOGY_LABELS):
                col.metric(label, counts.get(label, 0))
            if pathology_errors:
                st.warning(
                    f"{len(pathology_errors)} gruppi non sono stati analizzati correttamente. "
                    "Gli studi interessati sono marcati come 'Non valutato'."
                )
                with st.expander("Dettaglio errori dell'analisi AI"):
                    st.dataframe(pd.DataFrame(pathology_errors), use_container_width=True, hide_index=True)

    if results:
        flat = result_rows_for_export(results)
        display = pd.DataFrame(flat)
        preferred = [
            "Matching", "Gene", "Variante cDNA", "NCT ID", "Patologie", "Titolo",
            "Stato (IT)", "Fase", "Interventi", "Variante esatta nei criteri",
            "Gene nei criteri", "Città dei centri", "Centri (max 10)",
            "Ultimo aggiornamento", "URL",
        ]
        cols = [c for c in preferred if c in display.columns]

        pathology_results = st.session_state.get("mf_pathology_results")
        if pathology_results:
            for column in ["Matching istopatologico", "Motivazione AI", "Evidenza AI"]:
                display[column] = display["NCT ID"].map(
                    lambda nct, col=column: pathology_results.get(nct, {}).get(col, "Non valutato" if col == "Matching istopatologico" else "")
                )
                cols.append(column)
            selected_pathology_filter = st.selectbox(
                "Filtra per matching istopatologico",
                options=["Tutte le categorie"] + ALL_PATHOLOGY_LABELS,
                index=0,
            )
            display_to_show = display if selected_pathology_filter == "Tutte le categorie" else display[
                display["Matching istopatologico"] == selected_pathology_filter
            ]
        else:
            display_to_show = display

        rows_per_page = 20
        total_result_pages = max(1, math.ceil(len(display_to_show) / rows_per_page))
        st.markdown(
            f"**Pagina risultati** ({rows_per_page} righe per pagina; "
            f"{total_result_pages} pagine totali)"
        )
        page_selector_col, _ = st.columns([1, 7], gap="small")
        with page_selector_col:
            current_page = int(st.session_state.get("mf_results_page", 1))
            if current_page > total_result_pages:
                current_page = 1
                st.session_state["mf_results_page"] = 1
            selected_result_page = st.number_input(
                "Pagina",
                min_value=1,
                max_value=total_result_pages,
                value=current_page,
                step=1,
                key="mf_results_page",
            )
        start_row = (int(selected_result_page) - 1) * rows_per_page
        end_row = min(start_row + rows_per_page, len(display_to_show))
        if len(display_to_show):
            st.caption(f"Visualizzazione righe {start_row + 1:,}–{end_row:,} di {len(display_to_show):,}. L'esportazione include tutti i risultati recuperati.")
            st.dataframe(
                display_to_show.iloc[start_row:end_row][cols],
                use_container_width=True,
                hide_index=True,
                column_config={"URL": st.column_config.LinkColumn("ClinicalTrials.gov", display_text="Apri trial")},
            )
        else:
            st.info("Nessuno studio corrisponde al filtro istopatologico selezionato.")

        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            display[cols].to_excel(writer, sheet_name="Matches", index=False)
            st.session_state["mf_input"].to_excel(writer, sheet_name="Input", index=False)
            pd.DataFrame(summary["search_log"]).to_excel(writer, sheet_name="Search log", index=False)
            pd.DataFrame(summary["query_errors"]).to_excel(writer, sheet_name="Query errors", index=False)
            if pathology_results:
                pathology_export = pd.DataFrame([
                    {"NCT ID": nct, **values} for nct, values in pathology_results.items()
                ])
                pathology_export.to_excel(writer, sheet_name="Pathology AI", index=False)
        st.download_button(
            "Esporta risultati Excel",
            data=output.getvalue(),
            file_name="mutation_finder_results.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )
        csv_bytes = display[cols].to_csv(index=False).encode("utf-8-sig")
        st.download_button("Esporta risultati CSV", data=csv_bytes, file_name="mutation_finder_results.csv", mime="text/csv")
    else:
        st.info("Nessuna corrispondenza testuale trovata nei record recuperati. Questo non dimostra l'assenza di trial pertinenti: la nomenclatura delle varianti nei registri non è uniforme.")

    if summary["query_errors"]:
        with st.expander("Dettaglio errori API"):
            st.dataframe(pd.DataFrame(summary["query_errors"]), use_container_width=True, hide_index=True)
