# Mutation Finder v1.13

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

## Filtri per tutte le colonne della tabella

La tabella dei risultati usa **streamlit-aggrid** al posto del dataframe nativo di Streamlit, così ogni colonna dispone di un filtro direttamente nella propria intestazione.

- Tutte le colonne, inclusi Matching, Gene, Variante cDNA, NCT ID, Patologie, Titolo, Stato, Fase, Interventi, città, centri, data e URL, dispongono di un filtro testuale `Contains`.
- Cliccando l'icona del filtro nell'intestazione si può cercare una parte del contenuto di quella colonna.
- È possibile applicare contemporaneamente filtri su più colonne.
- I filtri agiscono su tutti i risultati della patologia selezionata, non soltanto sulla pagina attualmente visibile.
- Le esportazioni Excel e CSV includono le righe filtrate e rispettano l'ordinamento corrente.
- I filtri utilizzano le funzionalità Community di AG Grid; non sono richiesti moduli Enterprise.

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


## Cronologia versioni

### v1.12 – Fix scorrimento tabella

Il renderer dei link ClinicalTrials.gov restituisce markup HTML anziché un oggetto `HTMLAnchorElement`, evitando l'errore React #31 quando AG Grid monta le righe durante lo scorrimento. I link vengono mostrati soltanto per URL HTTPS sul dominio ufficiale `clinicaltrials.gov`.

### v1.13 – Filtri su tutte le colonne

Aggiunto il filtro testuale `Contains` nell'intestazione di ogni colonna della tabella, non soltanto in Titolo. È possibile combinare più filtri; ordinamento, paginazione, link ai trial ed esportazioni restano invariati.
