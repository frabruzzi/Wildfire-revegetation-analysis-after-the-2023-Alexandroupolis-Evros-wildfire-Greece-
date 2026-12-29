# Passo 4 – Dinamica della rivegetazione

*Domande D2 e D3. Codice: `src/wildfire/recovery.py`, `notebooks/03_recovery.ipynb`. Dati aggiuntivi da scaricare: `python scripts/01_download_data.py --only ancillary soil`.*

## 4.1 Cosa si analizza (e cosa no)

**Pixel analizzati:** pixel bruciati (severità da bassa ad alta) con vegetazione naturale CORINE: latifoglie, conifere, bosco misto, arbusteti e macchia, prati e pascoli.

**Pixel esclusi** (mappa e tabella nella sezione 1 del notebook):

| Esclusione | Motivo |
|---|---|
| Agricolo nel perimetro (circa 16.000 ha) | L'NDVI segue semina e raccolto, non la rivegetazione (verifica in 9.3) |
| Altro uso del suolo | Niente vegetazione da recuperare |
| Non bruciato / ricrescita nel perimetro | Isole risparmiate dal fuoco |
| Senza dati, incendio precedente | Non valutabili, oppure storia diversa |

## 4.2 Strati e serie mensili

- **Strato** = tipo di vegetazione × classe di severità. Le classi sono fisse, quelle di settembre 2023.
- Le curve degli strati sotto 250 ha (per esempio le conifere) vengono mostrate tratteggiate, perché sono meno affidabili.
- Per ogni strato e mese si calcola la **mediana** dell'indice, che è robusta ai residui di nuvole.
- I mesi con meno dell'80% di pixel validi si scartano. I buchi interni fino a 3 mesi si interpolano linearmente, come nel lab sulla neve.

## 4.3 Il deficit residuo R(t)

R(t) = −[ (X(t) − clim(mese)) − (X_ctrl(t) − clim_ctrl(mese)) ]

| Componente | Perché |
|---|---|
| X(t) − clim(mese) | Toglie la **stagionalità**. La climatologia è la mediana dello stesso mese nel periodo pre-incendio (gennaio 2019 – luglio 2023). |
| − anomalia del controllo | Toglie l'effetto dell'**anno** (siccità, pioggia, fenologia). Il controllo è la vegetazione non bruciata **dello stesso tipo**. |
| segno meno | R > 0 significa che lo strato è ancora sotto il controllo. |

- Per l'NBR, R è il **dNBR residuo**: vale circa il dNBR iniziale a settembre 2023 e tende a 0 con il recupero.
- La **% recuperata** è P = 100 (1 − R/R₀).
- **Perché non il recovery ratio della bozza:** R è in unità dell'indice ed è calcolato per strato. Non entra in una regressione pixel per pixel, dove NBR pre e post comparirebbero sia nei predittori sia nel denominatore (problema 4).

## 4.4 Velocità del recupero: fase rapida e plateau

**Cosa mostrano i dati:** le curve scendono rapidamente nel 2023–2024 e poi rallentano. Erbe, arbusti e ricacci sono tornati, mentre la chioma degli alberi manca ancora. Il deficit oscilla con le stagioni: è basso in primavera e alto a fine estate.

**Perché cambia il modello:** un trend lineare o un'esponenziale verso zero estrapolerebbero una discesa senza fine, quindi i "tempi all'80%" della prima versione sono stati tolti. Si usa un modello con **asintoto** più un **ciclo annuale**:

R(t) = R∞ + (R₀ − R∞)·e^(−t/τ) + a·cos(2πt) + b·sin(2πt)

- **τ**: tempo caratteristico della fase rapida;
- **R∞**: deficit di plateau (media annua, senza ciclo stagionale), cioè il danno non recuperato dalla fase rapida;
- **P∞**: % recuperata al plateau, una **proiezione**;
- **R_last12, P_last12**: deficit medio **osservato** negli ultimi 12 mesi e la % recuperata corrispondente. Un ciclo annuale completo annulla l'oscillazione stagionale, quindi è il valore effettivamente raggiunto; P∞ va letto rispetto a questo. Il numeratore è osservato, il denominatore è l'R₀ **destagionalizzato del modello**, non il valore di settembre 2023, così nessuno dei due ha una fase stagionale. Con R0_obs le percentuali cambiano di al più 2 punti, tranne nella classe bassa (47% invece di 53%). Lo stesso denominatore va usato per confrontare NBR, NDVI e NDMI;
- **plateau_ok**: falso se τ cade sul bordo della griglia o R∞ esce da [0, R₀]. In quegli strati la discesa destagionalizzata è ancora quasi lineare e con 3 anni il plateau non è stimabile.

**Perché il termine stagionale (correzione del 28/12/2026):** la prima versione adattava solo l'esponenziale ai valori mensili. L'oscillazione stagionale, campionata in modo diverso ai due estremi della serie, distorceva R∞ e τ, e il plateau stimato (86% nella classe alta) sembrava già raggiunto. Con il ciclo annuale l'adattamento migliora (R² della classe alta da 0.91 a 0.95) e si vede che il deficit **sta ancora calando**: τ sale a circa 1.3 anni, il recupero osservato negli ultimi 12 mesi è il 79% e il plateau proiettato il 91%.

**Come si stima:** per τ fissato il modello è lineare, quindi si cerca il τ migliore su una griglia, senza librerie esterne. Con solo 3 anni di dati il plateau è un'estrapolazione.

**Media mobile a 12 mesi:** nei grafici si disegna solo dove la finestra centrata di 12 mesi è completa (`min_periods=12`), quindi si ferma 6 mesi prima della fine della serie. Con una finestra troncata gli ultimi punti mediavano soprattutto estate e autunno, e producevano una falsa "risalita" nel 2026.

## 4.5 Copertura del suolo da Sentinel-2

Gli indici di vegetazione misurano quanto verde c'è. Per sapere che cosa c'è dove il verde manca si usano le stesse immagini:

- **SCL 2 (aree scure)**: cenere e carbone;
- **SCL 5 (suolo nudo)**: suolo minerale scoperto;
- **BSI** = ((B11+B4) − (B8A+B2)) / ((B11+B4) + (B8A+B2)).

**Artefatti trovati nei dati (valori grezzi):** anche il controllo non bruciato ha picchi invernali.

| Classe | Picco invernale nel controllo | Causa |
|---|---|---|
| 5 (suolo nudo) | fino al 60% | Le **latifoglie decidue spoglie** vengono classificate come suolo non vegetato. |
| 2 (aree scure) | picchi stagionali | Le **ombre dei versanti con il Sole basso**: angolo zenitale solare grande, lezione S04. |

**Di conseguenza:**
- si usa l'**eccesso rispetto al controllo**, destagionalizzato come l'NBR, in punti percentuali di superficie;
- la mappa delle aree ancora scoperte usa solo **luglio–settembre** dell'ultimo anno, quando le querce hanno le foglie;
- la media grezza degli ultimi 12 mesi della prima versione (35–41%) non era interpretabile ed è stata tolta.

**La fase "cenere" nella SCL:** la cenere appena deposta finisce spesso nella classe 5, non nella 2. Per questo la fase cenere si vede soprattutto nel picco iniziale di suolo nudo e di BSI.

## 4.6 Clima e topografia

- **Clima (ERA5-Land):**
  - anomalie per anno idrologico (ottobre–settembre) e anomalia standardizzata della pioggia su 12 mesi (stile SPI);
  - confronto con la risposta del controllo e con la riduzione del deficit anno per anno;
  - è un'analisi descrittiva: dopo l'incendio ci sono solo 3 anni.
- **Esposizione (Copernicus DEM):**
  - curve per versanti nord/est/sud/ovest, con pendenza > 5° e severità moderata-alta e alta;
  - per ogni esposizione, il controllo ha la stessa esposizione;
  - *nota:* Sentinel-2 fornisce gli angoli del Sole e del sensore (geometria di osservazione), non l'orientamento del terreno, che si ricava dal DEM.

## 4.7 Suolo SoilGrids, pioggia nello spazio e agricolo: verifiche (sezione 9 del notebook)

Inclusioni ed esclusioni sono decise dai dati. La prima versione delle verifiche ha dato risultati diversi da quelli attesi, e le verifiche sono state corrette di conseguenza.

**Suolo**
- **Cosa è emerso:** con il dato corretto, il suolo varia (CV 8–15%) e il suo R² supera quello della topografia in tutti i tipi di vegetazione. Non si può quindi escludere dicendo che "è uniforme".
- **Il rischio:** SoilGrids è un campo liscio a 250 m e potrebbe fare da semplice **proxy della posizione**.
- **Nuova verifica:** quanto R² **aggiungono** suolo, pioggia, topografia e severità a un modello di sola posizione (piano lineare in x e y; il polinomio di 3° grado della prima versione estrapolava male, vedi 4.8).
  - L'R² si misura con **validazione incrociata a blocchi spaziali di 5 km**, quindi su pixel mai visti, e l'autocorrelazione non gonfia il risultato.
  - Regola fissata prima di vedere i numeri: ΔR²cv ≥ 0.02 nella maggior parte dei tipi di vegetazione → il fattore si tiene. Per il suolo si aggiungono le curve per terzili di argilla e carbonio organico (sezione 9.4).

**Pioggia nello spazio**
- **Cosa è emerso:** 20 celle ERA5-Land sull'area e un rapporto tra variabilità spaziale e temporale di 0.22. La variabilità spaziale non è trascurabile.
- **Nuova verifica:** la pioggia entra nello stesso test ΔR²cv.

**Agricolo**
- **Cosa è emerso:** il criterio dell'ampiezza stagionale **non reggeva**. Le latifoglie decidue (circa 0.48) hanno un'ampiezza maggiore dei campi (circa 0.24).
- **Criteri nuovi:**
  1. **forma del ciclo**: mese del massimo e calo estivo da maggio a settembre (mietitura);
  2. **convergenza dopo l'incendio**: differenza tra agricolo bruciato e non bruciato, prima dell'incendio e dal 2025, confrontata con quella tra vegetazione naturale bruciata e controllo. Conta la **variazione** della differenza (dopo − prima), come nel resto dell'analisi, non il fatto che la differenza sia vicina a zero: i campi "bruciati" erano già più verdi dei non bruciati prima dell'incendio.

## 4.8 Esito delle verifiche e decisioni (14/12/2026)

| Fattore | Evidenza | Decisione |
|---|---|---|
| **Suolo** | Curve per terzili di argilla quasi identiche. ΔR²cv sulla sola posizione (piano lineare): +0.037 latifoglie, +0.011 bosco misto, +0.058 arbusteti, +0.012 prati e pascoli; solo 2 tipi di vegetazione su 4 sopra la soglia di 0.02. Conifere non testate (16 blocchi). Carbonio organico: il terzile basso ha un deficit osservato più basso di 0.03–0.05, ma partiva anche da un deficit iniziale più basso; in % recuperata i terzili differiscono al massimo di 3 punti. È quindi un danno iniziale minore, non un recupero più rapido. | **Escluso come fattore di stratificazione.** Nei limiti del dato SoilGrids, a parità di vegetazione e severità il suolo non cambia in modo apprezzabile la dinamica del recupero. |
| **Pioggia nello spazio** | ΔR²cv ≤ 0 in 3 tipi di vegetazione su 4; +0.05 solo nelle latifoglie | **Esclusa come fattore spaziale**, usata solo nel tempo (sezione 7). |
| **Agricolo** | Calo estivo da maggio a settembre di 0.23–0.25 nei campi, contro 0.00–0.02 nella vegetazione naturale. Differenza tra agricolo bruciato e non bruciato: da +0.09 prima dell'incendio a +0.01 dal 2025, cioè una **variazione di −0.08** di NDVI. Per la vegetazione naturale ad alta severità rispetto al controllo: da +0.06 a −0.10, variazione di −0.16. | **Esclusione confermata dal criterio 1**: la serie è dominata dal calendario agricolo. Il criterio 2 *non* mostra una convergenza completa: resta un deficit di circa metà di quello della vegetazione naturale, coerente con mosaici CORINE che contengono vegetazione naturale bruciata. L'agricolo escluso non va quindi descritto come "già recuperato". |
| **Validazione a blocchi** | Il polinomio di 3° grado della posizione estrapolava male (R²cv negativo) | Sostituito con un piano lineare. Si saltano i tipi di vegetazione con meno di 20 blocchi (le conifere). |

**Severità come predittore: un limite.** La variabile risposta (% recuperata a settembre 2026) è divisa per il deficit di settembre 2023, che è quasi la stessa grandezza del dNBR corretto usato come predittore. Una parte del ΔR²cv della severità (0.13–0.18) può quindi essere un effetto del rapporto e non un effetto ecologico.

**Deficit stagionale.** Dopo l'incendio il deficit è basso in primavera e alto in estate-autunno, perché erbe e arbusti seccano mentre il bosco del controllo resta verde. Si riportano separatamente aprile–maggio (copertura verde totale) e agosto–settembre (copertura legnosa e sempreverde). La "risalita" del 2026 che compariva nelle medie mobili era un effetto del bordo della serie: ora la media mobile usa solo finestre complete e il modello include il ciclo annuale (sezione 4.4).
