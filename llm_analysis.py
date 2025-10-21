"""
Modulo per l'analisi LLM dei disegni tecnici
Integra classificazione CNN e analisi con Qwen VL
"""

import torch
import torch.nn as nn
from torchvision import models, transforms, datasets
from PIL import Image
from openai import OpenAI
import base64
import re
import os
import logging

logger = logging.getLogger(__name__)

# Configurazione percorsi
MODEL_PATH = "classification/classificatore_disegni.pth"
DATASET_DIR = "classification/dataset/train"
IMG_SIZE = 224

# Configurazione Novita AI
NOVITA_API_KEY = "sk_ErgzFq0QbB0jl1JPsipYO-wK2XnJqw9lcC59laKa2uE"
NOVITA_BASE_URL = "https://api.novita.ai/v3/openai"


def classify_drawing(img_path):
    """
    Classifica il disegno tecnico usando la CNN

    Args:
        img_path: percorso dell'immagine da classificare

    Returns:
        str: classe predetta ("classe 1" o "classe 2")
    """
    try:
        logger.info(f"Classificazione CNN per: {img_path}")

        # Trasformazioni immagine
        transform = transforms.Compose([
            transforms.Grayscale(num_output_channels=3),
            transforms.Resize((IMG_SIZE, IMG_SIZE)),
            transforms.ToTensor()
        ])

        # Carica classi dal dataset
        dataset = datasets.ImageFolder(DATASET_DIR, transform=transform)
        class_names = dataset.classes
        num_classes = len(class_names)

        # Carica modello
        model = models.resnet18(pretrained=False)
        model.fc = nn.Linear(model.fc.in_features, num_classes)
        model.load_state_dict(torch.load(MODEL_PATH, map_location=torch.device('cpu'), weights_only=True))
        model.eval()

        # Prepara immagine
        img = Image.open(img_path).convert("RGB")
        img_t = transform(img).unsqueeze(0)

        # Predizione
        with torch.no_grad():
            output = model(img_t)
            pred_idx = output.argmax(dim=1).item()
            pred_class = class_names[pred_idx]

        logger.info(f"Classe predetta: {pred_class}")
        return pred_class

    except Exception as e:
        logger.error(f"Errore nella classificazione CNN: {str(e)}")
        raise


def analyze_with_llm(img_path, predicted_class, ocr_values=None):
    """
    Analizza il disegno con Qwen VL tramite Novita AI

    Args:
        img_path: percorso dell'immagine
        predicted_class: classe predetta dalla CNN
        ocr_values: lista di valori estratti da OCR/PDF (opzionale)

    Returns:
        str: risposta del modello LLM
    """
    try:
        logger.info(f"Analisi LLM per classe: {predicted_class}")

        # Prepara la lista dei valori OCR come stringa
        ocr_values_str = ""
        if ocr_values and len(ocr_values) > 0:
            ocr_values_str = ", ".join(str(v) for v in ocr_values)
            logger.info(f"Valori OCR di riferimento: {ocr_values_str}")

        # Inizializza client Novita
        client = OpenAI(
            base_url=NOVITA_BASE_URL,
            api_key=NOVITA_API_KEY
        )

        # Codifica immagine in base64
        with open(img_path, "rb") as f:
            image_base64 = base64.b64encode(f.read()).decode("utf-8")

        # Seleziona prompt in base alla classe
        if predicted_class == "classe 2":
            prompt = (
                "From the given technical drawing extract all the horizontal diameter values. "
                "Then, based on the list that you have created, select the maximum value. "
                "After that, tell me also which is the maximum vertical height."
            )
            if ocr_values_str:
                prompt += f"\n\nIMPORTANT: Base your search ONLY on these values found by OCR/PDF reader: {ocr_values_str}"
        elif predicted_class == "classe1":  # classe 1
            prompt = (
                "Estrai le seguenti misure esterne massime dai tre quadranti principali del disegno tecnico:"
                "Dal quadrante in alto a sinistra: la lunghezza orizzontale esterna massima del componente completo, escludendo dettagli interni o fessure, ma considerando l’ingombro complessivo."
                "Dal quadrante in basso a sinistra: la lunghezza orizzontale esterna massima del profilo o della vista in pianta, misurata tra i punti più esterni del contorno esterno."
                "Dal quadrante in alto a destra: l’altezza verticale esterna massima del componente, misurata tra i punti più alti e più bassi del profilo esterno."
                "Rispondi soltanto con i tre valori numerici, senza simboli, unità o testo aggiuntivo, nel formato: Valore 1 x Valore 2 x Valore 3."
                "Rispondi soltanto riportando i valori nella seguente forma: Valore 1 x Valore 2 x Valore 3. "
                "Tali valori devono essere solo 3 e (massimo nel quadrante in alto a sinistra, massimo nel quadrante in alto a destra e massimo nel quadrante in basso a sinistra)"
                "numerici senza caratteri spuri come * o ()"
                "Osserva bene le dimensioni e non ti confondere se una misura appartiene ad un quadrante o ad un altro."
            )
            if ocr_values_str:
                prompt += f"\n\nIMPORTANTE: Basa la tua ricerca SOLO su questi valori trovati da OCR/PDF: {ocr_values_str}"
        else:
            prompt = (
                "Analizza il quadrante in alto a destra del disegno tecnico. "
                "Estrai tutte le dimensioni verticali esplicitamente, incluse quelle parziali, "
                "di riferimento o posizionali, anche se non sono indicate con una linea di quota completa. "
                "Ignora le dimensioni orizzontali o relative ad altri quadranti. "
                "Se una dimensione è annotata con un asterisco (*), segnala esplicitamente questa annotazione "
                "insieme al valore. Elenca tutti i valori trovati. "
                "Infine, identifica il valore massimo tra quelli estratti. "
                "Fai molta attenzione e verifica più volte la correttezza di un valore con quelli limitrofi "
                "perché potresti confondere il valore 1 con (. "
                "Annotati il valore che hai trovato e ripuliscilo da eventuali caratteri spuri "
                "in modo tale da ottenere solo il valore numerico. "
                "Dopo di che concentrati sul quadrante in alto a sinistra ed estrai il diametro maggiore. "
                "Infine, nel quadrante in basso a sinistra seleziona la lunghezza massima. "
                "Rispondi soltanto riportando i valori nella seguente forma: Valore 1 x Valore 2 x Valore 3. "
                "Tali valori devono essere solo 3 e (massimo nel quadrante in alto a sinistra, massimo nel quadrante in alto a destra e massimo nel quadrante in basso a sinistra)"
                "numerici senza caratteri spuri come * o ()"
            )
            if ocr_values_str:
                prompt += f"\n\nIMPORTANTE: Basa la tua ricerca SOLO su questi valori trovati da OCR/PDF: {ocr_values_str}"
           

        # Crea messaggio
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
                        "text": prompt
                    }
                ]
            }
        ]

        # Chiamata al modello
        logger.info("Chiamata a Qwen3-VL...")
        response = client.chat.completions.create(
            model="qwen/qwen3-vl-235b-a22b-instruct",
            #model = "qwen/qwen2.5-vl-72b-instruct",
            messages=messages,
            max_tokens=16384,
            temperature=0.6
        )

        result = response.choices[0].message.content
        logger.info(f"Risposta LLM: {result}")
        return result

    except Exception as e:
        logger.error(f"Errore nell'analisi LLM: {str(e)}")
        raise


def normalize_value(val):
    """Rimuove simboli e converte a float se possibile."""
    val = str(val).replace(",", ".").strip()
    val = re.sub(r"[^\d.]", "", val)  # rimuove simboli tipo Ø, mm, etc.
    try:
        return float(val)
    except ValueError:
        return None


def match_llm_to_ocr(llm_values, ocr_values, tol=0.1):
    """
    Confronta i valori LLM con quelli estratti da OCR/PDF

    Args:
        llm_values: lista di valori trovati dall'LLM
        ocr_values: lista di valori trovati da OCR/PDF
        tol: tolleranza per il confronto numerico

    Returns:
        tuple: (matches, missing) - valori trovati e valori mancanti
    """
    matches = []
    missing = []

    # Normalizza valori OCR
    ocr_norm = [normalize_value(v) for v in ocr_values]

    for val in llm_values:
        v_norm = normalize_value(val)
        if v_norm is None:
            missing.append(val)
            continue

        # Verifica corrispondenza numerica entro tolleranza
        found = any(abs(v_norm - ref) <= tol for ref in ocr_norm if ref is not None)
        if found:
            matches.append(val)
        else:
            missing.append(val)

    return matches, missing


def parse_llm_response(llm_response, predicted_class):
    """
    Estrae i valori dalla risposta LLM

    Args:
        llm_response: risposta testuale del modello LLM
        predicted_class: classe predetta

    Returns:
        list: lista di valori estratti
    """
    # Per classe 1, i valori sono separati da 'x'
    # Per classe 2, potrebbe essere diverso - adattiamo il parsing

    # Prova prima a separare per 'x' o 'X'
    values = re.split(r"\s*[xX]\s*", llm_response.strip())

    # Pulisci i valori
    cleaned_values = []
    for v in values:
        # Estrai solo numeri con eventuali decimali
        match = re.search(r'\d+\.?\d*', v)
        if match:
            cleaned_values.append(match.group())

    return cleaned_values
