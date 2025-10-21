import dashscope
import os
import requests
from openai import OpenAI
import base64
import fitz
from classification.prediction import class_prediction
import argparse
import logging
from PyPDF2 import PdfReader
import sys
import re

logger = logging.getLogger(__name__)
"""
doc = fitz.open("./images/2-DISEGNI.pdf")
page = doc[0]
images = page.get_images(full=True)

# Estrai la prima immagine in bytes
xref = images[0][0]
base_image = doc.extract_image(xref)
image_bytes = base_image["image"]
image_base64_new = base64.b64encode(image_bytes).decode('utf-8')
doc.close()

img_path = "images/test4.png"
"""
def extract_page_as_image(pdf_path, page_number=1, dpi=200):
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"File non trovato: {pdf_path}")
    doc = fitz.open(pdf_path)
    if page_number >= len(doc):
        raise IndexError(f"Il PDF ha solo {len(doc)} pagine. Richiesta pagina {page_number+1}.")
    page = doc.load_page(page_number)
    zoom = dpi / 72
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
    img_path = os.path.splitext(pdf_path)[0] + f"_page{page_number+1}.jpg"
    pix.save(img_path)
    doc.close()
    logger.info("Pagina %d estratta come immagine: %s", page_number+1, img_path)
    return img_path

def extract_data_from_pdf(pdf_path, page_number=1):
    reader = PdfReader(pdf_path)
    index_page = 0
    data_list_number = []
    for page in reader.pages:
        if index_page == page_number:
            data = page.extract_text()
            data_list = data.split()
            data_list_number = [elem for elem in data_list if re.search(r'\d',elem)]
            print("LISTA DATI IMMAGINE ORIGINALE")
            print(data_list_number)
        index_page = index_page + 1
    return data_list_number
    
def initialization():
    # Inizializza il client Novita AI (OpenAI compatibile)
    client = OpenAI(
        base_url="https://api.novita.ai/v3/openai",  # URL specifico di Novita
        api_key="sk_ErgzFq0QbB0jl1JPsipYO-wK2XnJqw9lcC59laKa2uE"
    )
    
    return client

def upload_img(img_path):
    # Codifica l'immagine in base64
    with open(img_path, "rb") as f:
        image_base64 = base64.b64encode(f.read()).decode("utf-8")
    
    return image_base64
        
def prediction(img_path):
    classe_predetta = class_prediction(img_path)

def llm_processing(classe_predetta, client, image_base64):
    if classe_predetta == "classe 2":
    # Crea il messaggio multimodale
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    },
                    {
                        "type": "text",
                        "text": "From the given technical drawing extract all the horizontal diameter values. Then, based on the list that you have created, select the maximum value. After that, tell me also hich is the maximum vertical height." #Then, tell me which is the maximum vertical height. DON'T DO ANY MATH OPERATION, PERFORM YOUR SELECTION ONLY ON THE WRITTEN VALUES.Finally, write the selected maximum lenght and height in this way: Maximum Lenght: value you found, Maximum Height: the value you found"
                     }
                ]
            }
        ]
        
    else:
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}"
                        }
                    },
                    {
                        "type": "text",
                        #"text": "In the given drawing there are 3 sections (top-left, top-right and bottom-left). In the top-left drawing tell me which is the maximum internal diameter, in the drawing in the top-right tell me which is the maximum vertical height and finally in the bottom-left drawing tell me which is the maximum horizontal lenght. Be careful and do not overlap the sections."
                        "text": "Analizza il quadrante in alto a destra del disegno tecnico. Estrai tutte le dimensioni verticali esplicitamente, incluse quelle parziali, di riferimento o posizionali, anche se non sono indicate con una linea di quota completa. Ignora le dimensioni orizzontali o relative ad altri quadranti. Se una dimensione è annotata con un asterisco (), segnala esplicitamente questa annotazione insieme al valore. Elenca tutti i valori trovati. Infine, identifica il valore massimo tra quelli estratti. Fai molta attenzione e verifica più volte la correttezza di un valore con quelli limitrofi perché potresti confondere il valore 1 con (. Annotati il valore che hai trovato e ripuliscilo da eventuali caratteri spuri in modo tale da ottenere solo il valore numerico. Dopo di che concentrati sul quadrante in alto a sinistra ed estrai il diametro maggiore. Infine, nel quadrante in basso a sinistra seleziona la lunghezza massima. Rispondi soltanto riportando i valori nella seguente forma: Valore 1 x Valore 2 x Valore 3. Tali valori devono essere solo numerici senza caratteri spuri com * o ()"
                     }
                ]
            }
        ]

    # Chiamata al modello Qwen2.5-VL su Novita
    response = client.chat.completions.create(
    #    model="qwen/qwen2.5-vl-72b-instruct",
        model="qwen/qwen3-vl-235b-a22b-instruct",
        messages=messages,
        max_tokens=16384,
        temperature=0.7
    )

    print(response.choices[0].message.content)
    return response.choices[0].message.content

def normalize_value(val):
    """Rimuove simboli e converte a float se possibile."""
    val = str(val).replace(",", ".").strip()
    val = re.sub(r"[^\d.]", "", val)  # rimuove simboli tipo Ø, mm, etc.
    try:
        return float(val)
    except ValueError:
        return None

def match_llm_to_pdf(llm_values, extracted_data, tol=0.1):
    """
    Confronta i valori LLM con quelli del PDF.
    Ritorna (matches, missing) come tuple di liste.
    """
    matches = []
    missing = []

    extracted_norm = [normalize_value(v) for v in extracted_data]

    for val in llm_values:
        v_norm = normalize_value(val)
        if v_norm is None:
            missing.append(val)
            continue

        # verifica se esiste corrispondenza numerica entro la tolleranza
        found = any(abs(v_norm - ref) <= tol for ref in extracted_norm if ref is not None)
        if found:
            matches.append(val)
        else:
            missing.append(val)

    return matches, missing

def main():
    parser = argparse.ArgumentParser(description="OCR per disegni meccanici")
    parser.add_argument("file_pdf", help="Percorso del file pdf da analizzare")
    args = parser.parse_args()
    pdf_path = args.file_pdf
    try:
        client = initialization()
        img_path = extract_page_as_image(pdf_path)
        extracted_data = extract_data_from_pdf(pdf_path)
        image_base64 = upload_img(img_path)
        classe_predetta = prediction(img_path)
        llm_result = llm_processing(classe_predetta, client, image_base64)
        values = re.split(r"\s*[xX]\s*", llm_result.strip())
        print(values)
        matches, missing = match_llm_to_pdf(values,extracted_data)
        
        print("\n----- CONFRONTO VALORI -----")
        print(f"LLM values: {values}")
        print(f"PDF values: {extracted_data}")
        print(f"✅ Match trovati: {matches}")
        if missing:
            print(f"⚠️ Valori non trovati nel PDF: {missing}")
        else:
            print("🎯 Tutti i valori trovano corrispondenza nel PDF.")
            
    except Exception as e:
        logger.error("Falimento esecuzione: %s", e)
        sys.exit(1)
    
if __name__ == "__main__":
    main()