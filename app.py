from flask import Flask, request, jsonify, send_from_directory, Response
import pytesseract
from PIL import Image
import cv2
import numpy as np
import os
import re
import base64
from io import BytesIO
import json
from werkzeug.utils import secure_filename
from pdf2image import convert_from_path
import tempfile
import pdfplumber

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB max

# Crea cartella uploads se non esiste
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Configurazione Tesseract (Windows)
# Percorso di Tesseract OCR
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff', 'webp', 'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def convert_pdf_to_images(pdf_path):
    """
    Converte tutte le pagine di un PDF in immagini
    Ritorna una lista di percorsi alle immagini e il numero totale di pagine
    """
    try:
        # Cerca Poppler in percorsi comuni su Windows
        poppler_paths = [
            r'C:\Program Files\poppler\Library\bin',
            r'C:\Program Files\Poppler\Library\bin',
            r'C:\poppler\Library\bin',
            os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'WinGet', 'Packages', 'oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe', 'poppler-25.07.0', 'Library', 'bin')
        ]

        poppler_path = None
        for path in poppler_paths:
            if os.path.exists(path):
                poppler_path = path
                break

        # Converti tutte le pagine del PDF in immagini
        if poppler_path:
            images = convert_from_path(pdf_path, dpi=300, poppler_path=poppler_path)
        else:
            # Prova senza specificare il percorso (caso in cui sia nel PATH)
            images = convert_from_path(pdf_path, dpi=300)

        if not images:
            raise Exception("Impossibile convertire il PDF")

        # Salva tutte le pagine come immagini
        image_paths = []
        base_path = pdf_path.replace('.pdf', '')

        for i, image in enumerate(images, start=1):
            image_path = f"{base_path}_page{i}.png"
            image.save(image_path, 'PNG')
            image_paths.append(image_path)

        return image_paths, len(images)
    except Exception as e:
        raise Exception(f"Errore nella conversione PDF: {str(e)}")

def extract_text_from_pdf_page(pdf_path, page_number):
    """
    Estrae testo direttamente dal PDF senza OCR usando pdfplumber
    Ritorna lista di valori numerici trovati e il testo completo
    """
    try:
        print(f"PDF: Estrazione testo dalla pagina {page_number} con pdfplumber")

        with pdfplumber.open(pdf_path) as pdf:
            # Verifica che la pagina esista
            if page_number < 1 or page_number > len(pdf.pages):
                print(f"PDF: Pagina {page_number} non valida (totale: {len(pdf.pages)})")
                return [], ""

            # Estrai la pagina (pdfplumber usa indice 0-based)
            page = pdf.pages[page_number - 1]

            # Estrai il testo dalla pagina
            text = page.extract_text()

            if not text:
                print("PDF: Nessun testo trovato nel PDF")
                return [], ""

            print(f"PDF: Testo estratto ({len(text)} caratteri)")

            # Estrai tutti i numeri dal testo usando pattern completo
            # Cerca numeri con decimali, diametri, angoli, tolleranze, parentesi, asterischi, sezioni
            number_patterns = [
                r'\b\d+\.?\d*\b',  # Numeri normali (es. 10, 10.5)
                r'\(\s*(\d+\.?\d*)\s*\)',  # Numeri tra parentesi (es. (10), (5.5))
                r'[øØΦφ]\s*(\d+\.?\d*)',  # Diametri (es. Ø10)
                r'(\d+\.?\d*)\s*[°º]',  # Angoli (es. 45°)
                r'[±]\s*(\d+\.?\d*)',  # Tolleranze (es. ±0.5)
                r'R\s*(\d+\.?\d*)',  # Raggi (es. R5)
                r'M\s*(\d+)',  # Filettature metriche (es. M10)
                r'\*+\s*(\d+\.?\d*)',  # Numeri con asterischi (es. **10, *5)
                r'(\d+\.?\d*)\s*\*+',  # Numeri seguiti da asterischi (es. 10**, 5*)
                r'§\s*(\d+\.?\d*)',  # Simbolo sezione (es. §10)
                r'(\d+\.?\d*)\s*§',  # Numero seguito da sezione (es. 10§)
                r'⌀\s*(\d+\.?\d*)',  # Simbolo diametro alternativo (es. ⌀10)
            ]

            all_numbers = []
            for pattern in number_patterns:
                matches = re.findall(pattern, text)
                # Appiattisci tuple se ci sono gruppi di cattura
                for match in matches:
                    if isinstance(match, tuple):
                        all_numbers.extend([m for m in match if m])
                    else:
                        all_numbers.append(match)

            # Rimuovi duplicati mantenendo l'ordine
            unique_numbers = []
            seen = set()
            for num in all_numbers:
                if num not in seen:
                    seen.add(num)
                    unique_numbers.append(num)

            print(f"PDF: Trovati {len(unique_numbers)} valori numerici unici: {', '.join(unique_numbers[:20])}")
            if len(unique_numbers) > 20:
                print(f"PDF: ... (+{len(unique_numbers)-20} altri)")

            return unique_numbers, text

    except Exception as e:
        print(f"PDF: Errore estrazione testo con pdfplumber: {str(e)}")
        import traceback
        traceback.print_exc()
        return [], ""

def preprocess_image_for_technical_drawing(image_path, options=None):
    """
    Preprocessing dell'immagine ottimizzato per disegni tecnici meccanici
    """
    if options is None:
        options = {}

    enhance = options.get('enhance', True)
    denoise = options.get('denoise', True)
    contrast = float(options.get('contrast', 1.5))
    brightness = float(options.get('brightness', 1.1))
    sharpen = options.get('sharpen', True)
    threshold = options.get('threshold', False)
    threshold_value = int(options.get('thresholdValue', 128))

    # Leggi immagine
    img = cv2.imread(image_path)

    # Converti in scala di grigi
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Ridimensiona per OCR ottimale (minimo 2000px larghezza)
    height, width = gray.shape
    if width < 2000:
        scale_factor = 2000 / width
        new_width = int(width * scale_factor)
        new_height = int(height * scale_factor)
        gray = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
    elif width > 4000:
        # Non esagerare con dimensioni troppo grandi
        scale_factor = 4000 / width
        new_width = int(width * scale_factor)
        new_height = int(height * scale_factor)
        gray = cv2.resize(gray, (new_width, new_height), interpolation=cv2.INTER_AREA)

    # Riduzione rumore PRIMA di altri processing
    if denoise:
        gray = cv2.fastNlMeansDenoising(gray, h=10)

    # Migliora contrasto e luminosità
    if enhance:
        # Applica CLAHE (Contrast Limited Adaptive Histogram Equalization)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        gray = clahe.apply(gray)
        # Poi applica contrasto manuale
        gray = cv2.convertScaleAbs(gray, alpha=contrast, beta=(brightness - 1) * 50)

    # Sharpening più aggressivo per testo tecnico
    if sharpen:
        kernel = np.array([[-1,-1,-1],
                          [-1, 9,-1],
                          [-1,-1,-1]])
        gray = cv2.filter2D(gray, -1, kernel)
        # Secondo passaggio di sharpening
        kernel2 = np.array([[0,-1,0],
                           [-1, 5,-1],
                           [0,-1,0]])
        gray = cv2.filter2D(gray, -1, kernel2)

    # Binarizzazione
    if threshold:
        _, gray = cv2.threshold(gray, threshold_value, 255, cv2.THRESH_BINARY)

    # Normalizzazione
    gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)

    # Salva immagine processata
    processed_path = image_path.replace('.', '-processed.')
    processed_path = os.path.splitext(processed_path)[0] + '.png'
    cv2.imwrite(processed_path, gray)

    return processed_path

def rotate_image(image_path, angle):
    """
    Ruota l'immagine di un angolo specificato (90, 180, 270)
    Ritorna il percorso dell'immagine ruotata
    """
    img = cv2.imread(image_path)

    if angle == 90:
        rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif angle == 180:
        rotated = cv2.rotate(img, cv2.ROTATE_180)
    elif angle == 270:
        rotated = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    else:
        return image_path

    # Salva immagine ruotata
    rotated_path = image_path.replace('.png', f'_rot{angle}.png')
    cv2.imwrite(rotated_path, rotated)

    return rotated_path

def transform_bbox_for_rotation(bbox, img_width, img_height, angle):
    """
    Trasforma le coordinate del bounding box dopo la rotazione
    """
    x0, y0, x1, y1 = bbox['x0'], bbox['y0'], bbox['x1'], bbox['y1']

    if angle == 90:
        # Rotazione 90° oraria: (x,y) -> (h-y, x)
        new_x0 = img_height - y1
        new_y0 = x0
        new_x1 = img_height - y0
        new_y1 = x1
    elif angle == 180:
        # Rotazione 180°: (x,y) -> (w-x, h-y)
        new_x0 = img_width - x1
        new_y0 = img_height - y1
        new_x1 = img_width - x0
        new_y1 = img_height - y0
    elif angle == 270:
        # Rotazione 270° oraria: (x,y) -> (y, w-x)
        new_x0 = y0
        new_y0 = img_width - x1
        new_x1 = y1
        new_y1 = img_width - x0
    else:
        return bbox

    return {
        'x0': int(new_x0),
        'y0': int(new_y0),
        'x1': int(new_x1),
        'y1': int(new_y1)
    }

def crop_and_verify_value(image_path, bbox, original_text, language='eng', rotation_angle=0):
    """
    Fa uno zoom sull'area del valore e riesegue l'OCR per verifica
    Ritorna il testo verificato, la confidenza, e una lista di nuovi valori trovati nell'area
    """
    try:
        # Leggi immagine
        img = cv2.imread(image_path)
        img_height, img_width = img.shape[:2]

        # Espandi il bbox per includere contesto (50% in più per catturare valori vicini)
        x0, y0, x1, y1 = bbox['x0'], bbox['y0'], bbox['x1'], bbox['y1']
        width = x1 - x0
        height = y1 - y0

        expand_x = int(width * 0.5)
        expand_y = int(height * 0.5)

        # Calcola coordinate espanse con controllo limiti
        new_x0 = max(0, x0 - expand_x)
        new_y0 = max(0, y0 - expand_y)
        new_x1 = min(img.shape[1], x1 + expand_x)
        new_y1 = min(img.shape[0], y1 + expand_y)

        # Estrai crop
        cropped = img[new_y0:new_y1, new_x0:new_x1]

        # Ridimensiona il crop per migliorare OCR (almeno 300px di larghezza)
        crop_height, crop_width = cropped.shape[:2]
        scale = 1.0
        if crop_width < 300:
            scale = 300 / crop_width
            new_width = int(crop_width * scale)
            new_height = int(crop_height * scale)
            cropped = cv2.resize(cropped, (new_width, new_height), interpolation=cv2.INTER_CUBIC)

        # Converti in PIL Image per Tesseract
        cropped_rgb = cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(cropped_rgb)

        # OCR configurato per testo sparso - cerchiamo TUTTI i valori nell'area
        ocr_config = '--psm 11 --oem 3 -c tessedit_char_whitelist=0123456789.,+-×°ØøΦφmMcCRrxnN '

        # Esegui OCR con dati dettagliati
        ocr_data = pytesseract.image_to_data(
            pil_image,
            lang=language,
            config=ocr_config,
            output_type=pytesseract.Output.DICT
        )

        # Trova il valore originale verificato E nuovi valori
        best_conf = 0
        best_text = original_text
        new_values = []  # Lista di nuovi valori trovati

        for i in range(len(ocr_data['text'])):
            word = ocr_data['text'][i].strip()
            if word:
                try:
                    conf = int(ocr_data['conf'][i])

                    # Verifica se è un valore valido (numerico o simbolo)
                    is_numeric = any(c.isdigit() for c in word)
                    is_symbol = word in '.,+-×°ØøΦφ'
                    is_valid = (is_numeric or is_symbol) and len(word) >= 1

                    if is_valid and conf > 0:
                        # Calcola bbox del valore trovato nell'immagine zoomata
                        crop_bbox_x0 = ocr_data['left'][i]
                        crop_bbox_y0 = ocr_data['top'][i]
                        crop_bbox_x1 = crop_bbox_x0 + ocr_data['width'][i]
                        crop_bbox_y1 = crop_bbox_y0 + ocr_data['height'][i]

                        # Trasforma le coordinate dal crop all'immagine originale
                        # Inverti lo scaling
                        if scale > 1.0:
                            crop_bbox_x0 = int(crop_bbox_x0 / scale)
                            crop_bbox_y0 = int(crop_bbox_y0 / scale)
                            crop_bbox_x1 = int(crop_bbox_x1 / scale)
                            crop_bbox_y1 = int(crop_bbox_y1 / scale)

                        # Aggiungi offset del crop
                        original_bbox = {
                            'x0': new_x0 + crop_bbox_x0,
                            'y0': new_y0 + crop_bbox_y0,
                            'x1': new_x0 + crop_bbox_x1,
                            'y1': new_y0 + crop_bbox_y1
                        }

                        # Verifica se è il valore originale o un nuovo valore
                        center_x = (original_bbox['x0'] + original_bbox['x1']) / 2
                        center_y = (original_bbox['y0'] + original_bbox['y1']) / 2
                        orig_center_x = (x0 + x1) / 2
                        orig_center_y = (y0 + y1) / 2
                        distance = ((center_x - orig_center_x)**2 + (center_y - orig_center_y)**2)**0.5

                        if distance < 30:  # È il valore originale
                            if conf > best_conf:
                                best_conf = conf
                                best_text = word
                        else:  # È un nuovo valore trovato nelle vicinanze
                            new_values.append({
                                'text': word,
                                'bbox': original_bbox,
                                'confidence': conf,
                                'rotation': rotation_angle
                            })

                except (ValueError, TypeError):
                    pass

        return best_text, best_conf, new_values

    except Exception as e:
        print(f"Errore nel crop verification: {str(e)}")
        return original_text, 0, []

def extract_technical_values(text, words_data, image_path=None, language='eng'):
    """
    Estrae valori tecnici dal testo OCR con doppio check su crop
    """
    results = {
        'dimensions': [],
        'diameters': [],
        'angles': [],
        'tolerances': [],
        'allNumbers': [],
        'rawText': text
    }

    # Pattern per numeri
    number_pattern = r'\b\d+\.?\d*\b'
    numbers = re.findall(number_pattern, text)
    results['allNumbers'] = list(set(numbers))

    # Pattern per diametri
    diameter_pattern = r'[øØΦφ]\s*(\d+\.?\d*)'
    diameters = re.findall(diameter_pattern, text, re.IGNORECASE)
    results['diameters'] = diameters

    # Pattern per angoli
    angle_pattern = r'(\d+\.?\d*)\s*[°º]|(\d+\.?\d*)\s*deg'
    angles = re.findall(angle_pattern, text, re.IGNORECASE)
    results['angles'] = [a[0] or a[1] for a in angles]

    # Pattern per tolleranze
    tolerance_pattern = r'[±]\s*\d+\.?\d*|[+]\d+\.?\d*\s*/\s*[-]\d+\.?\d*'
    tolerances = re.findall(tolerance_pattern, text, re.IGNORECASE)
    results['tolerances'] = tolerances

    # Pattern per dimensioni con unità
    dimension_pattern = r'(\d+\.?\d*)\s*(mm|cm|m|in|inch)'
    dimensions = re.findall(dimension_pattern, text, re.IGNORECASE)
    results['dimensions'] = [{'value': d[0], 'unit': d[1]} for d in dimensions]

    return results

@app.route('/')
def index():
    return send_from_directory('templates', 'index.html')

@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)

@app.route('/api/upload-pdf', methods=['POST'])
def upload_pdf():
    """
    Endpoint per caricare PDF e ottenere informazioni sulle pagine
    """
    if 'file' not in request.files:
        return jsonify({'error': 'Nessun file caricato'}), 400

    file = request.files['file']
    if file.filename == '' or not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'File non valido. Richiesto PDF'}), 400

    # Salva file temporaneo
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    try:
        # Converti PDF in immagini
        image_paths, total_pages = convert_pdf_to_images(filepath)

        # Leggi prima pagina e converti in base64
        with open(image_paths[0], 'rb') as f:
            img_data = f.read()
            img_base64 = base64.b64encode(img_data).decode('utf-8')

        # Salva i percorsi in una sessione temporanea (usando il nome file come chiave)
        session_key = filename.replace('.pdf', '')

        return jsonify({
            'success': True,
            'totalPages': total_pages,
            'sessionKey': session_key,
            'firstPageImage': f'data:image/png;base64,{img_base64}'
        })

    except Exception as e:
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': str(e)}), 500

@app.route('/api/get-pdf-page', methods=['POST'])
def get_pdf_page():
    """
    Endpoint per ottenere una pagina specifica del PDF
    """
    data = request.get_json()
    session_key = data.get('sessionKey')
    page_number = int(data.get('pageNumber', 1))

    if not session_key:
        return jsonify({'error': 'Session key mancante'}), 400

    # Costruisci il percorso dell'immagine della pagina
    image_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_key}_page{page_number}.png")

    if not os.path.exists(image_path):
        return jsonify({'error': 'Pagina non trovata'}), 404

    try:
        # Leggi immagine e converti in base64
        with open(image_path, 'rb') as f:
            img_data = f.read()
            img_base64 = base64.b64encode(img_data).decode('utf-8')

        return jsonify({
            'success': True,
            'image': f'data:image/png;base64,{img_base64}',
            'pageNumber': page_number
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/preview-preprocessing', methods=['POST'])
def preview_preprocessing():
    """
    Endpoint per anteprima preprocessing
    """
    if 'image' not in request.files:
        return jsonify({'error': 'Nessuna immagine caricata'}), 400

    file = request.files['image']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'File non valido'}), 400

    # Salva file temporaneo
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    pdf_image_path = None

    try:
        # Se è un PDF, usa la pagina specificata
        if filepath.lower().endswith('.pdf'):
            page_number = int(request.form.get('pdfPage', 1))
            session_key = request.form.get('sessionKey', filename.replace('.pdf', ''))
            pdf_image_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_key}_page{page_number}.png")

            if not os.path.exists(pdf_image_path):
                # Se non esiste, converti il PDF
                image_paths, _ = convert_pdf_to_images(filepath)
                pdf_image_path = image_paths[page_number - 1]

            filepath = pdf_image_path
        # Ottieni opzioni
        options = {
            'enhance': request.form.get('enhance') == 'true',
            'denoise': request.form.get('denoise') == 'true',
            'sharpen': request.form.get('sharpen') == 'true',
            'threshold': request.form.get('threshold') == 'true',
            'contrast': request.form.get('contrast', 1.5),
            'brightness': request.form.get('brightness', 1.1),
            'thresholdValue': request.form.get('thresholdValue', 128)
        }

        # Processa immagine
        processed_path = preprocess_image_for_technical_drawing(filepath, options)

        # Leggi immagine processata e converti in base64
        with open(processed_path, 'rb') as f:
            img_data = f.read()
            img_base64 = base64.b64encode(img_data).decode('utf-8')

        # Pulisci file temporanei
        if os.path.exists(filepath):
            os.remove(filepath)
        if pdf_image_path and os.path.exists(pdf_image_path):
            os.remove(pdf_image_path)
        if os.path.exists(processed_path):
            os.remove(processed_path)

        return jsonify({
            'success': True,
            'image': f'data:image/png;base64,{img_base64}'
        })

    except Exception as e:
        if os.path.exists(filepath):
            os.remove(filepath)
        if pdf_image_path and os.path.exists(pdf_image_path):
            os.remove(pdf_image_path)
        return jsonify({'error': str(e)}), 500

@app.route('/api/ocr', methods=['POST'])
def ocr_processing():
    """
    Endpoint OCR con streaming
    """
    if 'image' not in request.files:
        return jsonify({'error': 'Nessuna immagine caricata'}), 400

    file = request.files['image']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'File non valido'}), 400

    # Salva file temporaneo
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    # Ottieni parametri PRIMA di creare il generatore
    # Usa sempre inglese per migliore riconoscimento numeri
    language = 'eng'
    options = {
        'enhance': request.form.get('enhance') != 'false',
        'denoise': request.form.get('denoise') != 'false',
        'sharpen': request.form.get('sharpen') != 'false',
        'threshold': request.form.get('threshold') == 'true',
        'contrast': request.form.get('contrast', 1.5),
        'brightness': request.form.get('brightness', 1.1),
        'thresholdValue': request.form.get('thresholdValue', 128)
    }

    # Ottieni parametri PDF prima del generatore
    is_pdf = filepath.lower().endswith('.pdf')
    pdf_page_number = int(request.form.get('pdfPage', 1)) if is_pdf else 1
    pdf_session_key = request.form.get('sessionKey', secure_filename(file.filename).replace('.pdf', '')) if is_pdf else None

    def generate():
        processed_path = None
        pdf_image_path = None
        try:
            print("OCR: Inizio elaborazione")

            # Se è un PDF, usa la pagina specificata
            current_filepath = filepath
            if is_pdf:
                print("OCR: Caricamento pagina PDF")
                yield f"data: {json.dumps({'status': 'loading pdf page', 'progress': 0.05})}\n\n"

                pdf_image_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{pdf_session_key}_page{pdf_page_number}.png")

                if not os.path.exists(pdf_image_path):
                    # Se non esiste, converti il PDF
                    print("OCR: Conversione PDF in immagini")
                    image_paths, _ = convert_pdf_to_images(filepath)
                    pdf_image_path = image_paths[pdf_page_number - 1]

                current_filepath = pdf_image_path
                print("OCR: Pagina PDF caricata")

            # Step 1: Preprocessing
            print("OCR: Inizio preprocessing")
            yield f"data: {json.dumps({'status': 'preprocessing', 'progress': 0.1})}\n\n"

            processed_path = preprocess_image_for_technical_drawing(current_filepath, options)
            print("OCR: Preprocessing completato")

            yield f"data: {json.dumps({'status': 'preprocessing complete', 'progress': 0.3})}\n\n"

            # Step 2: OCR MULTI-ROTAZIONE
            print("OCR: Inizio riconoscimento testo multi-rotazione")
            yield f"data: {json.dumps({'status': 'recognizing text', 'progress': 0.5})}\n\n"

            # Carica immagine originale
            img = Image.open(processed_path)
            img_width, img_height = img.size
            print(f"OCR: Dimensioni immagine originale {img_width}x{img_height}")

            # OCR ottimizzato per disegni tecnici con testo sparso
            ocr_config = '--psm 11 --oem 3 -c tessedit_char_whitelist=0123456789.,+-×°ØøΦφmMcCRrxnN '

            # Lista per raccogliere tutti i risultati dalle 4 rotazioni
            all_words = []
            all_texts = []

            # Array di rotazioni da testare
            rotations = [0, 90, 180, 270]

            # Estrazione PDF - Esegui SOLO per PDF PRIMA della rotazione 0°
            pdf_values = []
            if is_pdf:
                print("PDF: Inizio estrazione testo dal PDF")
                yield f"data: {json.dumps({'status': 'Estrazione testo dal PDF (senza OCR)', 'progress': 0.48})}\n\n"

                pdf_numbers, pdf_text = extract_text_from_pdf_page(filepath, pdf_page_number)

                if pdf_numbers:
                    print(f"PDF: Trovati {len(pdf_numbers)} valori nel PDF")
                    yield f"data: {json.dumps({'status': f'PDF - Trovati {len(pdf_numbers)} valori: {", ".join(pdf_numbers[:10])}', 'progress': 0.49})}\n\n"

                    # Crea "word objects" per i valori PDF (senza bbox perché non abbiamo coordinate)
                    # Li aggiungeremo alla rotazione 0° con confidenza 100
                    for num in pdf_numbers:
                        pdf_values.append({
                            'text': num,
                            'bbox': {'x0': 0, 'y0': 0, 'x1': 0, 'y1': 0},  # Bbox fittizio
                            'confidence': 100,  # Alta confidenza per valori estratti direttamente
                            'rotation': 0,
                            'source': 'pdf'  # Marca come proveniente da PDF
                        })
                else:
                    print("PDF: Nessun testo trovato nel PDF, si prosegue con solo OCR")
                    yield f"data: {json.dumps({'status': 'PDF senza testo embedded - solo OCR', 'progress': 0.49})}\n\n"

            for rotation_idx, angle in enumerate(rotations):
                progress = 0.5 + (rotation_idx * 0.075)  # 0.5 -> 0.575 -> 0.65 -> 0.725
                print(f"OCR: Scansione rotazione {angle}°")
                yield f"data: {json.dumps({'status': f'Rotazione {angle}° - Inizio scansione', 'progress': progress})}\n\n"

                # Ruota l'immagine se necessario
                if angle == 0:
                    rotated_path = processed_path
                    current_img = img
                    current_width = img_width
                    current_height = img_height
                else:
                    # Ruota l'immagine preprocessata
                    rotated_path = rotate_image(processed_path, angle)

                    # APPLICA PREPROCESSING AGGIUNTIVO sull'immagine ruotata per migliorare OCR
                    print(f"OCR: Preprocessing aggiuntivo su rotazione {angle}°")
                    rotated_img = cv2.imread(rotated_path)

                    # Converti in scala di grigi se non lo è già
                    if len(rotated_img.shape) == 3:
                        rotated_img = cv2.cvtColor(rotated_img, cv2.COLOR_BGR2GRAY)

                    # Sharpening aggressivo per testo ruotato
                    kernel = np.array([[-1,-1,-1], [-1, 9,-1], [-1,-1,-1]])
                    rotated_img = cv2.filter2D(rotated_img, -1, kernel)

                    # Contrasto migliorato
                    rotated_img = cv2.convertScaleAbs(rotated_img, alpha=1.3, beta=10)

                    # Salva l'immagine preprocessata
                    cv2.imwrite(rotated_path, rotated_img)

                    current_img = Image.open(rotated_path)
                    current_width, current_height = current_img.size

                print(f"OCR: Esecuzione pytesseract su rotazione {angle}° ({current_width}x{current_height})")
                yield f"data: {json.dumps({'status': f'Rotazione {angle}° - Esecuzione OCR', 'progress': progress + 0.01})}\n\n"

                # Usa SOLO PSM 11 per mantenere l'accuratezza
                ocr_config_main = '--psm 11 --oem 3 -c tessedit_char_whitelist=0123456789.,+-×°ØøΦφmMcCRrxnN '

                ocr_data = pytesseract.image_to_data(
                    current_img,
                    lang=language,
                    config=ocr_config_main,
                    output_type=pytesseract.Output.DICT
                )
                print(f"OCR: OCR completato - {len(ocr_data['text'])} box trovati")

                # Estrai testo completo
                text = pytesseract.image_to_string(current_img, lang=language, config=ocr_config_main)
                all_texts.append(text)

                # Estrai parole con bounding boxes
                n_boxes = len(ocr_data['text'])
                print(f"OCR: Analisi di {n_boxes} box per rotazione {angle}°")

                # Lista temporanea per valori trovati in questa rotazione (prima dello zoom)
                rotation_values = []

                for i in range(n_boxes):
                    try:
                        conf = int(ocr_data['conf'][i]) if ocr_data['conf'][i] not in ['-1', ''] else 0
                    except (ValueError, TypeError):
                        conf = 0

                    word_text = ocr_data['text'][i].strip()
                    if word_text and len(word_text) > 0:
                        is_numeric = any(c.isdigit() for c in word_text)
                        is_symbol = word_text in '.,+-×°ØøΦφ'
                        is_valid_length = len(word_text) > 1

                        if is_numeric or is_symbol or is_valid_length:
                            bbox = {
                                'x0': ocr_data['left'][i],
                                'y0': ocr_data['top'][i],
                                'x1': ocr_data['left'][i] + ocr_data['width'][i],
                                'y1': ocr_data['top'][i] + ocr_data['height'][i]
                            }

                            rotation_values.append({
                                'text': word_text,
                                'bbox': bbox,
                                'confidence': conf
                            })

                # ZOOM VERIFICATION su TUTTI i valori trovati in questa rotazione
                print(f"OCR: Zoom verification su {len(rotation_values)} valori per rotazione {angle}°")
                zoom_count = 0

                for idx, value in enumerate(rotation_values):
                    word_text = value['text']
                    bbox = value['bbox']
                    conf = value['confidence']
                    is_numeric = any(c.isdigit() for c in word_text)

                    # Esegui zoom verification su TUTTI i valori numerici (non solo quelli con bassa confidenza)
                    if is_numeric:
                        zoom_count += 1
                        print(f"OCR: Zoom {zoom_count}/{len([v for v in rotation_values if any(c.isdigit() for c in v['text'])])} su '{word_text}' (conf: {conf}) rot {angle}°")

                        verified_text, verified_conf, new_values = crop_and_verify_value(
                            rotated_path, bbox, word_text, language, angle
                        )

                        # Aggiorna il valore se la confidenza è migliorata
                        if verified_conf > conf:
                            print(f"OCR: Verificato '{word_text}' -> '{verified_text}' (conf: {conf} -> {verified_conf})")
                            rotation_values[idx]['text'] = verified_text
                            rotation_values[idx]['confidence'] = verified_conf

                        # Aggiungi nuovi valori trovati durante lo zoom
                        if new_values:
                            print(f"OCR: Trovati {len(new_values)} nuovi valori durante zoom: {[v['text'] for v in new_values]}")
                            rotation_values.extend(new_values)

                print(f"OCR: Dopo zoom verification: {len(rotation_values)} valori totali per rotazione {angle}°")

                # Trasforma tutti i bbox nelle coordinate originali (0°) e aggiungi alla lista globale
                for value in rotation_values:
                    bbox = value['bbox']

                    # Trasforma bbox nelle coordinate originali (0°)
                    if angle != 0:
                        # Per la trasformazione inversa, usa le dimensioni dell'immagine ruotata
                        if angle in [90, 270]:
                            # 90° e 270° scambiano larghezza e altezza
                            bbox = transform_bbox_for_rotation(bbox, current_height, current_width, angle)
                        else:
                            bbox = transform_bbox_for_rotation(bbox, current_width, current_height, angle)

                    all_words.append({
                        'text': value['text'],
                        'bbox': bbox,
                        'confidence': value['confidence'],
                        'rotation': angle
                    })

                # MOSTRA I VALORI TROVATI in questa rotazione
                values_found = [v['text'] for v in rotation_values if any(c.isdigit() for c in v['text'])]
                values_str = ', '.join(values_found[:15])  # Mostra max 15 valori
                if len(values_found) > 15:
                    values_str += f' ... (+{len(values_found)-15} altri)'

                print(f"OCR: Rotazione {angle}° completata - {len(values_found)} valori: {values_str}")
                yield f"data: {json.dumps({'status': f'Rotazione {angle}° - Trovati {len(values_found)} valori: {values_str}', 'progress': progress + 0.07})}\n\n"

                # Cleanup immagine ruotata
                if angle != 0 and os.path.exists(rotated_path):
                    os.remove(rotated_path)

            print(f"OCR: Completate {len(rotations)} scansioni, totale {len(all_words)} valori trovati")

            # Aggiungi valori PDF alla lista all_words, ma prima cerca di trovare bbox dall'OCR
            if pdf_values:
                print(f"PDF: Aggiungo {len(pdf_values)} valori da PDF extraction alla lista all_words")
                print(f"PDF: Tentativo di associare bbox OCR ai valori PDF...")

                # Per ogni valore PDF, cerca se esiste un match nell'OCR
                for pdf_value in pdf_values:
                    pdf_text = pdf_value['text']
                    bbox_found = False

                    # Cerca match esatto nell'OCR
                    for ocr_word in all_words:
                        if ocr_word['text'] == pdf_text:
                            # Trovato match! Usa il bbox dall'OCR
                            pdf_value['bbox'] = ocr_word['bbox'].copy()
                            pdf_value['rotation'] = ocr_word['rotation']
                            bbox_found = True
                            print(f"PDF: Bbox trovato per '{pdf_text}' da OCR (rotazione {ocr_word['rotation']}°)")
                            break

                    # Se non trovato match esatto, cerca match parziale (solo numeri)
                    if not bbox_found:
                        pdf_numeric = ''.join(filter(str.isdigit, pdf_text.replace('.', '')))
                        if pdf_numeric:
                            for ocr_word in all_words:
                                ocr_numeric = ''.join(filter(str.isdigit, ocr_word['text'].replace('.', '')))
                                if pdf_numeric == ocr_numeric:
                                    pdf_value['bbox'] = ocr_word['bbox'].copy()
                                    pdf_value['rotation'] = ocr_word['rotation']
                                    bbox_found = True
                                    print(f"PDF: Bbox trovato per '{pdf_text}' tramite match numerico da '{ocr_word['text']}' (rot {ocr_word['rotation']}°)")
                                    break

                    if bbox_found:
                        pdf_value['source'] = 'pdf-with-bbox'  # Marca come PDF con coordinate
                    else:
                        print(f"PDF: Nessun bbox trovato per '{pdf_text}' - rimarrà senza coordinate")

                all_words.extend(pdf_values)

            yield f"data: {json.dumps({'status': 'merging results', 'progress': 0.8})}\n\n"

            # Step 3: Unisci risultati e rimuovi duplicati
            print("OCR: Unione risultati e rimozione duplicati (PDF + OCR)")

            # Prima rimuovi duplicati esatti all'interno della stessa rotazione
            print(f"OCR: Prima del merge: {len(all_words)} valori totali")

            # Raggruppa valori simili nella stessa posizione
            merged_words = []
            for word in all_words:
                # Cerca se esiste già un valore simile nella stessa posizione
                is_duplicate = False

                # Gestione speciale per valori PDF (bbox 0,0,0,0)
                is_pdf_value = word.get('source') == 'pdf'

                for existing in merged_words:
                    is_existing_pdf = existing.get('source') == 'pdf'

                    # Per valori PDF, verifica solo il testo (non la posizione)
                    if is_pdf_value or is_existing_pdf:
                        if word['text'] == existing['text']:
                            is_duplicate = True
                            # Mantieni quello con confidenza maggiore
                            if word['confidence'] > existing['confidence']:
                                existing['confidence'] = word['confidence']
                                existing['bbox'] = word['bbox']
                                existing['rotation'] = word['rotation']
                                if is_pdf_value:
                                    existing['source'] = 'pdf'
                            break
                    else:
                        # Logica normale per valori OCR con bbox
                        # Calcola distanza tra centri dei bounding boxes
                        word_center_x = (word['bbox']['x0'] + word['bbox']['x1']) / 2
                        word_center_y = (word['bbox']['y0'] + word['bbox']['y1']) / 2
                        existing_center_x = (existing['bbox']['x0'] + existing['bbox']['x1']) / 2
                        existing_center_y = (existing['bbox']['y0'] + existing['bbox']['y1']) / 2

                        dx = abs(word_center_x - existing_center_x)
                        dy = abs(word_center_y - existing_center_y)
                        distance = (dx**2 + dy**2)**0.5

                        # Se sono vicini (entro 40 pixel) e il testo è identico
                        if distance < 40 and word['text'] == existing['text']:
                            is_duplicate = True
                            # Mantieni quello con confidenza maggiore
                            if word['confidence'] > existing['confidence']:
                                existing['confidence'] = word['confidence']
                                existing['bbox'] = word['bbox']
                                existing['rotation'] = word['rotation']
                            break

                        # Se sono MOLTO vicini (entro 20 pixel), considera simili anche con testo leggermente diverso
                        if distance < 20:
                            # Verifica se i testi sono simili (stesso numero di cifre)
                            word_digits = ''.join(filter(str.isdigit, word['text']))
                            existing_digits = ''.join(filter(str.isdigit, existing['text']))
                            if word_digits and existing_digits and word_digits == existing_digits:
                                is_duplicate = True
                                # Mantieni quello con confidenza maggiore
                                if word['confidence'] > existing['confidence']:
                                    existing['text'] = word['text']
                                    existing['confidence'] = word['confidence']
                                    existing['bbox'] = word['bbox']
                                    existing['rotation'] = word['rotation']
                                break

                if not is_duplicate:
                    merged_words.append(word)

            print(f"OCR: Dopo merge: {len(merged_words)} valori unici")

            # Log dei valori trovati per ogni rotazione
            for angle in [0, 90, 180, 270]:
                count = len([w for w in merged_words if w['rotation'] == angle])
                print(f"OCR: Rotazione {angle}°: {count} valori unici")

            # Usa il testo completo dalla prima scansione (0°)
            text = all_texts[0]

            # Calcola confidenza media
            confidences = [w['confidence'] for w in merged_words if w['confidence'] > 0]
            avg_confidence = sum(confidences) // len(confidences) if confidences else 0

            # Step 4: Estrazione valori tecnici
            yield f"data: {json.dumps({'status': 'extracting values', 'progress': 0.95})}\n\n"
            technical_data = extract_technical_values(text, merged_words, processed_path, language)
            print(f"OCR: Valori estratti - {len(merged_words)} parole totali")
            print(f"OCR: Multi-rotazione completata")

            # Usa i valori merged
            words = merged_words

            # Raggruppa valori per rotazione per visualizzazione
            values_by_rotation = {
                0: [],
                90: [],
                180: [],
                270: []
            }

            for word in words:
                rotation = word.get('rotation', 0)
                if rotation in values_by_rotation:
                    values_by_rotation[rotation].append({
                        'text': word['text'],
                        'confidence': word['confidence']
                    })

            print(f"OCR: Raggruppamento per rotazione completato")
            for angle in [0, 90, 180, 270]:
                print(f"OCR: Rotazione {angle}°: {len(values_by_rotation[angle])} valori dopo merge")

            # Crea lista unificata finale con SOLO valori numerici (da tutte le rotazioni + PDF)
            unified_numeric_list = []
            seen_numeric_values = set()

            for word in merged_words:
                text_value = word['text']

                # Estrai solo i numeri dal testo (rimuovi simboli)
                # Cerca pattern numerici puri
                numeric_matches = re.findall(r'\d+\.?\d*', text_value)

                for num in numeric_matches:
                    if num and num not in seen_numeric_values:
                        seen_numeric_values.add(num)

                        # Determina la source corretta
                        source = word.get('source', 'ocr')
                        # Se è 'pdf-with-bbox', semplifica a 'pdf' ma mantieni il bbox
                        if source == 'pdf-with-bbox':
                            source = 'pdf'

                        # Verifica se il bbox è valido (non fittizio)
                        bbox = word.get('bbox', {'x0': 0, 'y0': 0, 'x1': 0, 'y1': 0})
                        has_valid_bbox = not (bbox['x0'] == 0 and bbox['y0'] == 0 and bbox['x1'] == 0 and bbox['y1'] == 0)

                        unified_numeric_list.append({
                            'value': num,
                            'originalText': text_value,  # Testo originale per evidenziazione
                            'bbox': bbox,
                            'confidence': word['confidence'],
                            'rotation': word.get('rotation', 0),
                            'source': source,  # 'pdf' o 'ocr'
                            'hasValidBbox': has_valid_bbox  # Indica se può essere evidenziato
                        })

            # Ordina per valore numerico (se possibile)
            try:
                unified_numeric_list.sort(key=lambda x: float(x['value']))
            except:
                # Se non tutti sono convertibili in float, mantieni l'ordine originale
                pass

            print(f"OCR: Lista unificata finale: {len(unified_numeric_list)} valori numerici unici")
            print(f"OCR: Valori unificati: {', '.join([v['value'] for v in unified_numeric_list[:30]])}")
            if len(unified_numeric_list) > 30:
                print(f"OCR: ... (+{len(unified_numeric_list)-30} altri)")

            # Risultato finale
            result = {
                'status': 'complete',
                'text': text,
                'confidence': avg_confidence,
                'technicalData': technical_data,
                'words': words,
                'imageWidth': img_width,
                'imageHeight': img_height,
                'valuesByRotation': values_by_rotation,  # Valori raggruppati per rotazione
                'unifiedNumericList': unified_numeric_list  # NUOVA LISTA UNIFICATA
            }

            print("OCR: Invio risultato finale")
            yield f"data: {json.dumps(result)}\n\n"
            print("OCR: Completato con successo")

        except Exception as e:
            print(f"OCR ERRORE: {str(e)}")
            import traceback
            traceback.print_exc()
            yield f"data: {json.dumps({'status': 'error', 'message': str(e)})}\n\n"

        finally:
            # Pulizia file temporanei
            # NOTA: NON eliminiamo pdf_image_path perché serve per l'analisi LLM successiva
            if os.path.exists(filepath):
                os.remove(filepath)
            # if pdf_image_path and os.path.exists(pdf_image_path):
            #     os.remove(pdf_image_path)  # COMMENTATO - necessario per LLM
            if processed_path and os.path.exists(processed_path):
                os.remove(processed_path)

    return Response(generate(), mimetype='text/event-stream')

@app.route('/api/llm-analysis', methods=['POST'])
def llm_analysis_endpoint():
    """
    Endpoint per analisi LLM con classificazione CNN
    Richiede che sia già stato eseguito l'OCR
    """
    print("[LLM] CHECKPOINT 1: Endpoint chiamato")
    data = request.get_json()
    print(f"[LLM] CHECKPOINT 2: Dati ricevuti: {data}")

    if not data:
        print("[LLM] ERRORE: Nessun dato ricevuto")
        return jsonify({'error': 'Nessun dato ricevuto'}), 400

    session_key = data.get('sessionKey')
    page_number = int(data.get('pageNumber', 1))
    ocr_values = data.get('ocrValues', [])  # Valori già estratti da OCR/PDF

    print(f"[LLM] CHECKPOINT 3: session_key={session_key}, page={page_number}, ocr_values={len(ocr_values)}")

    if not session_key:
        print("[LLM] ERRORE: Session key mancante")
        return jsonify({'error': 'Session key mancante'}), 400

    # Costruisci percorso immagine
    image_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{session_key}_page{page_number}.png")
    print(f"[LLM] CHECKPOINT 4: Percorso immagine: {image_path}")
    print(f"[LLM] CHECKPOINT 5: File esiste: {os.path.exists(image_path)}")

    if not os.path.exists(image_path):
        print(f"[LLM] ERRORE: Immagine non trovata: {image_path}")
        return jsonify({'error': 'Immagine non trovata. Esegui prima l\'OCR'}), 404

    def generate():
        try:
            print("[LLM] CHECKPOINT 6: Inizio generate()")
            # Import lazy del modulo LLM (solo quando necessario)
            print("[LLM] CHECKPOINT 7: Import llm_analysis...")
            import llm_analysis
            print("[LLM] CHECKPOINT 8: Import llm_analysis completato")

            # Step 1: Classificazione CNN
            print("LLM: Inizio classificazione CNN")
            yield f"data: {json.dumps({'status': 'classifying', 'progress': 0.1, 'message': 'Classificazione del disegno con CNN...'})}\n\n"

            predicted_class = llm_analysis.classify_drawing(image_path)

            print(f"LLM: Classe predetta: {predicted_class}")
            yield f"data: {json.dumps({'status': 'classification_complete', 'progress': 0.3, 'message': f'Classificazione completata: {predicted_class}', 'predictedClass': predicted_class})}\n\n"

            # Step 2: Analisi con LLM
            print("LLM: Inizio analisi con Qwen VL")
            print(f"LLM: Valori OCR passati al prompt: {len(ocr_values)} valori")
            yield f"data: {json.dumps({'status': 'analyzing', 'progress': 0.4, 'message': 'Analisi del disegno con Qwen VL...'})}\n\n"

            llm_response = llm_analysis.analyze_with_llm(image_path, predicted_class, ocr_values)

            print(f"LLM: Risposta ricevuta: {llm_response}")
            yield f"data: {json.dumps({'status': 'analysis_complete', 'progress': 0.7, 'message': 'Analisi completata', 'llmResponse': llm_response})}\n\n"

            # Step 3: Parse valori LLM
            print("LLM: Parsing valori dalla risposta")
            llm_values = llm_analysis.parse_llm_response(llm_response, predicted_class)

            print(f"LLM: Valori estratti: {llm_values}")
            yield f"data: {json.dumps({'status': 'parsing_complete', 'progress': 0.8, 'message': 'Valori estratti dalla risposta LLM'})}\n\n"

            # Step 4: Confronto con valori OCR
            print("LLM: Confronto con valori OCR/PDF")
            yield f"data: {json.dumps({'status': 'comparing', 'progress': 0.9, 'message': 'Confronto con valori OCR/PDF...'})}\n\n"

            matches, missing = llm_analysis.match_llm_to_ocr(llm_values, ocr_values)

            print(f"LLM: Match trovati: {matches}")
            print(f"LLM: Valori mancanti: {missing}")

            # Risultato finale
            result = {
                'status': 'complete',
                'progress': 1.0,
                'predictedClass': predicted_class,
                'llmResponse': llm_response,
                'llmValues': llm_values,
                'ocrValues': ocr_values,
                'matches': matches,
                'missing': missing,
                'matchCount': len(matches),
                'totalLlmValues': len(llm_values),
                'matchPercentage': round((len(matches) / len(llm_values) * 100) if llm_values else 0, 1)
            }

            print("LLM: Analisi completata con successo")
            yield f"data: {json.dumps(result)}\n\n"

        except Exception as e:
            print(f"LLM ERRORE: {str(e)}")
            import traceback
            traceback.print_exc()
            yield f"data: {json.dumps({'status': 'error', 'message': str(e)})}\n\n"

    return Response(generate(), mimetype='text/event-stream')

if __name__ == '__main__':
    print("\n=================================")
    print("   OCR App avviata con successo!")
    print("=================================")
    print("\nApri il browser su: http://localhost:3000")
    print("\nPremi Ctrl+C per fermare il server\n")
    app.run(host='0.0.0.0', port=3000, debug=False, threaded=True)
