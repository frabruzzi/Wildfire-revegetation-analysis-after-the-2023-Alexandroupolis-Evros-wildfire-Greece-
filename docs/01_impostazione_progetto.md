# Rivegetazione dopo l'incendio di Alexandroupolis–Evros (2023): impostazione del progetto

*Documento di lavoro: registra le scelte fatte e il motivo di ciascuna. Verrà aggiornato a ogni passo.*

---

## 0. Punto di partenza: revisione della bozza

La bozza `Wildfire_revegetation_analysis.ipynb` è ben strutturata (perimetro EMS, dNBR corretto con area di controllo, classi USGS, recovery ratio, Parte 2 con clima e suolo), ma la revisione ha messo in luce sei problemi di metodo:

| # | Problema | Perché conta |
|---|---|---|
| 1 | **Riferimento pre-incendio di un solo anno** (settembre 2022) | Il 2022 è stato un anno umido (+10% di pioggia): l'area di controllo ha un NDVI di 0.72 contro circa 0.60 negli anni successivi. Tutto il recovery ratio dipende da quel singolo valore. |
| 2 | **Una sola immagine all'anno** | Cinque punti non bastano a descrivere una *dinamica*, e una scena rumorosa sposta tutto il risultato (es. il calo dell'NDVI della classe "bassa" nel 2026). |
| 3 | **Manca il tipo di vegetazione** | La classe di severità "alta" ha l'NDVI pre-incendio più alto (0.78), quindi è probabilmente concentrata nelle pinete. Conifere e latifoglie hanno strategie di recupero molto diverse. Inoltre l'area di controllo mescola bosco e campi coltivati. |
| 4 | **Recovery ratio in parte circolare** | NBR pre e post compaiono sia nella severità sia nel denominatore del RR. Il coefficiente positivo "più severità, più recupero" è in buona parte un artefatto. |
| 5 | **Parte 2 debole** | Sull'area l'acqua disponibile da SoilGrids varia di ±0.8 mm. La pioggia viene da 15 punti ERA5 per 94.000 ha. Gli intervalli di confidenza sui pixel sono troppo stretti per via dell'autocorrelazione spaziale. |
| 6 | **Poco legame con il corso** | Mancano composizioni RGB e statistiche dell'immagine. I dati vengono da Planetary Computer, non da GEE o openEO. Il notebook importa un modulo `data_loader` che non è nel progetto. |

Decisione: **si ricostruisce il progetto** mantenendo l'idea di fondo e le parti corrette della bozza (perimetro EMS, dNBR con offset di controllo, classi USGS), ma cambiando dati e metodi dove serve.

---

## 1. Il problema

**Obiettivo generale:** usare dati satellitari ottici per descrivere la dinamica della rivegetazione nei tre anni successivi all'incendio EMSR686 (Evros, Grecia; avvio 19/08/2023, circa 94.000 ha, in parte dentro il Parco Nazionale di Dadia–Lefkimi–Soufli).

**Domande di ricerca**

- **D1 – Severità.** Quanto è stato grave l'incendio, e dove?
  *Perché:* la severità è il punto di partenza del recupero. Senza sapere quanto è stata danneggiata la vegetazione non si può dire se il recupero sia rapido o lento.
- **D2 – Recupero (domanda centrale).** Con che velocità si sta rivegetando l'area tra il 2023 e il 2026, e come cambia il recupero con la severità e con il tipo di vegetazione (conifere, latifoglie, arbusteti)?
  *Perché:* è il cuore del progetto. Il tipo di vegetazione è il fattore ecologico più importante: le latifoglie (querce) ricacciano dalla ceppaia, mentre i pini devono ripartire dal seme.
- **D3 – Clima (secondaria).** Le differenze tra un anno e l'altro dipendono dalla pioggia?
  *Perché:* il 2023 e il 2025 sono stati anni secchi, il 2026 molto piovoso. Bisogna distinguere il recupero vero dalla risposta di tutta la vegetazione alla pioggia dell'anno.

---

## 2. Dati

| Dato | Uso | Perché questo dato |
|---|---|---|
| **Sentinel-2 L2A**, gennaio 2019 – novembre 2026, **tutte le scene** utilizzabili | Indici spettrali, severità, serie temporale | Risoluzione 10–20 m, rivisitazione di circa 5 giorni, bande SWIR necessarie per l'NBR. Più anni prima dell'incendio danno un riferimento stabile (problema 1). Tutte le scene permettono una serie temporale vera (problema 2). |
| Bande B04, B08, B8A, B11, B12, SCL (+ B02, B03 per RGB) | | B8A (NIR stretto, 20 m) e B12 per l'NBR. B11 per l'NDMI. SCL per la maschera nuvole/ombre. |
| **Perimetro Copernicus EMS EMSR686** (delineazione, ultimo monitoraggio) | Area bruciata, area di controllo | È il riferimento ufficiale, fotointerpretato da immagini ad alta risoluzione. Si usa anche per verificare la mappa di severità. |
| **CORINE Land Cover 2018** | Tipo di vegetazione (conifere 312, latifoglie 311, misto 313, arbusteti/macchia 32x) | Risolve il problema 3: permette di stratificare il recupero e di scegliere un'area di controllo con la stessa vegetazione. È precedente all'incendio, quindi descrive la vegetazione che è bruciata. |
| **ERA5 / ERA5-Land**, precipitazione mensile | Contesto climatico (D3) | Serve solo nel tempo (anni secchi o piovosi), non nello spazio: la sua risoluzione (circa 10–25 km) non distingue differenze dentro l'area bruciata. |
| *(opzionale)* **Copernicus DEM 30 m** | Pendenza ed esposizione | I versanti esposti a sud sono più aridi e recuperano più lentamente. Si aggiunge solo se c'è tempo. |

**Dati della bozza che si tolgono:**
- *SoilGrids*: nella bozza sembrava quasi uniforme sull'area. La decisione finale è rimandata alla verifica con i dati del notebook 03 (sezione 9.1), perché il dato riscaricato da GEE varia più del previsto (argilla 11.7–47.6%).
- *Dataset globali di area bruciata 1901–2020 a 0.5°*: non contengono l'evento del 2023 e non rispondono a nessuna delle domande.

---

## 3. Indici spettrali

| Indice | Formula (Sentinel-2) | Ruolo |
|---|---|---|
| **NBR** | (B8A − B12) / (B8A + B12) | Indice principale per severità e recupero. La vegetazione sana ha NIR alto e SWIR basso; dopo il fuoco il NIR crolla e lo SWIR sale (meno acqua, suolo e cenere esposti). |
| **NDVI** | (B08 − B04) / (B08 + B04) | Indice "classico" del corso (lezione I10), legato alla clorofilla. Satura nelle chiome dense e risale presto con erba e arbusti. |
| **NDMI** | (B8A − B11) / (B8A + B11) | Contenuto d'acqua della vegetazione: aiuta a distinguere la ricrescita dallo stress idrico negli anni secchi. |

Usare più indici serve a una verifica incrociata: se NDVI e NBR raccontano storie diverse, la differenza dice qualcosa sul tipo di vegetazione che sta ricrescendo (erbacea o legnosa).

---

## 4. Strumenti

- **Accesso ai dati: strumenti del corso** (Google Earth Engine oppure openEO su Copernicus Data Space Ecosystem). Si abbandona Planetary Computer.
- **Analisi:** Python in Jupyter o Colab, con `xarray`, `rioxarray`, `geopandas`, `numpy`, `pandas` e `matplotlib` (più `geemap` se si sceglie GEE).

**GEE o openEO?** Proposta: **Google Earth Engine**, per tre motivi pratici:
1. la serie 2019–2026 su circa 130.000 ha (area bruciata più buffer) è un calcolo pesante. GEE è gratuito per uso accademico e non ha il limite di crediti di CDSE;
2. ha già in catalogo tutti i dati che servono: Sentinel-2 SR *harmonized* (con l'offset +1000 già corretto), CORINE 2018, ERA5-Land e Copernicus DEM;
3. le statistiche per zona (severità × vegetazione) si calcolano sul server, e in locale si scaricano solo tabelle e mappe di sintesi.

*Scelta adottata: GEE* (vedi `02_recupero_dati.md`).

---

## 5. Passi dell'analisi

| Passo | Cosa si fa | Perché |
|---|---|---|
| **1. Area di studio** | Si importa il perimetro EMS e si costruiscono un buffer di 2 km e una griglia UTM 35N a 20 m. | Tutte le date devono avere gli stessi pixel per poterle confrontare. |
| **2. Preparazione delle immagini** | Maschera nuvole, ombre e acqua con la SCL; compositi **mensili mediani**; interpolazione dei soli buchi interni (come nel lab sulla neve). | La mediana riduce il rumore residuo delle nuvole. Il passo mensile dà una serie regolare. |
| **3. Esplorazione visiva e statistica** | RGB a colori reali e in falsi colori (B12-B8A-B4) prima e dopo l'incendio; istogrammi e statistiche di NBR e dNBR. | È il primo controllo di qualità (lezioni I05, I06, I07): la cicatrice dell'incendio deve essere evidente e coerente con il perimetro EMS. |
| **4. Severità (D1)** | NBR pre-incendio = **mediana di agosto–settembre 2019–2022**; NBR post = settembre 2023. dNBR corretto con l'offset dell'area di controllo; classi USGS; confronto con il perimetro EMS. | Un riferimento su più anni elimina l'effetto di un singolo anno anomalo (problema 1). |
| **5. Stratificazione** | Incrocio delle classi di severità con CORINE; area di controllo = pixel non bruciati della **stessa classe di vegetazione** nel buffer. | Il controllo deve rappresentare come si sarebbe comportata la stessa vegetazione senza incendio (problema 3). |
| **6. Recupero (D2)** | Curve mensili di NBR, NDVI e NDMI 2019–2026 per ogni combinazione severità × vegetazione, con il controllo. Metriche: **dNBR residuo** (NBR pre − NBR al tempo *t*, corretto con il controllo), **% del valore pre-incendio**, trend lineare dopo l'incendio e tempo stimato per raggiungere l'80%. | Il dNBR residuo è in unità fisiche dell'indice e non ha il problema del denominatore del RR (problema 4). Il trend riprende il metodo del lab sulla neve. |
| **7. Clima (D3)** | Anomalia di precipitazione per anno idrologico (ottobre–settembre) rispetto al 1991–2020; confronto con le oscillazioni dell'area di controllo. | Se il controllo cala negli anni secchi, quella parte della variazione non è un effetto dell'incendio. |
| **8. Conclusioni e limiti** | Risposte a D1–D3. Limiti: gli indici non misurano la struttura del bosco; CORINE ha risoluzione di 100 m; non ci sono dati di campo per validare la severità. | |

---

## 6. Decisioni prese finora

| Data | Decisione | Motivazione |
|---|---|---|
| 13/12/2026 | Ricostruire il progetto partendo dalla bozza, mantenendo perimetro EMS, dNBR con offset e classi USGS | Sono metodi standard e corretti. |
| 13/12/2026 | Domanda centrale: recupero per severità **e tipo di vegetazione** | È il fattore ecologico più importante e mancava nella bozza. |
| 13/12/2026 | Serie temporale densa 2019–2026 al posto di una scena all'anno | Riferimento stabile e dinamica descritta davvero. |
| 13/12/2026 | Si tolgono i dataset storici a 0.5°; il clima resta solo come contesto temporale | Non aggiungono informazione alla scala dello studio. |
| 14/12/2026 | SoilGrids escluso come fattore di stratificazione, dopo la verifica (terzili e ΔR²cv, `04_recupero.md` §4.8). Pioggia usata solo nel tempo. Agricolo escluso, con verifica confermata | Le curve per terzili di suolo sono quasi identiche; la pioggia non aggiunge informazione spaziale. |
| 14/12/2026 | SoilGrids: inclusione o esclusione decisa dalla verifica della sezione 9.1 del notebook 03 | Con il dato corretto il suolo varia nell'area (argilla 11.7–47.6%): l'ipotesi "quasi uniforme" della bozza non regge. |
| 13/12/2026 | Dati da **Google Earth Engine**, eseguito in locale (VS Code), progetto versionato su GitHub | Strumento del corso, catalogo completo, nessun limite di crediti, riproducibilità. Dettagli in `02_recupero_dati.md`. |
