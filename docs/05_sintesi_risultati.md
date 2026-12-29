# Rivegetazione dopo l'incendio di Alexandroupolis–Evros (2023): sintesi dei risultati

*Documento di sintesi per la relazione d'esame. Dettagli di metodo in `docs/01`–`04`, codice e figure nei notebook 01–03. Valori dell'esecuzione del 28/12/2026.*

---

## 1. Obiettivo e area di studio

- **Evento:** incendio Copernicus EMS **EMSR686**, Macedonia Orientale e Tracia, Grecia. Avvio il 19/08/2023, **93.880 ha** dentro il perimetro finale (MONIT09), in parte nel Parco Nazionale di Dadia–Lefkimi–Soufli.
- **Domande di ricerca:**
  - **D1:** quanto è stato grave l'incendio, e dove?
  - **D2:** con che velocità si rivegeta l'area, e come cambia il recupero con la severità e con il tipo di vegetazione?
  - **D3:** quanto pesa il clima?

## 2. Dati e strumenti

| Dato | Uso |
|---|---|
| Sentinel-2 L2A *harmonized* (Google Earth Engine), 2019–2026 | Compositi mensili di NBR, NDVI, NDMI, BSI e classi SCL, a 20 m in UTM 35N. Maschera nuvole con SCL e Cloud Score+. |
| Copernicus EMS EMSR686 | Perimetro dell'area bruciata |
| CORINE Land Cover 2018 | Tipo di vegetazione |
| Copernicus DEM 30 m | Pendenza ed esposizione |
| ERA5-Land | Precipitazione mensile e per anno idrologico |
| SoilGrids 2.0 | Proprietà del suolo (solo per la verifica) |

**Strumenti:** Python in locale (VS Code) con l'API di Earth Engine, xarray, rasterio, geopandas e matplotlib. Il progetto è versionato su GitHub.

## 3. Metodo in breve

1. **Severità:** dNBR tra un riferimento pre-incendio **su più anni** (mediana di agosto–settembre 2019–2022) e settembre 2023. Il dNBR è corretto con l'offset di un'area di controllo di vegetazione naturale non bruciata (anello da 500 m a 2 km). Classi USGS, più RdNBR e RBR.
2. **Strati:** severità × tipo di vegetazione. Terreni agricoli e classi non naturali esclusi.
3. **Recupero:** per ogni strato e mese, il **dNBR residuo** R(t):
   - si toglie la stagionalità pre-incendio;
   - si toglie l'anomalia del controllo dello stesso tipo di vegetazione.
4. **Dinamica:** modello con asintoto e ciclo annuale, R(t) = R∞ + (R₀ − R∞)·e^(−t/τ) + a·cos(2πt) + b·sin(2πt). Si riportano la % recuperata **osservata** negli ultimi 12 mesi e quella **proiettata** al plateau, più un confronto tra primavera e fine estate.
5. **Copertura del suolo:** eccesso di suolo nudo (SCL 5), di aree scure (SCL 2) e di BSI rispetto al controllo.
6. **Verifiche** dei fattori esclusi: validazione incrociata a blocchi spaziali di 5 km e curve per terzili.

## 4. Risultati

### D1 – Severità

- **Correzione:** l'offset del dNBR nel controllo è +0.047.
- **Distribuzione:** il **38.8%** dell'area è a severità alta e il 18.7% moderata-alta. Il dNBR ha un secondo picco intorno a 0.9–1.0, cioè chioma completamente consumata.
- **Accordo con EMS:** il 95.3% dei pixel interni al perimetro ha dNBR > 0.1, contro il 5.7% nel controllo.
- **Per vegetazione:** le conifere sono le più colpite (65% in classe alta), seguite da arbusti e macchia (49%).

### D2 – Recupero

| Severità alta | Deficit osservato, ultimi 12 mesi | % recuperata osservata | Plateau R∞ (proiezione) | % al plateau (proiezione) | τ (anni) |
|---|---|---|---|---|---|
| Prati e pascoli | 0.15 | 82% | 0.11 | 86% | 0.91 |
| Arbusteti e macchia | 0.16 | 81% | 0.09 | 89% | 1.09 |
| Latifoglie | 0.19 | 80% | 0.05 | 95% | 1.40 |
| Bosco misto | 0.27 | 72% | 0.12 | 88% | 1.50 |
| Conifere | 0.37 | 61% | 0.30 | 69% | 1.19 |
| **Tutta la vegetazione naturale** | **0.20** | **79%** | **0.09** | **91%** | **1.28** |

- **Fase rapida, poi rallentamento.** Dopo tre anni la classe alta ha recuperato il **79%** del deficit iniziale (0.93 → 0.20). Il deficit sta ancora calando: il modello proietta un plateau del 91% con τ ≈ 1.3 anni, ma è un'estrapolazione. Il deficit residuo corrisponde soprattutto alla **chioma arborea mancante**.
- **Per classe di severità** (osservato, ultimi 12 mesi): 79% alta, 74% moderata-alta, 56% moderata-bassa, 53% bassa. Nelle classi moderate di latifoglie e bosco misto la discesa è ancora quasi lineare e il plateau non è stimabile.
- **Tipo di vegetazione.** È il fattore decisivo dopo la severità: le querce ricacciano, i pini devono ripartire dal seme. Le conifere sono le uniche con un deficit di plateau alto (0.30), e il loro deficit estivo quasi non scende tra 2025 e 2026 (0.43 → 0.41).
- **Stagionalità.**
  - In **primavera 2026** il deficit della classe alta è solo 0.11, perché erbe e arbusti hanno riportato il verde.
  - A **fine estate** è 0.27, perché lo strato erbaceo secca e la copertura sempreverde manca.
  - P_last12 per NBR / NDVI / NDMI (stesso denominatore R₀ del modello): alta 79 / 76 / 78%, moderata-alta 74 / 69 / 73%, moderata-bassa 56 / 63 / 55%, bassa 53 / 67 / 50%. L'NDVI è avanti all'NBR nelle classi bassa (+14 punti) e moderata-bassa (+7), segno di uno strato erbaceo; non nella moderata-alta (−6). Nella classe alta i tre indici concordano (76–79%).
- **Severità bassa nei boschi:** deficit quasi fermo (0.15 → 0.13). Probabile mortalità ritardata.
- **Mappa per pixel, settembre 2026:** mediana del 67% recuperato. 18.200 ha su 73.600 sono sopra l'80%.
- **Suolo scoperto:** a fine estate 2026 resta un eccesso di suolo nudo rispetto al controllo di 10, 27, 48 e 31 punti percentuali dalla classe bassa all'alta: non è monotono con la severità. Il BSI invece cresce con la severità (da +0.08 a +0.21).

### D3 – Clima

| Anno idrologico | Pioggia rispetto al 1991–2020 | Riduzione del deficit (severità alta) |
|---|---|---|
| 2024 | −5% | 0.42 |
| 2025 | −27% | 0.17 |
| 2026 | +31% | 0.05 |

Il ritmo del recupero dipende soprattutto dal tempo trascorso dall'incendio. Con tre anni l'effetto della pioggia non si separa: la siccità del 2025 non ha fermato il recupero, e il 2026 piovoso non lo ha accelerato.

### Fattori verificati ed esclusi

| Fattore | Evidenza | Decisione |
|---|---|---|
| Esposizione | Deficit osservato 0.17 (sud) – 0.23 (nord), 74–79% recuperato; opposto all'atteso | Effetto piccolo, non usato |
| Suolo (SoilGrids) | Terzili quasi sovrapposti; ΔR²cv 0.01–0.06 (2 tipi di vegetazione su 4 sopra 0.02). Il terzile basso di carbonio organico ha un deficit minore, ma solo perché partiva da un danno minore (in % recuperata ≤ 3 punti) | Escluso dalla stratificazione |
| Pioggia nello spazio | ΔR²cv ≤ 0 in 3 tipi di vegetazione su 4; +0.05 nelle latifoglie, probabilmente un gradiente spaziale (circa 20 celle ERA5) | Usata solo nel tempo |
| Agricolo | Calo estivo da mietitura (0.23–0.25 contro 0.00–0.02). Dal 2025 resta un deficit di NDVI di −0.08 rispetto ai campi non bruciati (−0.16 nella vegetazione naturale): convergenza solo parziale, per i mosaici CORINE | Escluso (serie dominata dal calendario agricolo) |
| Severità | ΔR²cv 0.13–0.18 (tranne arbusteti), in parte meccanico: la % recuperata è divisa per il deficit iniziale | Fattore principale |

## 5. Limiti

- **CORINE** ha 100 m di risoluzione e un'unità minima di 25 ha: le conifere sono probabilmente sottostimate.
- Ci sono **solo tre anni** dopo l'incendio: i plateau sono proiezioni, e in alcuni strati non sono stimabili.
- Non ci sono **dati di campo** (CBI, rinnovazione), e gli interventi dopo l'incendio non sono noti.
- Gli **indici spettrali** misurano copertura e verde, non la struttura del bosco.
- La **SCL** è una classificazione automatica, con artefatti stagionali.
- **Regressione verso la media**: gli strati sono definiti sullo stesso dNBR di settembre 2023 che fissa R₀; i pixel finiti in una classe in parte per rumore tornano verso il loro valore vero, e il recupero apparente risulta un po' gonfiato, soprattutto nella classe bassa vicino alla soglia 0.10.
- **Offset unico del dNBR**: sottostima di circa 0.05 la severità delle praterie (offset proprio 0.001 contro 0.047).

## 6. Bibliografia essenziale

- Key, C.H. & Benson, N.C. (2006). *Landscape Assessment*. USDA Forest Service RMRS-GTR-164-CD.
- Miller, J.D. & Thode, A.E. (2007). *Remote Sensing of Environment*, 109, 66–80.
- Parks, S.A., Dillon, G.K. & Miller, C. (2014). *Remote Sensing*, 6, 1827–1844.
- Rikimaru, A., Roy, P.S. & Miyatake, S. (2002). Tropical forest cover density mapping. *Tropical Ecology*, 43, 39–47.
- Pasquarella, V.J. et al. (2023). Cloud Score+. *CVPR Workshops*.
- Poggio, L. et al. (2021). SoilGrids 2.0. *SOIL*, 7, 217–240.
- Muñoz-Sabater, J. et al. (2021). ERA5-Land. *Earth System Science Data*, 13, 4349–4383.
- Copernicus EMS Rapid Mapping, attivazione EMSR686 (2023).
