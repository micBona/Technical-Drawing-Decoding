# OCR per Disegni Tecnici Meccanici (Python + Flask)

Applicazione web Python specializzata per l'estrazione di quote, diametri e dimensioni da disegni tecnici meccanici utilizzando Tesseract OCR con preprocessing avanzato.

## Caratteristiche Principali

### Preprocessing Intelligente
- **Ottimizzazione automatica** per disegni tecnici di bassa qualità
- **Conversione scala di grigi** per migliorare il riconoscimento
- **Riduzione rumore** per immagini scansionate o fotografate
- **Miglioramento contrasto e nitidezza** regolabili
- **Conversione bianco/nero** con soglia personalizzabile
- **Upscaling automatico** per immagini a bassa risoluzione (< 1500px)
- **Anteprima in tempo reale** dell'ottimizzazione

### Estrazione Valori Tecnici
L'applicazione riconosce ed estrae automaticamente:
- **Dimensioni** con unità di misura (mm, cm, m, in)
- **Diametri** (simboli Ø, φ)
- **Angoli** (gradi °)
- **Tolleranze** (±, +/-)
- **Tutti i valori numerici** presenti nel disegno

### Interfaccia Utente
- **Pannello sinistro**: Anteprima immagine con controlli preprocessing
- **Pannello destro**: Lista verticale dei valori estratti con filtri
- **Toggle originale/ottimizzata** per confrontare le immagini
- **Evidenziazione interattiva**: click su un valore → evidenziato sull'immagine
- **Supporto multilingua**: Italiano, Inglese, Spagnolo, Francese, Tedesco

## Requisiti di Sistema

### Software Necessario

1. **Python 3.8+**
2. **Tesseract OCR**
   - **Windows**: Scarica da https://github.com/UB-Mannheim/tesseract/wiki
     - Installa in `C:\Program Files\Tesseract-OCR\`
     - Aggiungi al PATH di sistema
   - **Linux**: `sudo apt-get install tesseract-ocr tesseract-ocr-ita`
   - **macOS**: `brew install tesseract tesseract-lang`

3. **Language Data** (opzionale per altre lingue):
   - I dati linguistici vengono scaricati automaticamente da Tesseract
   - Per lingue aggiuntive: installa i pacchetti tesseract specifici

## Installazione

### 1. Clona o scarica il progetto

```bash
cd ocr-app-python
```

### 2. Crea un ambiente virtuale (consigliato)

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate
```

### 3. Installa le dipendenze Python

```bash
pip install -r requirements.txt
```

### 4. Configura Tesseract (solo Windows)

Se Tesseract non è nel PATH, modifica `app.py` alla riga 16:

```python
# Decomment e specifica il percorso di Tesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
```

## Avvio

```bash
python app.py
```

L'applicazione sarà disponibile su: **http://localhost:3000**

## Struttura del Progetto

```
ocr-app-python/
├── app.py                 # Server Flask
├── requirements.txt       # Dipendenze Python
├── templates/
│   └── index.html        # Interfaccia HTML
├── static/
│   ├── style.css         # Stili CSS
│   └── script.js         # Logica JavaScript
└── uploads/              # Cartella temporanea (creata automaticamente)
```

## Come Usare

### Caricamento e Ottimizzazione

1. **Carica il disegno**: Clicca su "Scegli Disegno" e seleziona l'immagine
2. **Regola i parametri**:
   - Migliora Contrasto (slider 1.0 - 3.0)
   - Riduzione Rumore
   - Nitidezza
   - Conversione Bianco/Nero (con soglia personalizzata 0-255)
3. **Anteprima**: Clicca su "Anteprima Ottimizzazione"
4. **Confronta**: Usa i pulsanti "Originale/Ottimizzata"

### Esecuzione OCR

1. Seleziona la lingua del testo
2. Clicca su "Esegui OCR"
3. Attendi l'elaborazione (3 fasi: ottimizzazione, riconoscimento, estrazione)
4. Visualizza i risultati:
   - **Lista verticale** con tutti i valori trovati
   - **Filtri per categoria**: Tutti, Dimensioni, Diametri, Angoli, Tolleranze, Numeri
   - **Click su un valore** → evidenziato sull'immagine con rettangolo blu

### Suggerimenti per Risultati Ottimali

#### Disegni scansionati di buona qualità:
- Mantieni le impostazioni predefinite
- Contrasto: 1.5
- Tutte le ottimizzazioni attive tranne bianco/nero

#### Foto o scansioni di bassa qualità:
- Aumenta il contrasto (2.0 - 2.5)
- Attiva la conversione bianco/nero
- Regola la soglia (120-140 per disegni chiari, 80-100 per scuri)

#### Disegni molto piccoli o a bassa risoluzione:
- L'upscaling automatico migliora la qualità
- Aumenta la nitidezza
- Usa conversione bianco/nero per testo più nitido

## Tecnologie Utilizzate

- **Backend**: Python 3, Flask
- **OCR Engine**: Tesseract OCR (pytesseract)
- **Image Processing**: OpenCV (cv2), Pillow
- **Frontend**: HTML5, CSS3, JavaScript (ES6+)

## Formati Supportati

- JPEG/JPG
- PNG
- GIF
- BMP
- TIFF
- WebP

**Dimensione massima**: 10 MB

## Pattern Riconosciuti

L'OCR è ottimizzato per riconoscere:
- Numeri decimali (es: 100, 50.5, 1.234)
- Diametri: Ø25, φ30, Φ 15
- Angoli: 45°, 90°, 30 deg
- Dimensioni: 100mm, 5cm, 2.5in
- Tolleranze: ±0.1, +0.2/-0.1

## Prestazioni

- Preprocessing: ~1-2 secondi
- OCR: ~5-15 secondi (dipende dalla dimensione e complessità)
- La prima esecuzione richiede il download dei dati linguistici Tesseract

## Troubleshooting

### Errore: "tesseract is not installed"
- **Windows**: Installa Tesseract e configura il percorso in `app.py`
- **Linux**: `sudo apt-get install tesseract-ocr`
- **macOS**: `brew install tesseract`

### L'OCR non riconosce i numeri correttamente
- Aumenta il contrasto (2.0-2.5)
- Prova la conversione bianco/nero
- Assicurati che l'immagine non sia troppo sfocata

### L'immagine appare troppo scura dopo l'ottimizzazione
- Riduci il contrasto (1.0 - 1.3)
- Aumenta la soglia di binarizzazione (150-180)

### Valori tecnici non evidenziati sull'immagine
- Il matching tra valori e parole OCR è fuzzy, alcuni valori potrebbero non essere trovati
- Prova a migliorare la qualità dell'immagine con preprocessing più aggressivo

## Differenze rispetto alla versione Node.js

### Vantaggi Python:
- **OpenCV** nativo per image processing (più veloce di Sharp)
- **Librerie scientifiche** Python (NumPy) per elaborazione avanzata
- **Tesseract** più stabile su alcune piattaforme
- **Deployment più semplice** su server Linux

### Prestazioni:
- Preprocessing leggermente più veloce con OpenCV
- OCR comparabile (stessa engine Tesseract)
- Consumo memoria simile

## Licenza

Questo progetto utilizza software open source:
- Flask (BSD License)
- Tesseract OCR (Apache License 2.0)
- OpenCV (Apache License 2.0)
