# Mutation Finder v1.12

Applicazione Streamlit per cercare su ClinicalTrials.gov studi interventistici con almeno un centro in Italia, sulla base di geni e varianti molecolari.

## Ricerca molecolare

- **Paese:** almeno una sede in Italia; nel report vengono mostrate le sedi italiane.
- **Tipologia:** `INTERVENTIONAL`.
- **Stato:** selezionabile tramite cinque checkbox (`RECRUITING`, `NOT_YET_RECRUITING`, `ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`, `SUSPENDED`).
- **Ambito:** pan-tumorale; nessun filtro per istologia o plausibilità biologica.
- **Matching:** variante esatta (cDNA/proteica e alias) e gene-level.
- **Deduplicazione:** una riga per combinazione NCT ID + gene + tipo di matching. Le varianti esatte multiple dello stesso gene vengono raggruppate; le righe Gene-level restano separate e non mostrano varianti.
- **Paginazione API:** la ricerca segue i `nextPageToken` fino all'ultima pagina disponibile.

## Filtro per patologia

Dopo la ricerca molecolare, l'app raccoglie le singole condizioni indicate nella colonna `Patologie` dei trial recuperati.

- Le condizioni separate da punto e virgola vengono trattate come voci distinte.
- Il menu a tendina consente di selezionare una o più patologie. Non viene effettuata alcuna classificazione tramite LLM o API AI.
- Se vengono selezionate più patologie, vengono mostrati gli studi che contengono almeno una delle condizioni selezionate.
- Con la selezione vuota vengono mostrati tutti i risultati.
- Il filtro agisce sui risultati già recuperati e non effettua nuove chiamate a ClinicalTrials.gov.

## Filtro del titolo nella tabella

La tabella dei risultati usa **streamlit-aggrid** al posto del dataframe nativo di Streamlit, perché quest'ultimo non consente di aggiungere un filtro testuale personalizzato al menu dell'intestazione.

- Nella colonna **Titolo** è disponibile l'icona del filtro nell'intestazione.
- Cliccando l'icona si apre il filtro testuale `Contains`, nel quale inserire una parte del nome dello studio.
- Il filtro è applicato a tutti i risultati della patologia selezionata, non soltanto alla pagina attualmente visibile.
- Le esportazioni Excel e CSV includono le righe filtrate e rispettano l'ordinamento corrente.
- Gli altri campi mantengono l'ordinamento per colonna; non hanno un filtro testuale dedicato.

**Nota sull'interfaccia:** il filtro viene aperto dall'icona dedicata nell'intestazione della colonna Titolo. Non è un elemento aggiunto al menu contestuale nativo di `st.dataframe`, che non è personalizzabile; la tabella usa quindi un componente grid dedicato.

## Tabella ed esportazione

- 60 risultati per pagina, con paginazione integrata nella tabella.
- Riquadro dimensionato per mostrare circa 15 righe contemporaneamente; le righe restanti della pagina sono consultabili scorrendo nel riquadro.
- Il filtro per patologia e i pulsanti Excel/CSV restano nella barra sopra la tabella.
- I collegamenti ClinicalTrials.gov restano cliccabili nella colonna finale.

## Aspetto grafico

- Tema scuro fisso, sfondo nero, testo bianco e accento verde tenue.
- Sfondo con illustrazioni di kiwi in `assets/kiwi_background.png`.
- La configurazione del tema si trova in `.streamlit/config.toml`.

## Avvio su macOS

Richiede Python 3.10 o successivo per `streamlit-aggrid`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Dipendenze

- `streamlit`
- `pandas`
- `requests`
- `openpyxl`
- `streamlit-aggrid==1.2.1.post2`

## Test automatici

Eseguire dalla cartella `mutation_finder`:

```bash
python -m pytest -q
```


### v1.12 – Fix scrolling in the results grid

Fixed the React error that appeared while scrolling AG Grid rows. The ClinicalTrials.gov link cell renderer now returns an HTML string instead of a raw `HTMLAnchorElement`, and only renders links to `https://clinicaltrials.gov`. The molecular search, matching, filtering, grouping and exports are unchanged.


## Version 1.12

### Fix for scrolling the results table

The URL cell renderer now returns an HTML string instead of returning a raw `HTMLAnchorElement`. The previous implementation could trigger React error #31 when AG Grid mounted virtualized rows during scrolling. Links are rendered only for HTTPS URLs on `clinicaltrials.gov`.

The molecular search, matching rules, row grouping, header filtering, status filters, and exports are unchanged.
