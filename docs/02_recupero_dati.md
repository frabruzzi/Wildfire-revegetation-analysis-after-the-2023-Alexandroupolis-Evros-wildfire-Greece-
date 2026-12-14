# Passo 2 – Recupero dei dati

*Cosa si scarica, come e perché. Il codice è in `src/wildfire/`, i parametri in `config.yaml`, l'esecuzione commentata in `notebooks/01_data_download.ipynb`.*

## 2.1 Strumento: Google Earth Engine dal computer locale

**Scelta:** si usa **Google Earth Engine** dal proprio computer (VS Code + Python), con l'API Python `earthengine-api`. Earth Engine fa i calcoli pesanti (maschere, indici, mediane) sui suoi server; sul PC si scaricano solo i risultati, già sulla griglia del progetto.

**Perché:**
- GEE è uno degli strumenti del corso (notebook `GOOGLE_EARTH_ENGINE_test_installation`);
- ha in un unico catalogo tutti i dati che servono (Sentinel-2, Cloud Score+, CORINE, Copernicus DEM, ERA5-Land);
- per uso accademico non ha il limite di crediti di openEO/CDSE, che per 95 mesi su circa 130.000 ha si farebbe sentire;
- lavorare in locale con un pacchetto Python versionato su GitHub rende il progetto riproducibile: chiunque, con il proprio account GEE, rigenera gli stessi dati.

**Come:** si usa `ee.data.computePixels`, che restituisce i pixel come array numpy su una griglia scelta da noi. L'area viene divisa in blocchi da **512 × 512 pixel**, scaricati in parallelo (6 richieste alla volta) e scritti in GeoTIFF compressi. Con blocchi da 1024 px il composito pre-incendio (mediana di quattro estati, centinaia di scene) superava la memoria che GEE concede a una richiesta (*User memory limit exceeded*). Per sicurezza, se un blocco fallisce per memoria viene diviso automaticamente in 4 sotto-blocchi, fino a 128 px. La dimensione dei blocchi cambia solo il modo in cui si fanno le richieste, non i valori dei pixel. Ogni file viene scritto prima come temporaneo e rinominato solo a fine download: se lo script si interrompe, rilanciandolo riparte dal primo file mancante.

> Nota sulla GPU: in questa fase non serve. Il calcolo avviene sui server di GEE e il collo di bottiglia è la rete. Per le analisi successive (statistiche, serie temporali) basta la CPU. La GPU potrà servire solo per un'eventuale estensione con modelli di machine learning.

## 2.2 Griglia comune

| Parametro | Valore | Perché |
|---|---|---|
| CRS | UTM 35N (EPSG:32635) | È il CRS nativo delle tile Sentinel-2 dell'area (35TLF, 35TMF): niente riproiezioni di Sentinel-2. |
| Risoluzione | 20 m | È la risoluzione nativa di B8A, B11, B12 e SCL, le bande dell'NBR e della maschera. |
| Estensione | perimetro EMS + 2 km | Il buffer contiene l'area di controllo non bruciata. |
| Allineamento | multipli di 20 m | Coincide con la griglia nativa di Sentinel-2: i pixel non vengono spostati. |

Tutti i dataset (anche CORINE, DEM) vengono scaricati direttamente su questa griglia, quindi ogni pixel coincide in tutti i file.

## 2.3 Sentinel-2: preparazione delle immagini

| Passo | Scelta | Perché |
|---|---|---|
| Collezione | `COPERNICUS/S2_SR_HARMONIZED` (L2A, riflettanza al suolo) | L2A è già corretto per l'atmosfera. La versione *harmonized* rimuove l'offset +1000 introdotto nel 2022 (processing baseline 04.00), che falsava gli indici nella bozza se non corretto. |
| Filtro scena | nuvolosità della scena < 80% | Filtro solo grossolano per non scaricare scene inutili: la selezione vera si fa pixel per pixel. |
| Maschera SCL | classi 2 (aree scure), 4 (vegetazione), 5 (suolo nudo) | Si scartano nuvole, ombre, cirri, acqua e neve. La classe 2 si tiene perché le aree bruciate gravemente sono molto scure e il classificatore le mette lì. |
| Cloud Score+ | `cs_cdf ≥ 0.6` | La SCL lascia passare nuvole sottili e bordi delle nuvole. Cloud Score+ è un prodotto di qualità per pixel pensato proprio per questo. La soglia 0.6 è quella consigliata da Google. |
| 10 → 20 m | media 2 × 2 (B2, B3, B4, B8) | Aggregare con la media equivale a simulare un sensore a 20 m. Il *nearest neighbour* prenderebbe invece un solo sotto-pixel su quattro. |

## 2.4 Prodotti scaricati

| File | Contenuto | Perché |
|---|---|---|
| `s2_monthly/s2_indices_AAAA-MM.tif` | NBR, NDVI, NDMI (mediana del mese) + `nobs` | **Serie temporale densa 2019–2026**: permette un riferimento pre-incendio su più anni e descrive la dinamica del recupero, stagionalità compresa (problemi 1 e 2 della bozza). La mediana è robusta alle nuvole sfuggite alla maschera. `nobs` dice quante osservazioni ci sono dietro ogni valore. |
| `s2_reflectance_pre.tif` | riflettanza mediana 15/8–30/9 di 2019–2022 | Riferimento pre-incendio stabile per severità e RGB, che non dipende da un singolo anno (il 2022 era anomalo). Stessa stagione del post-incendio, per non confondere fenologia e danno. |
| `s2_reflectance_post.tif` | riflettanza mediana 5–30/9/2023 | Valutazione "iniziale" della severità, subito dopo lo spegnimento (dopo l'ultima osservazione EMS del 3/9). |
| `corine_2018.tif` | classi CORINE Land Cover 2018 | Tipo di vegetazione prima dell'incendio, per stratificare severità e recupero e scegliere un controllo omogeneo (problema 3). |
| `dem_copernicus30.tif` | quota, pendenza, esposizione | Variabili topografiche che influenzano umidità e recupero (opzionali nell'analisi). |
| `era5land_monthly.csv` | precipitazione e temperatura mensili, media sull'area bruciata, dal 1990 | Contesto climatico (D3): anomalie degli anni idrologici rispetto al 1991–2020. ERA5-Land (circa 9 km) è più fine di ERA5 (circa 25 km) usato nella bozza. |
| `inventory.csv`, `quality_check.csv` | scene per mese e copertura valida | Documentano quanti dati validi ci sono davvero dietro ogni mese. |

**Formato:** gli indici sono salvati in int16 (indice × 10000, nodata −32768). È la stessa convenzione dei DN di Sentinel-2 e occupa metà spazio rispetto ai float32, senza perdita di precisione utile (1e−4).

## 2.5 Cosa resta fuori, e perché

- **Planetary Computer**: sostituito da GEE per restare sugli strumenti del corso.
- **Dataset storici 1901–2020 (Zenodo, 0.5°) e `data_loader.py`**: non contengono l'evento del 2023.
- **SoilGrids**: non entra nel download principale. Viene scaricato per la verifica del notebook 03 (sezione 9.1), che decide se includerlo.
- **Dati di campo (CBI)**: non disponibili. La severità si potrà verificare solo con il perimetro EMS e con controlli visivi sulle composizioni RGB.
