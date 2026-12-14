# Rivegetazione dopo l'incendio di Alexandroupolis–Evros (2023)

Progetto per il corso *Physical Sensors and Systems for Environmental Imaging – Optical Remote Sensing* (UniMiB).
Con Sentinel-2 e Google Earth Engine si studiano la **severità** dell'incendio Copernicus EMS **EMSR686** (Grecia, agosto 2023, circa 94.000 ha) e la **dinamica della rivegetazione** fino al 2026, per classe di severità e tipo di vegetazione.

- Impostazione, domande di ricerca e scelte di metodo: [`docs/01_impostazione_progetto.md`](docs/01_impostazione_progetto.md)
- Recupero dei dati: [`docs/02_recupero_dati.md`](docs/02_recupero_dati.md)
- Esplorazione delle immagini e severità: [`docs/03_severita.md`](docs/03_severita.md)
- Dinamica della rivegetazione: [`docs/04_recupero.md`](docs/04_recupero.md)
- **Sintesi dei risultati**: [`docs/05_sintesi_risultati.md`](docs/05_sintesi_risultati.md)
- **Report scientifico (LaTeX, inglese)**: [`report/main.tex`](report/main.tex)

## Struttura

```
config.yaml              parametri (date, griglia, soglie, collezioni GEE)
src/wildfire/            codice riutilizzabile (pacchetto Python)
  config.py              lettura della configurazione
  gee.py                 autenticazione Earth Engine
  aoi.py                 perimetro EMS e griglia comune a 20 m
  gee_data.py            espressioni GEE: maschera nuvole, indici, compositi, CORINE, DEM, ERA5
  download.py            download a blocchi in GeoTIFF locali
  io.py                  lettura dei raster, maschere (perimetro, controllo), gruppi CORINE
  severity.py            dNBR corretto, RdNBR, RBR, classi USGS, tabelle
  recovery.py            serie per strato, deficit residuo, trend, clima
scripts/01_download_data.py   scarica tutto da terminale
notebooks/01_data_download.ipynb   download commentato + controlli di qualità
notebooks/02_burn_severity.ipynb   RGB, istogrammi, scatter plot, severità
notebooks/03_recovery.ipynb        curve di recupero, copertura del suolo, clima, esposizione, verifiche
docs/                    documentazione del progetto
data/raw/                dati scaricati a mano (non versionati)
data/processed/          dati prodotti dagli script (non versionati)
figures/                 figure per la relazione
```

## Installazione (una volta sola)

1. **Ambiente Python** (consigliato conda/miniforge, soprattutto su Windows):
   ```bash
   conda env create -f environment.yml
   conda activate wildfire
   pip install -e .
   ```
   In alternativa, con un virtualenv: `pip install -r requirements.txt` e poi `pip install -e .`
2. **Google Earth Engine**: serve un progetto Google Cloud registrato per uso non commerciale (lo stesso del notebook di test del corso). Copia `.env.example` in `.env` e scrivi l'ID del progetto in `GEE_PROJECT`. Al primo avvio si apre il browser per il login.
3. **Perimetro EMS**: scarica lo zip dei prodotti di EMSR686 e mettilo in `data/raw/` (istruzioni in [`data/raw/README.md`](data/raw/README.md)).
4. In **VS Code**: apri la cartella, installa le estensioni *Python* e *Jupyter* e seleziona come kernel l'ambiente `wildfire`.

### Note per Windows (Anaconda)

Se VS Code avvia il Python dell'ambiente senza `conda activate`, il kernel può andare in crash (MKL, errore `0xc06d007f`) e GDAL avvisa che mancano i suoi dati. La soluzione è registrare un kernel Jupyter dedicato (`python -m ipykernel install --user --name wildfire`) e scrivere nel suo `kernel.json` le variabili che imposterebbe `conda activate`: `PATH` con le cartelle dell'ambiente, `CONDA_PREFIX`, `GDAL_DATA`, `GDAL_DRIVER_PATH`, `PROJ_DATA`, `SSL_CERT_FILE`. Poi in VS Code si sceglie il kernel *Python (wildfire)*. I dettagli sono in [`docs/registro_modifiche.md`](docs/registro_modifiche.md).

Se il disco principale è piccolo, `data/` può essere un collegamento a un altro disco (`mklink /J data D:\percorso\dati`). Il codice non cambia.

## Esecuzione

```bash
python scripts/01_download_data.py --only aoi    # controlla solo perimetro e griglia (veloce, senza GEE)
python scripts/01_download_data.py               # scarica tutto (lungo; si può interrompere e rilanciare)
python scripts/01_download_data.py --only ancillary soil   # solo i dati aggiunti per il notebook 03
```
oppure, passo per passo, `notebooks/01_data_download.ipynb`.

Spazio su disco: circa 3–4 GB per la serie mensile 2019–2026 (griglia di circa 3100 × 2500 pixel). I dati non vanno su GitHub: si rigenerano con gli script.

## Dati e licenze

- Sentinel-2 L2A: Copernicus, contiene dati Sentinel modificati (ESA). Accesso tramite Google Earth Engine.
- Cloud Score+: Google (Pasquarella et al., 2023).
- Copernicus EMS Rapid Mapping, attivazione EMSR686.
- CORINE Land Cover 2018 e Copernicus DEM GLO-30: Copernicus Land Monitoring Service / ESA.
- ERA5-Land: Muñoz-Sabater et al. (2021), Copernicus Climate Change Service.
