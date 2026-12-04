# Mutation Finder v1.14

Applicazione Streamlit per cercare su ClinicalTrials.gov studi interventistici in tutto il mondo, sulla base di geni e varianti molecolari.

## Ricerca molecolare

- **Paese:** ricerca mondiale senza filtro geografico. Tutte le sedi e i Paesi dei centri sono conservati nel risultato.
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


## Filtro per Paese dei centri

Dopo la ricerca molecolare, l'app raccoglie i Paesi associati alle sedi dei trial recuperati.

- Il menu multiselezione `Paesi dei centri` consente di scegliere uno o più Paesi.
- Con la selezione vuota vengono mostrati gli studi di tutto il mondo.
- Se vengono selezionati più Paesi, sono mostrati gli studi che hanno almeno una sede in uno dei Paesi selezionati.
- Quando un Paese è selezionato, città e centri nel report e nelle esportazioni vengono limitati alle sedi dei Paesi scelti.
- Il filtro agisce localmente sui trial già recuperati e non effettua nuove chiamate a ClinicalTrials.gov.
- Gli studi senza sedi pubblicate restano visibili quando non è selezionato alcun Paese; non possono comparire quando viene applicato un filtro geografico.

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


### v1.14 – Ricerca mondiale e filtro per Paese

Rimosso il filtro geografico Italia dalle query e dai controlli locali. La ricerca comprende tutti i Paesi mantenendo i filtri di stato e tipologia `INTERVENTIONAL`. Tutte le sedi sono conservate nei risultati. Aggiunto il menu multiselezione `Paesi dei centri`, che filtra localmente gli studi e limita città/centri alle sedi dei Paesi selezionati.
