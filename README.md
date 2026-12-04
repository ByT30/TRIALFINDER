# Mutation Finder v1.0

Applicazione Streamlit per cercare su ClinicalTrials.gov studi interventistici con almeno un centro in Italia, sulla base di geni e varianti molecolari. La v1.0 aggiunge una seconda fase facoltativa di classificazione istopatologica tramite Gemini, applicata esclusivamente agli studi già recuperati dalla ricerca molecolare.

## Ricerca molecolare (fase 1)

- **Paese:** almeno una sede in Italia; nel report vengono mostrate le sedi italiane.
- **Tipologia:** `INTERVENTIONAL`.
- **Stato:** selezionabile tramite cinque checkbox (`RECRUITING`, `NOT_YET_RECRUITING`, `ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`, `SUSPENDED`).
- **Ambito:** pan-tumorale; nessun filtro per istologia o plausibilità biologica.
- **Matching:** variante esatta (cDNA/proteica e alias) e gene-level.
- **Paginazione:** la ricerca segue i `nextPageToken` fino all'ultima pagina disponibile.
- **Risultati:** 20 righe per pagina; esportazione Excel e CSV.

## Affinamento AI per istopatologia (fase 2)

Dopo aver completato la ricerca molecolare:

1. Inserire una diagnosi istopatologica nel campo dedicato.
2. Premere **Analizza gli studi con AI**.
3. Gemini analizza soltanto gli studi già recuperati. Non vengono eseguite nuove query a ClinicalTrials.gov.
4. Gli studi vengono classificati in quattro categorie:
   - `Equivalente`: stessa patologia, sinonimo o denominazione sostanzialmente equivalente.
   - `Molto affine`: sottotipo o variante istologica strettamente correlata.
   - `Correlata`: categoria più ampia che può comprendere la diagnosi o patologia chiaramente collegata.
   - `Non identificata`: il testo disponibile non supporta una relazione riconoscibile.
5. L'app mostra una motivazione e, quando disponibile, una breve evidenza testuale. Le citazioni generate dal modello vengono mantenute soltanto se corrispondono letteralmente al testo dello studio fornito.
6. È possibile filtrare la tabella per categoria di matching istopatologico. Le esportazioni comprendono tutti i risultati recuperati e le colonne AI, se l'analisi è stata eseguita.

Ogni NCT ID viene analizzato una sola volta, anche se compare in più righe per geni diversi. I record vengono inviati al modello in gruppi di cinque. Se un gruppo non viene elaborato, gli studi corrispondenti sono marcati `Non valutato` e l'errore viene mostrato nell'interfaccia.

### Modello e API

- Provider: Google Gemini Developer API.
- Modello predefinito: `gemini-3.8-flash`.
- Chiamata tramite endpoint REST `generateContent` con risposta JSON strutturata.
- La funzionalità AI è facoltativa; la ricerca molecolare continua a funzionare anche senza chiave Gemini.

### Configurazione su Streamlit Community Cloud

1. Creare una chiave API in [Google AI Studio](https://aistudio.google.com/api-keys).
2. Aprire l'app su Streamlit Community Cloud.
3. Selezionare **Manage app → Settings → Secrets**.
4. Inserire:

```toml
GEMINI_API_KEY = "INSERISCI_LA_TUA_CHIAVE"
```

5. Salvare e riavviare l'app se Streamlit non rileva automaticamente la modifica.

Non inserire la chiave API nei file Python, nel repository GitHub o in `requirements.txt`.

Per l'esecuzione locale è possibile impostare la variabile d'ambiente `GEMINI_API_KEY`, oppure creare `.streamlit/secrets.toml` nella cartella del progetto con la stessa sintassi TOML. Non caricare `secrets.toml` su GitHub.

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

Non è richiesto un SDK Python aggiuntivo per Gemini: l'app utilizza `requests` già presente nelle dipendenze.

## Test automatici

Eseguire dalla cartella `mutation_finder`:

```bash
python -m pytest -q
```

I test dell'AI utilizzano risposte simulate: non consumano quota Gemini e non richiedono una API key.
