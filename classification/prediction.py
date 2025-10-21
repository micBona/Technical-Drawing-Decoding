import torch
import torch.nn as nn
from torchvision import models, transforms, datasets
from PIL import Image
#from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
#import seaborn as sns
import numpy as np

# === CONFIGURAZIONE ===
MODEL_PATH = "classification/classificatore_disegni.pth"   # modello salvato dopo il training
DATASET_DIR = "classification/dataset/train"               # serve per recuperare le classi
IMG_PATH = "testing/test2.png"              # immagine da testare
IMG_SIZE = 224                              # stessa dimensione usata in training

def class_prediction(img_path):
    # === 1. TRASFORMAZIONI ===
    transform = transforms.Compose([
        transforms.Grayscale(num_output_channels=3),  # se disegni in bianco/nero
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor()
    ])

    # === 2. RICAVA LE CLASSI DAL DATASET ===
    dataset = datasets.ImageFolder(DATASET_DIR, transform=transform)
    class_names = dataset.classes
    num_classes = len(class_names)

    # === 3. RICREA IL MODELLO ===
    model = models.resnet18(pretrained=False)
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    model.load_state_dict(torch.load(MODEL_PATH, map_location=torch.device('cpu')))
    model.eval()

    # === 4. PREPARA L’IMMAGINE ===
    img = Image.open(img_path).convert("RGB")
    img_t = transform(img).unsqueeze(0)  # aggiunge dimensione batch (1, C, H, W)

    # === 5. PREDIZIONE ===
    with torch.no_grad():
        output = model(img_t)
        pred_idx = output.argmax(dim=1).item()
        pred_class = class_names[pred_idx]

    print(f"📘 Classe predetta: {pred_class}")
    return(pred_class)


    
