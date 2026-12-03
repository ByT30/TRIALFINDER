# Mutation Finder v0.7

Applicazione web locale per cercare su ClinicalTrials.gov studi che menzionano i geni e le varianti inseriti dall'utente.

## Filtri applicati

- **Paese:** almeno una sede in Italia. Nel report vengono visualizzate esclusivamente le sedi italiane, con una colonna dedicata alle città.
- **Tipologia:** `INTERVENTIONAL`. Gli studi `OBSERVATIONAL` ed `EXPANDED_ACCESS` sono esclusi.
- **Stato:** `RECRUITING`, `NOT_YET_RECRUITING`, `ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`, `SUSPENDED`. `SUSPENDED` viene incluso ma è segnalato come temporaneamente sospeso. `COMPLETED`, `TERMINATED`, `WITHDRAWN` e `UNKNOWN` sono esclusi.
- **Ambito:** pan-tumorale; nessun filtro per istologia o plausibilità biologica.

## Matching

- **Variante esatta:** una nomenclatura HGVS cDNA/proteica compare nel testo vicino al gene.
- **Gene-level:** il simbolo del gene compare nel testo del record.
- **TMB-H e biomarker-level:** non sono ricercati in questa versione; le righe TMB-H vengono escluse dall'input normalizzato.

I risultati mantengono le corrispondenze testuali gene-level e variante-specifiche. Non viene applicato un filtro di plausibilità biologica.

## Colonne dei risultati

Matching, Gene, Variante cDNA, NCT ID, Patologie (quinta colonna), Titolo, Stato (IT), Fase, Interventi, Variante esatta nei criteri, Gene nei criteri, Città dei centri, Centri (max 10), Ultimo aggiornamento, URL. Non vengono mostrate le colonne Variante aminoacidica, Tipologia studio e Paesi dei centri.

Le colonne relative a classificazione, ESCAT, VAF, sponsor, aree testuali ed estratti non vengono mostrate nei risultati. La colonna “Centri” riporta i nomi delle prime 10 strutture; “Città dei centri” riporta le rispettive città nello stesso ordine (una città può comparire più volte se ci sono più centri nella stessa sede geografica).

## Avvio su macOS

Richiede Python 3.9 o successivo. Aprire Terminale nella cartella `mutation_finder` ed eseguire:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

L'applicazione si apre nel browser su `http://localhost:8501`. Per arrestarla, tornare al Terminale e premere `Ctrl+C`.

## Limiti tecnici

- Ricerca via ClinicalTrials.gov API v2, con paginazione su `nextPageToken`.
- Le query inviate al registro contengono i simboli genici; le varianti cDNA/proteiche vengono confrontate localmente.
- La query inviata a ClinicalTrials.gov usa il simbolo del gene. Dopo il recupero dei record, il matching locale controlla sia la notazione HGVS cDNA (`c.`) sia quella proteica (`p.`), incluse alcune conversioni tra codici aminoacidici a tre e una lettera. La notazione proteica resta quindi utilizzata per il matching anche se non viene mostrata nella tabella dei risultati.
- Il motore fa matching testuale; non interpreta il contesto biologico.
- Il registro può avere informazioni di sede/stato non aggiornate in tempo reale. Verificare sempre la pagina NCT e contattare il centro italiano.
- La connessione live va verificata nell'ambiente in cui viene eseguita l'applicazione.
