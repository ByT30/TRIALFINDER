# Mutation Finder
## v1.22
- Corretto il riconoscimento delle intestazioni inglesi: il parser le normalizza localmente prima di richiamare il motore, evitando dipendenze da versioni precedenti di `mutation_finder_core.py`.
- Supportati `Variant.cDNA`, `Mutation.AA`, `Allele frequency`, `Pathogenicity` ed `ESCAT class`, anche con colonne vuote intermedie e tabelle Markdown/TSV.
- Nessuna modifica alla ricerca ClinicalTrials.gov o al matching.

## v1.21
- Corretto il parser per riconoscere anche le tabelle incollate in formato Markdown/pipe (`| ... |`), oltre alle tabelle TSV copiate da Excel.
- Le righe separatrici Markdown (`| --- | :---: |`) e le intestazioni in grassetto vengono gestite correttamente.
- Mantenuto il riconoscimento delle intestazioni italiane e dei nuovi alias inglesi.
- Nessuna modifica alla ricerca ClinicalTrials.gov o al matching.

## v1.20
- Aggiunti alias per intestazioni NGS alternative in inglese: `Variant.cDNA`, `Mutation.AA`, `Allele frequency`, `Pathogenicity` ed `ESCAT class`.
- Le intestazioni vengono normalizzate ignorando maiuscole, minuscole e punteggiatura.
- Le colonne vuote/separatori tra le intestazioni vengono ignorate.
- Nessuna modifica al motore di ricerca o al matching.

## v1.19

- Corretto il rendering della colonna URL: usa un componente AG Grid basato su classe (`init` / `getGui`) invece di restituire markup HTML come testo o un elemento DOM direttamente a React.

- L'icona cliccabile apre lo studio ufficiale ClinicalTrials.gov in una nuova scheda.

- Mantenuti larghezza fissa di 64 px, filtri, ordinamento e paginazione.



## v1.18

- La colonna URL è stata spostata all’inizio della tabella.

- L’URL è rappresentato da un’icona cliccabile in una colonna fissa larga 64 px.

- Il collegamento apre lo studio ufficiale ClinicalTrials.gov in una nuova scheda.





##

- La colonna URL è la prima colonna, larga 64 px, con collegamento esterno compatto cliccabile.

- Il link apre lo studio ufficiale ClinicalTrials.gov in una nuova scheda.

- La colonna URL mantiene il filtro testuale nell’intestazione.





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





## Ambito geografico e filtro per Paese dei centri



In `Impostazioni`, il gruppo `Paesi selezionati` permette di includere una o più macro-aree geografiche: `Italia`, `Europa` e `Resto del mondo`. Tutte e tre sono selezionate inizialmente. La classificazione di Europa è geografica, non basata sull'appartenenza all'Unione europea: comprende i Paesi europei e i Paesi transcontinentali con territorio in Europa (Russia, Turchia, Kazakistan, Georgia e Azerbaigian); l'Italia è una categoria separata e Cipro non viene incluso nella categoria geografica Europa.



Il filtro geografico viene applicato localmente ai risultati mondiali già recuperati, senza aggiungere interrogazioni API. Se viene selezionata una combinazione di aree, sono mantenuti gli studi con almeno un centro in una delle aree selezionate e le relative sedi vengono limitate a quelle aree. Se tutte e tre le aree sono selezionate, vengono mantenuti tutti i risultati mondiali, inclusi gli studi senza sedi pubblicate.



Dopo il filtro geografico, il menu multiselezione `Paesi dei centri` consente di restringere ulteriormente i risultati a uno o più Paesi specifici. Città e centri nel report e nelle esportazioni vengono limitati alle sedi dei Paesi selezionati. Anche questo filtro agisce localmente, senza nuove chiamate a ClinicalTrials.gov.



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



- Tema scuro fisso, indipendente dalle preferenze del sistema operativo e del browser.

- Sfondo esterno antracite (`#303030`) con illustrazioni decorative trasparenti in `assets/kiwi_background.png`.

- Pannello centrale nero con opacità del 90%, continuo lungo tutta l'altezza della pagina; i margini laterali decorati restano visibili durante lo scorrimento.

- Testo bianco e accento verde tenue.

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



Il renderer dei link ClinicalTrials.gov è stato introdotto per rendere cliccabili gli URL. Nella v1.19 è stato aggiornato a un componente AG Grid basato su classe per evitare sia la visualizzazione del markup HTML come testo sia l'errore React #31 durante lo scorrimento delle righe virtualizzate.



### v1.13 – Filtri su tutte le colonne



Aggiunto il filtro testuale `Contains` nell'intestazione di ogni colonna della tabella, non soltanto in Titolo. È possibile combinare più filtri; ordinamento, paginazione, link ai trial ed esportazioni restano invariati.





### v1.14 – Ricerca mondiale e filtro per Paese



Rimosso il filtro geografico Italia dalle query e dai controlli locali. La ricerca comprende tutti i Paesi mantenendo i filtri di stato e tipologia `INTERVENTIONAL`. Tutte le sedi sono conservate nei risultati. Aggiunto il menu multiselezione `Paesi dei centri`, che filtra localmente gli studi e limita città/centri alle sedi dei Paesi selezionati.



### v1.15 – Selezione per macro-area geografica



Aggiunti in Impostazioni i checkbox `Italia`, `Europa` e `Resto del mondo`, selezionati inizialmente. Europa è definita geograficamente, non secondo l'UE. Il filtro viene applicato localmente ai trial e alle sedi già recuperati; il menu `Paesi dei centri` continua a consentire un ulteriore filtro per singolo Paese.



### v1.16 – Pannello centrale continuo



Lo sfondo esterno passa ad antracite; aggiunto un pannello nero al 90% di opacità dietro l'intero contenuto della pagina, esteso per tutta l'altezza del contenitore principale. Il motivo decorativo rimane visibile nei margini laterali durante lo scorrimento. Nessuna modifica ai controlli, al layout interno, ai filtri o al motore di ricerca.





### v1.17 – Pannello centrale unico



Rimossi gli sfondi neri individuali da testi, titoli, didascalie, etichette dei widget e metriche. Tutti i contenuti ordinari restano trasparenti e poggiano sull'unico pannello centrale nero al 90% di opacità, continuo per tutta l'altezza del contenitore principale. Lo sfondo antracite decorato resta visibile soltanto nei margini laterali. I banner funzionali di riconoscimento input (`mf-alert`) mantengono il proprio colore semantico; non vengono trasformati in riquadri neri separati.
