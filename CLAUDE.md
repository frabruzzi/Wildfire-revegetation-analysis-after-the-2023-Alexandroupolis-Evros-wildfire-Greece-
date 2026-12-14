# Contesto per Claude Code

Progetto d'esame di telerilevamento (Remote Sensing, UniMiB): severità e rivegetazione dopo l'incendio Copernicus EMS EMSR686 (Evros, Grecia, agosto 2023) con Sentinel-2 via Google Earth Engine. Lingua: codice, commenti, notebook e testi dei grafici in inglese; documenti in `docs/` in italiano. Il report è in `report/` (LaTeX, inglese).

- Parametri solo in `config.yaml`, codice riutilizzabile in `src/wildfire/`, notebook numerati in `notebooks/` che chiamano il pacchetto.
- Tutti i raster stanno sulla griglia comune in `data/processed/grid.json` (UTM 35N, 20 m). Non ricampionare su altre griglie.
- Indici salvati come int16 = indice × 10000, nodata = -32768; la banda `nobs` è il numero di osservazioni valide.
- Le scelte metodologiche e il loro motivo sono documentati in `docs/`: aggiornali quando cambi un metodo.
- I dati in `data/` non vanno su git.
- Metodi di riferimento del corso: indici spettrali (NDVI, NBR), statistiche dell'immagine (istogrammi, scatter plot), composizioni RGB in falsi colori, serie temporali mensili con interpolazione dei soli buchi interni e trend lineare (lab Sentinel-2 sulla neve).
