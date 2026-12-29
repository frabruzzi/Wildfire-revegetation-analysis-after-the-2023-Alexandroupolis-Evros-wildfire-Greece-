# Passo 3 – Esplorazione delle immagini e severità dell'incendio

*Domanda D1: quanto è stato grave l'incendio, e dove? Codice: `src/wildfire/io.py`, `src/wildfire/severity.py`, `notebooks/02_burn_severity.ipynb`.*

## 3.0 Controllo della qualità dei dati scaricati (notebook 01)

- **Scene per mese:** da 5 a 28.
  - Sono di più nell'estate e nell'autunno, che sono meno nuvolosi.
  - Sono di più anche dal 2025, quando ai Sentinel-2A e 2B si è aggiunto il **Sentinel-2C**.
  - Più scene significano una mediana mensile meno rumorosa, non valori diversi: di questo si terrà conto nel confronto tra gli anni.
- **Copertura valida dell'area bruciata:**
  - quasi sempre sopra il 90%;
  - unico mese sotto l'80%: **gennaio 2023** (circa 67%);
  - vicini all'80%: marzo e aprile 2023 (circa 82–84%);
  - **agosto–settembre, cioè la finestra usata per la severità, è sempre al 100%**.
- **Conseguenza:** i mesi con copertura sotto l'80% andranno trattati come dati mancanti, o interpolati, nella serie temporale (passo 6).
- **Limite del controllo:** "valido" qui significa almeno un'osservazione. Il numero di osservazioni per pixel (`nobs`) verrà usato come peso o filtro.

## 3.1 Immagini di partenza

| Composito | Periodo | Perché |
|---|---|---|
| Pre-incendio | mediana 15/8–30/9 di 2019–2022 | Quattro anni rendono il riferimento indipendente da un singolo anno secco o umido (nella bozza il 2022 era anomalo). Stessa stagione del post-incendio, quindi le differenze non dipendono dalla fenologia. |
| Post-incendio | mediana 5/9–30/9/2023 | Valutazione "iniziale" (*initial assessment*), dopo lo spegnimento (ultima osservazione EMS 3/9/2023) e prima delle piogge autunnali e della ricrescita. Negli ambienti mediterranei è la scelta più comune. |

NBR e NDVI dei compositi sono calcolati con **B8A** (NIR stretto, 20 m), l'unico NIR presente nei compositi di riflettanza.

## 3.2 Esplorazione visiva (lezioni I05, I07)

- **Colori reali (B4-B3-B2)** e **falsi colori SWIR (B12-B8A-B4)**. Nella composizione SWIR la vegetazione è verde e il bruciato rosso-marrone, perché usa le stesse bande dell'NBR. È il primo controllo che la cicatrice coincida con il perimetro EMS.
- **Stretch lineare 2–98%** con **limiti calcolati sul pre-incendio e applicati a entrambe le date**. Con stretch separati i colori delle due immagini non sarebbero confrontabili.

## 3.3 Statistiche dell'immagine (lezione I06)

- **Istogrammi dell'NBR** pre/post, dentro il perimetro e nel controllo. Dentro il perimetro la distribuzione si sposta verso valori bassi e si allarga (severità eterogenea); nel controllo deve restare quasi sovrapposta.
- **Scatter plot NBR pre vs post** su un campione di pixel. Il controllo sta sulla retta 1:1, il bruciato sotto. La distanza dalla retta è proprio il dNBR.

## 3.4 Area di controllo

L'anello va da 500 m a 2 km fuori dal perimetro, escluso l'incendio precedente, e contiene **solo vegetazione naturale secondo CORINE** (boschi, arbusteti, pascoli) con NDVI pre-incendio > 0.3.

*Perché:*
- i 500 m evitano i pixel misti e gli errori di bordo del perimetro;
- l'esclusione dei campi coltivati risolve il problema 3 della bozza, perché la loro fenologia (aratura, raccolto) non dice nulla sul bosco;
- il notebook mostra anche l'offset per gruppo di vegetazione: 0.056 latifoglie, 0.033 conifere, 0.039 bosco misto, 0.042 arbusteti, 0.001 praterie. Con l'offset unico (+0.047) il dNBR corretto delle **praterie è sottostimato** di circa 0.05 (parte di esse finisce in una classe più bassa), quello delle latifoglie è appena sovrastimato. Si tiene l'offset unico perché le praterie sono solo il 4% dell'area bruciata e il recupero non ne risente: il deficit usa il controllo dello stesso tipo di vegetazione. Resta un limite delle classi di severità delle praterie.

## 3.5 Indici di severità

| Indice | Formula | Perché |
|---|---|---|
| dNBR corretto | NBR_pre − NBR_post − mediana(dNBR nel controllo) | L'offset del controllo elimina la differenza tra le due date non dovuta all'incendio (Parks et al. 2014). |
| RdNBR | dNBR / √\|NBR_pre\| | Rapporta il cambiamento alla vegetazione iniziale: la stessa perdita assoluta pesa di più in un arbusteto rado (Miller & Thode 2007). |
| RBR | dNBR / (NBR_pre + 1.001) | Stesso scopo del RdNBR, ma numericamente stabile quando NBR_pre è vicino a 0 (Parks et al. 2014). |
| Classi USGS | soglie 0.10 / 0.27 / 0.44 / 0.66 sul dNBR corretto | Standard di letteratura (Key & Benson 2006). **Limite:** sono state tarate su foreste nordamericane e mancano dati di campo (CBI) per verificarle qui. |

Le classi sono **fisse**: si definiscono una volta sola su settembre 2023 e si usano per tutta la serie del recupero.

## 3.6 Verifiche

- **Confronto con il perimetro EMS:** quota di pixel con dNBR > 0.1 dentro il perimetro (attesa > 90%) e nel controllo (attesa bassa). I pixel non bruciati dentro il perimetro sono le isole risparmiate dal fuoco, oppure aree bruciate solo nel sottobosco.
- **Severità per tipo di vegetazione:** tabella in ettari e barre in percentuale per conifere, latifoglie, bosco misto, arbusteti e pascoli, più boxplot del dNBR corretto. Serve per il passo 5 (stratificazione del recupero).

## 3.7 Prodotti

- `data/processed/severity.tif`: dnbr_c, rdnbr, rbr, severity, burn, control, nbr_pre, ndvi_pre.
- `data/processed/severity_area_table.csv` e `severity_by_vegetation.csv`.
- Figure in `figures/02_*.png`.
