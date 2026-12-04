# Mutation Finder v1.9

Applicazione Streamlit per cercare su ClinicalTrials.gov studi interventistici con almeno un centro in Italia, sulla base di geni e varianti molecolari. Dopo la ricerca, i risultati possono essere filtrati usando le singole patologie riportate da ClinicalTrials.gov.

## Ricerca molecolare

- **Paese:** almeno una sede in Italia; nel report vengono mostrate le sedi italiane.
- **Tipologia:** `INTERVENTIONAL`.
- **Stato:** selezionabile tramite cinque checkbox (`RECRUITING`, `NOT_YET_RECRUITING`, `ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`, `SUSPENDED`).
- **Ambito:** pan-tumorale; nessun filtro per istologia o plausibilità biologica.
- **Matching:** variante esatta (cDNA/proteica e alias) e gene-level.
- **Paginazione:** la ricerca segue i `nextPageToken` fino all'ultima pagina disponibile.

## Filtro per patologia

Dopo la ricerca molecolare, l'app raccoglie le singole condizioni indicate nella colonna `Patologie` dei trial recuperati.

- Le condizioni separate da punto e virgola vengono trattate come voci distinte.
- Il menu a tendina consente di selezionare una o più patologie. Non viene effettuata alcuna classificazione tramite LLM o API AI.
- Se vengono selezionate più patologie, vengono mostrati gli studi che contengono almeno una delle condizioni selezionate.
- Con la selezione vuota vengono mostrati tutti i risultati.
- Il filtro agisce sui risultati già recuperati e non effettua nuove chiamate a ClinicalTrials.gov.

## Tabella ed esportazione

- 60 risultati per pagina.
- Riquadro della tabella dimensionato per mostrare circa 15 righe contemporaneamente; le righe restanti della pagina sono consultabili scorrendo nel riquadro.
- Il selettore della pagina e il filtro per patologia sono affiancati nella barra dei controlli.
- I pulsanti di esportazione Excel e CSV sono posizionati all’estrema destra della stessa barra.
- Le esportazioni Excel e CSV includono tutti i risultati corrispondenti al filtro per patologia selezionato, non soltanto la pagina visualizzata.

## Avvio su macOS

Richiede Python 3.9 o successivo.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Dipendenze

- streamlit
- pandas
- requests
- openpyxl

## Test automatici

Eseguire dalla cartella `mutation_finder`:

```bash
python -m pytest -q
```


## Aspetto grafico

La versione 1.2 ha introdotto lo sfondo nero con illustrazioni di kiwi in verde `#B0FF32`. Le linee dell'immagine sono state assottigliate e l'opacità del tratto è stata ridotta all'80%. Le maschere nere dietro le aree testuali mantengono leggibili i contenuti. La barra dei controlli allinea verticalmente il selettore pagina, il filtro per patologia e i pulsanti di esportazione. La tabella mostra circa 15 righe nel riquadro e mantiene 60 risultati per pagina. I pulsanti principali e le selezioni utilizzano un verde più tenue. L’immagine è inclusa in `assets/kiwi_background.png`.


## Intestazione e stile dei controlli (v1.5)

- Titolo `Mutation Finder v1.5` posizionato nella parte alta della pagina; rimossa la decorazione superiore di Streamlit.
- Sottotitolo aggiornato in `Ricerca di trial su ClinicalTrials.gov`, allineato al titolo e più vicino ad esso.
- Checkbox selezionate e pulsanti `Avvia ricerca`, `Esporta Excel` ed `Esporta CSV` utilizzano il verde tenue `#A8D66D`, con testo nero.
- Le maschere nere per la leggibilità non vengono applicate all'interno delle etichette dei pulsanti.


## Dimensioni dei controlli e titoli delle sezioni (v1.6)

- I pulsanti `Esporta Excel` ed `Esporta CSV` hanno la stessa larghezza, leggermente ridotta rispetto alla versione precedente.
- Il menu `Patologie` occupa circa metà della larghezza precedente.
- Rimossa la numerazione dai titoli delle sezioni.


## Contrasto del testo (v1.7)

- Il testo ordinario dell'interfaccia, incluse intestazioni, descrizioni, etichette, checkbox, selezioni, metriche e testo della tabella, utilizza il bianco puro `#FFFFFF` per migliorare il contrasto sullo sfondo nero.
- I testi dei pulsanti mantengono il colore scuro già previsto sul verde tenue, per conservare il contrasto dei controlli principali.


### v1.8
- Il messaggio di riconoscimento della tabella molecolare mantiene un solo banner verde: rimosso lo sfondo nero interno al testo dell’avviso.


## Identità grafica uniforme (v1.9)

- Aggiunta `.streamlit/config.toml` con tema scuro fisso, sfondo nero, testo bianco e accento verde tenue: l'aspetto iniziale non dipende più dalle preferenze di tema del sistema operativo o del browser.
- `color-scheme: dark` viene applicato anche ai controlli nativi del browser.
- I banner di riconoscimento della lista di geni e della tabella molecolare hanno colori definiti esplicitamente, evitando differenze tra temi chiari e scuri.
- Nei risultati e nelle esportazioni, la colonna `Variante cDNA` viene lasciata vuota per le righe con matching `Gene-level`; il valore resta disponibile nel profilo di input e nel motore di matching.

Per il deployment, mantenere `.streamlit/config.toml` nella directory `.streamlit` alla radice della repository, accanto a `app.py`.
