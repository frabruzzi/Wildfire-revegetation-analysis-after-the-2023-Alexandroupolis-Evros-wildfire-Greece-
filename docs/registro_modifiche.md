# Registro delle modifiche – messa in funzione dei notebook

*Modifiche fatte il 13–14/12/2026 per far girare i notebook `01_recupero_dati` e `03_recupero` su Windows (Anaconda in `D:\Anaconda3`, ambiente `wildfire`). Per ogni modifica: problema, causa, cosa è cambiato e dove. Le sezioni seguono l'ordine in cui i problemi sono comparsi.*

## Riepilogo

| File | Tipo | Su git | Motivo |
|---|---|---|---|
| Kernel Jupyter `wildfire` (`%APPDATA%\jupyter\kernels\wildfire\kernel.json`) | nuovo, fuori dal progetto | no | crash del kernel |
| `.vscode/settings.json` | nuovo | no (in `.gitignore`) | attivazione dell'ambiente conda in VS Code |
| `.env` | nuovo | no (in `.gitignore`) | ID del progetto Earth Engine |
| `.env.example` | ripristinato | sì | era stato sovrascritto con l'ID reale |
| `src/wildfire/gee.py` | modificato | sì | lettura di `.env` + controllo del segnaposto |
| `src/wildfire/download.py` | modificato | sì | "User memory limit exceeded" di GEE |
| `config.yaml` | modificato | sì | blocchi di download più piccoli |
| `docs/02_recupero_dati.md` | aggiornato | sì | documenta la nuova dimensione dei blocchi |
| `data/processed/s2_reflectance_pre.part.tif` | cancellato | no | download incompleto |
| `data/` → `D:\wildfire-revegetation-data` | spostata, con collegamento | no | disco C: pieno |
| `data/processed/s2_monthly_soil/`, `soilgrids_0-15cm.tif`, `era5land_precip_maps.tif` | scaricati | no | dati richiesti dal notebook 03 |
| `src/wildfire/gee_data.py` | modificato | sì | SoilGrids scaricato tutto nodata |
| `data/processed/soilgrids_0-15cm.tif` | riscaricato | no | SoilGrids scaricato tutto nodata |

## 1. Crash del kernel all'avvio del notebook

**Sintomo.** Il kernel si chiudeva da solo ("The Kernel crashed…"), preceduto dall'avviso `Could not detect GDAL data files. Set GDAL_DATA…`.

**Causa.** VS Code avviava il Python dell'ambiente `wildfire` **senza `conda activate`** (conda non è nel PATH di sistema). Senza attivazione:
- le cartelle delle DLL dell'ambiente (`Library\bin` ecc.) non sono nel PATH, quindi numpy non riesce a usare la libreria MKL: il primo prodotto tra matrici (eseguito da matplotlib quando disegna il perimetro nella cella 3) termina il processo con l'errore Windows `0xc06d007f`;
- non vengono impostate `GDAL_DATA` e `PROJ_DATA` (da qui l'avviso di GDAL).

I pacchetti erano installati correttamente (tutti da conda-forge): con l'ambiente attivato lo stesso codice funziona.

**Modifiche.**
- `.vscode/settings.json` (nuovo): indica a VS Code dove si trova conda e quale interprete usare. Da solo non è bastato.
  ```json
  "python.condaPath": "D:\\Anaconda3\\Scripts\\conda.exe",
  "python.defaultInterpreterPath": "D:\\Anaconda3\\envs\\wildfire\\python.exe",
  "python.terminal.activateEnvironment": true
  ```
  (La riga `"python.terminal.useEnvFile": true` è stata aggiunta dopo, a mano.)
- **Kernel Jupyter "Python (wildfire)"** (soluzione definitiva), registrato con `ipykernel install --user --name wildfire`. Nel suo `kernel.json` sono scritte le stesse variabili che imposterebbe `conda activate`, quindi funziona comunque venga avviato:
  - `PATH` con in testa le cartelle dell'ambiente (`envs\wildfire`, `Library\mingw-w64\bin`, `Library\usr\bin`, `Library\bin`, `Scripts`, `bin`);
  - `CONDA_PREFIX`, `GDAL_DATA`, `GDAL_DRIVER_PATH`, `PROJ_DATA`;
  - `SSL_CERT_FILE`, `SSL_CERT_DIR` (certificati per le connessioni https, quindi anche per Earth Engine).

  Verifica: il kernel avviato senza attivazione esegue import, `build_aoi` e grafico senza errori. In VS Code va scelto da *Select Kernel → Select Another Kernel… → Jupyter Kernel… → Python (wildfire)*. Se l'ambiente conda viene spostato o ricreato, il kernel va registrato di nuovo.

## 2. Progetto Google Earth Engine

**Sintomo.** `RuntimeError: Imposta GEE_PROJECT nel file .env`.

**Cause e modifiche.**
1. Il file `.env` non esisteva (c'era solo il modello `.env.example`). → Creato `.env`:
   ```
   GEE_PROJECT=remote-sensing-wildfire
   ```
2. `load_dotenv` non sovrascrive una variabile già presente nel processo, anche se vuota. → In `src/wildfire/gee.py`:
   ```python
   load_dotenv(ROOT / ".env", override=True)   # .env vince su variabili già presenti (anche vuote) nel kernel
   ```
3. Il segnaposto era stato sostituito con l'ID reale in due file (probabilmente con un trova-e-sostituisci), quindi il controllo che riconosce il valore d'esempio rifiutava il progetto vero. → Ripristinato in entrambi:
   - `src/wildfire/gee.py`: `if not project or project == "il-tuo-progetto-gee":`
   - `.env.example`: `GEE_PROJECT=il-tuo-progetto-gee`

   L'ID reale deve stare **solo** in `.env`, che non va su git.

**Passaggi fuori dal codice.** Login con `earthengine authenticate` (dal terminale: `& "D:\Anaconda3\envs\wildfire\Scripts\earthengine.exe" authenticate`) e registrazione del progetto Google Cloud a Earth Engine per uso non commerciale, dalla pagina *Earth Engine → Configuration* della console di Google Cloud.

## 3. Download: "User memory limit exceeded"

**Sintomo.** `download_reference` si fermava su un blocco (`RuntimeError: Blocco (1024, 1024, 1024, 1024) fallito: User memory limit exceeded.`).

**Causa.** Il composito di riflettanza "pre" è la mediana di quattro estati (2019–2022), cioè centinaia di scene, ciascuna già mascherata (SCL + Cloud Score+) e con le bande a 10 m aggregate a 20 m. Su un blocco da 1024 × 1024 pixel il calcolo supera la memoria che GEE concede a una singola richiesta `computePixels`.

**Modifiche.**
- `config.yaml`: `download.tile_px` da 1024 a **512**. Ogni richiesta usa circa un quarto della memoria; le richieste per immagine passano da circa 9 a circa 35.
- `src/wildfire/download.py`: divisione automatica dei blocchi. Se una richiesta fallisce per memoria, il blocco viene diviso in 4 sotto-blocchi, scaricati e ricomposti nella posizione giusta, ripetendo se serve fino a blocchi di 128 px (`MIN_SPLIT_PX`). Gli altri errori seguono la logica di prima (nuovi tentativi per errori temporanei, altrimenti stop con messaggio). Nuova funzione `_split_fetch`, chiamata da `_fetch_block`. La ricomposizione è stata verificata in locale con una finta Earth Engine. Con blocchi da 512 px tutti i download successivi (compositi pre/post, ancillari, serie mensili) sono andati a buon fine.
- `docs/02_recupero_dati.md` (§ "Come"): blocchi da 512 × 512 pixel, motivo del cambio e divisione automatica.
- Cancellato `data/processed/s2_reflectance_pre.part.tif`, rimasto incompleto dal download interrotto.

**Effetto sui dati.** Nessuno: la dimensione dei blocchi cambia solo come vengono fatte le richieste, non i valori dei pixel né la griglia (UTM 35N, 20 m).

## 4. Download mensile: disco C: pieno

**Sintomo.** `download_monthly` si fermava al mese 2021-07 con `RasterioIOError: Write failed` (`TIFFAppendToStrip: Write error at scanline 1792`).

**Causa.** Il disco C: aveva 0 MB liberi. I dati scaricati occupavano 1,5 GB e la serie mensile completa richiede ancora 2–3 GB.

**Modifiche.**
- La cartella `data\` è stata spostata su `D:\wildfire-revegetation-data` (copia verificata: 63 file, stessa dimensione in byte) e al suo posto c'è un **collegamento di cartella** (junction di Windows) `data` → `D:\wildfire-revegetation-data`. Codice, `config.yaml` e notebook non cambiano: continuano a usare `data/...`, ma i file vengono letti e scritti su D:.
- Cancellato `data/processed/s2_monthly/s2_indices_2021-07.part.tif` (incompleto): rilanciando il download si riparte da 2021-07 e i mesi già scaricati vengono tenuti.

Su un altro computer `data\` è una cartella normale: il collegamento riguarda solo questa macchina e non va su git (`data/` è nel `.gitignore`).

## 5. Dati mancanti per il notebook 03

**Sintomo.** `FileNotFoundError: …\data\processed\s2_monthly_soil\inventory.csv` alla cella `cover = rc.strata_monthly(...)`.

**Causa.** Il notebook 01 scarica solo gli indici mensili; la serie "soil" (BSI, frazione di suolo nudo e di aree scure da SCL) e SoilGrids si scaricano con lo script, come indicato nella sua intestazione.

**Cosa è stato fatto.** Nessuna modifica al codice. Eseguito, con l'ambiente attivato:
```
python scripts/01_download_data.py --only ancillary soil
```
Risultato: SoilGrids e mappe ERA5 scaricati (CORINE e DEM erano già presenti e sono stati saltati); serie soil completa, 95 mesi su 95 (2019-01 → 2026-11), tutti con almeno una scena, circa 1 h 30 min (~58 s per mese). Il log è in `D:\wildfire-revegetation-data\download_soil.log`.

## 6. SoilGrids vuoto (notebook 03, sezione sul suolo)

**Sintomo.** `IndexError: index -1 is out of bounds for axis 0 with size 0` in `np.percentile`: nell'area analizzata non restava nessun valore di SoilGrids.

**Causa.** `data/processed/soilgrids_0-15cm.tif` conteneva solo nodata (-32768) in tutte e quattro le bande. Il dato su Earth Engine c'è (argilla 228 g/kg al centro dell'incendio); il problema era `unmask(-32768)` in `gee_data.soilgrids`: con l'opzione predefinita `sameFootprint=True` l'"impronta" dell'asset, in proiezione Mollweide globale, viene calcolata male e `computePixels` restituisce tutto mascherato sulla nostra griglia. Gli altri raster (CORINE, DEM, ERA5, compositi) erano già corretti.

**Modifiche.**
- `src/wildfire/gee_data.py`, funzione `soilgrids`: `unmask(-32768, False)` (cioè `sameFootprint=False`).
- `data/processed/soilgrids_0-15cm.tif` riscaricato: 93,2 % di pixel validi (il resto è mare), argilla 11,7–47,6 %, sabbia 20,0–55,9 %, carbonio organico 16,3–76,8 g/kg, scheletro 9,0–24,3 % vol.

Il metodo non cambia (media pesata 0–15 cm, ricampionamento bilineare sulla griglia a 20 m).

## 7. Revisione di metodo e testi (28/12/2026)

Dopo un controllo di codice e risultati dei notebook.

**Modello di recupero** (`src/wildfire/recovery.py`, `fit_asymptotic`). Aggiunto un ciclo annuale (coseno e seno) al modello con asintoto, che resta lineare per τ fissato. Nuove colonne: `R0_obs` (deficit osservato a settembre 2023), `R_last12` e `P_last12` (deficit e % recuperata osservati negli ultimi 12 mesi), `season_amp` (ampiezza del ciclo stagionale) e `plateau_ok` (plateau stimabile). Le curve restituite sono (mesi, trend, modello completo). Motivo ed effetto sui risultati in `docs/04_recupero.md`, sezione 4.4.

**Media mobile** (notebook 03, funzione `roll`): `min_periods` da 6 a 12, quindi solo finestre complete. Toglie la falsa "risalita" del 2026 al bordo della serie.

**Testi corretti** (notebook 03, `docs/04`, `docs/05`, report):
- NDVI "10 punti avanti all'NBR nelle classi moderate": vale per la classe moderata-bassa (+9), non per la moderata-alta (−8);
- verifica agricola, criterio 2: si confronta la variazione della differenza (−0.08 nei campi, −0.16 nella vegetazione naturale), non la differenza con zero; l'esclusione si regge sul criterio 1;
- ΔR²cv di suolo e pioggia in `docs/04` aggiornati al piano lineare (erano quelli del polinomio di 3° grado);
- effetto del carbonio organico: è un danno iniziale minore, non un recupero più rapido;
- segno della formula del deficit per pixel (notebook 03, sezione 5);
- limite aggiunto: il ΔR²cv della severità è in parte meccanico, perché la % recuperata è divisa per il deficit iniziale.
- tolti i rimandi alla bozza e alle versioni precedenti dai testi dei notebook 02 e 03 (restano qui e nei docs, dove servono a spiegare le scelte) e dal report, tranne l'introduzione, che presenta il lavoro come revisione.

Notebook 03 rieseguito per intero; figure e CSV in `data/processed/` rigenerati.

## 8. Secondo controllo dei risultati (29/12/2026)

Controllo di coerenza tra i tre notebook (aree, tabelle, conclusioni). Nessun codice di calcolo cambiato, nessun notebook rieseguito; corretti solo testi e documentazione.

- **Offset del dNBR per gruppo**: il report diceva che l'offset unico *sovrastima* la severità delle praterie; la sottostima (offset proprio 0.001 contro 0.047). Corretti report e `docs/03`.
- **Confronto NDVI/NBR**: i valori citati (+19, +9, −8 punti, 74–78%) dividevano per l'R₀ osservato di settembre 2023, mentre `P_last12` di NBR divide per l'R₀ del modello. Ricalcolati con lo stesso denominatore: +14, +7, −6 punti, 76–79%. Corretti notebook 03 (conclusioni) e `docs/05`.
- **Definizione di `P_last12`** esplicitata (denominatore R₀ destagionalizzato) in notebook 03, `docs/04`, `recovery.py` e report.
- **Limiti aggiunti**: regressione verso la media nella definizione degli strati; ΔR²cv della pioggia +0.05 nelle latifoglie, probabilmente un gradiente spaziale.
