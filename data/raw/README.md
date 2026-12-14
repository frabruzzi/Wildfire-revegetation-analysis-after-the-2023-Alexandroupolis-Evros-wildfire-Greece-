# Dati da scaricare a mano

Metti qui lo zip dei prodotti Copernicus EMS dell'attivazione **EMSR686**:

- pagina: https://rapidmapping.emergency.copernicus.eu/EMSR686/
- file atteso: `EMSR686_products.zip` (contiene gli zip dei singoli prodotti, tra cui
  `EMSR686_AOI01_DEL_MONIT09_v1.zip`, il perimetro finale)

Tutti gli altri dati (Sentinel-2, CORINE, DEM, ERA5-Land) vengono scaricati da Google Earth Engine
con `python scripts/01_download_data.py` e finiscono in `data/processed/`.
