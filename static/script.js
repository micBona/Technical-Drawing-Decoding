let currentImage = null;
let originalImageSrc = null;
let processedImageSrc = null;
let ocrWords = [];
let ocrImageWidth = 0;
let ocrImageHeight = 0;
let allValues = [];

// Variabili per gestione PDF
let isPdfFile = false;
let pdfSessionKey = null;
let pdfCurrentPage = 1;
let pdfTotalPages = 1;

// Elementi DOM
const imageInput = document.getElementById('imageInput');
const previewImage = document.getElementById('previewImage');
const imageContainer = document.getElementById('imageContainer');
const highlightCanvas = document.getElementById('highlightCanvas');
const placeholder = document.querySelector('.placeholder');
const ocrButton = document.getElementById('ocrButton');
const llmButton = document.getElementById('llmButton');
const previewBtn = document.getElementById('previewBtn');
const progressSection = document.getElementById('progressSection');
const progressFill = document.getElementById('progressFill');
const progressText = document.getElementById('progressText');
const imageToggle = document.getElementById('imageToggle');
const valuesListContainer = document.getElementById('valuesListContainer');
const verticalValuesList = document.getElementById('verticalValuesList');
const totalValues = document.getElementById('totalValues');
const confidence = document.getElementById('confidence');
const llmResultsContainer = document.getElementById('llmResultsContainer');
const llmResultsContent = document.getElementById('llmResultsContent');
const closeLlmResults = document.getElementById('closeLlmResults');

// Elementi navigazione PDF
const pdfNavigation = document.getElementById('pdfNavigation');
const pdfPageInfo = document.getElementById('pdfPageInfo');
const pdfPageInput = document.getElementById('pdfPageInput');
const prevPageBtn = document.getElementById('prevPageBtn');
const nextPageBtn = document.getElementById('nextPageBtn');

// Elementi barra caricamento upload
const uploadProgress = document.getElementById('uploadProgress');
const uploadProgressFill = document.getElementById('uploadProgressFill');
const uploadProgressText = document.getElementById('uploadProgressText');

// Controlli preprocessing
const enhanceCheck = document.getElementById('enhanceCheck');
const denoiseCheck = document.getElementById('denoiseCheck');
const sharpenCheck = document.getElementById('sharpenCheck');
const thresholdCheck = document.getElementById('thresholdCheck');
const contrastSlider = document.getElementById('contrastSlider');
const contrastValue = document.getElementById('contrastValue');
const thresholdSlider = document.getElementById('thresholdSlider');
const thresholdValue = document.getElementById('thresholdValue');

// Update slider values
contrastSlider.addEventListener('input', function() {
    contrastValue.textContent = this.value;
});

thresholdSlider.addEventListener('input', function() {
    thresholdValue.textContent = this.value;
});

// Gestione caricamento immagine
imageInput.addEventListener('change', async function(e) {
    const file = e.target.files[0];
    if (file) {
        currentImage = file;

        // Controlla se è un PDF
        if (file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')) {
            // Gestione PDF
            await handlePdfUpload(file);
        } else {
            // Gestione immagine normale
            isPdfFile = false;
            pdfNavigation.style.display = 'none';

            // Mostra barra di caricamento
            uploadProgress.style.display = 'block';
            uploadProgressFill.style.width = '0%';
            uploadProgressText.textContent = 'Caricamento immagine...';

            const reader = new FileReader();

            // Simula progresso per immagini
            let progress = 0;
            const progressInterval = setInterval(() => {
                progress += 10;
                if (progress <= 90) {
                    uploadProgressFill.style.width = progress + '%';
                }
            }, 50);

            reader.onload = function(event) {
                clearInterval(progressInterval);
                uploadProgressFill.style.width = '100%';
                uploadProgressText.textContent = 'Completato!';

                originalImageSrc = event.target.result;
                previewImage.src = originalImageSrc;
                imageContainer.style.display = 'block';
                placeholder.style.display = 'none';
                ocrButton.disabled = false;
                previewBtn.disabled = false;
                imageToggle.style.display = 'none';
                processedImageSrc = null;

                // Reset risultati precedenti
                valuesListContainer.style.display = 'none';
                allValues = [];
                ocrWords = [];

                // Reset zoom e pan
                zoomLevel = 1;
                panX = 0;
                panY = 0;
                applyTransform();

                // Nascondi barra di caricamento dopo 1 secondo
                setTimeout(() => {
                    uploadProgress.style.display = 'none';
                }, 1000);
            };

            reader.onerror = function() {
                clearInterval(progressInterval);
                uploadProgress.style.display = 'none';
                alert('Errore nel caricamento dell\'immagine');
            };

            reader.readAsDataURL(file);
        }
    }
});

// Anteprima preprocessing
previewBtn.addEventListener('click', async function() {
    if (!currentImage) return;

    previewBtn.disabled = true;
    previewBtn.textContent = 'Elaborazione...';

    const formData = new FormData();
    formData.append('image', currentImage);
    formData.append('enhance', enhanceCheck.checked);
    formData.append('denoise', denoiseCheck.checked);
    formData.append('sharpen', sharpenCheck.checked);
    formData.append('threshold', thresholdCheck.checked);
    formData.append('contrast', contrastSlider.value);
    formData.append('thresholdValue', thresholdSlider.value);

    // Aggiungi parametri PDF se necessario
    if (isPdfFile) {
        formData.append('sessionKey', pdfSessionKey);
        formData.append('pdfPage', pdfCurrentPage);
    }

    try {
        const response = await fetch('/api/preview-preprocessing', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error('Errore nella preview');
        }

        const data = await response.json();
        processedImageSrc = data.image;
        previewImage.src = processedImageSrc;
        imageToggle.style.display = 'flex';

        // Reset toggle buttons
        document.querySelectorAll('.toggle-btn').forEach(btn => {
            btn.classList.remove('active');
            if (btn.dataset.view === 'processed') {
                btn.classList.add('active');
            }
        });
    } catch (error) {
        console.error('Errore:', error);
        alert('Errore nella preview del preprocessing');
    } finally {
        previewBtn.disabled = false;
        previewBtn.textContent = 'Anteprima Ottimizzazione';
    }
});

// Toggle tra immagine originale e processata
imageToggle.addEventListener('click', function(e) {
    if (e.target.classList.contains('toggle-btn')) {
        document.querySelectorAll('.toggle-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        e.target.classList.add('active');

        if (e.target.dataset.view === 'original') {
            previewImage.src = originalImageSrc;
        } else {
            previewImage.src = processedImageSrc;
        }

        // Reset zoom e pan quando si cambia immagine
        zoomLevel = 1;
        panX = 0;
        panY = 0;
        applyTransform();
    }
});

// Funzione per ottenere i parametri di preprocessing
function getPreprocessingParams() {
    return {
        enhance: enhanceCheck.checked,
        denoise: denoiseCheck.checked,
        sharpen: sharpenCheck.checked,
        threshold: thresholdCheck.checked,
        contrast: contrastSlider.value,
        thresholdValue: thresholdSlider.value
    };
}

// Funzione per trovare la parola corrispondente al valore
function findWordBbox(value) {
    const searchValue = value.toString();

    // Strategia 1: Match esatto del testo completo
    for (let word of ocrWords) {
        if (word.text === searchValue) {
            return word.bbox;
        }
    }

    // Strategia 2: Estrai solo numeri e cerca match
    const numericValue = searchValue.replace(/[^0-9.,]/g, '');
    if (numericValue) {
        for (let word of ocrWords) {
            const wordNumeric = word.text.replace(/[^0-9.,]/g, '');
            if (wordNumeric === numericValue) {
                return word.bbox;
            }
        }

        // Strategia 3: Match parziale (contiene)
        for (let word of ocrWords) {
            const wordNumeric = word.text.replace(/[^0-9.,]/g, '');
            if (wordNumeric && (wordNumeric.includes(numericValue) || numericValue.includes(wordNumeric))) {
                return word.bbox;
            }
        }
    }

    // Strategia 4: Match fuzzy - cerca parole vicine
    const tokens = searchValue.split(/[\s°ØøΦφ±]+/).filter(t => t.length > 0);
    for (let token of tokens) {
        const cleanToken = token.replace(/[^0-9.,]/g, '');
        if (cleanToken.length >= 1) {
            for (let word of ocrWords) {
                const cleanWord = word.text.replace(/[^0-9.,]/g, '');
                if (cleanWord === cleanToken) {
                    return word.bbox;
                }
            }
        }
    }

    // Strategia 5: Cerca simboli speciali vicini a numeri
    if (searchValue.includes('Ø') || searchValue.includes('ø')) {
        const diameter = searchValue.replace(/[Øø\s]/g, '');
        // Cerca il numero vicino al simbolo Ø
        for (let i = 0; i < ocrWords.length; i++) {
            const word = ocrWords[i];
            if (word.text.includes('Ø') || word.text.includes('ø') || word.text.includes('O') || word.text.includes('0')) {
                // Controlla parola successiva per il numero
                if (i + 1 < ocrWords.length) {
                    const nextWord = ocrWords[i + 1];
                    if (nextWord.text.includes(diameter)) {
                        return nextWord.bbox;
                    }
                }
                // Controlla se il numero è nella stessa parola
                const numInWord = word.text.replace(/[^0-9.,]/g, '');
                if (numInWord === diameter) {
                    return word.bbox;
                }
            }
        }
    }

    // Strategia 6: Match con tolleranza per caratteri simili
    const similarChars = {
        'O': '0',
        '0': 'O',
        'l': '1',
        'I': '1',
        '|': '1'
    };

    for (let word of ocrWords) {
        let wordText = word.text;
        let searchText = searchValue;

        // Sostituisci caratteri simili
        for (let [from, to] of Object.entries(similarChars)) {
            wordText = wordText.replace(new RegExp(from, 'g'), to);
            searchText = searchText.replace(new RegExp(from, 'g'), to);
        }

        if (wordText.includes(searchText) || searchText.includes(wordText)) {
            return word.bbox;
        }
    }

    return null;
}

// Funzione per evidenziare un valore sull'immagine
function highlightValue(value) {
    const canvas = highlightCanvas;
    const ctx = canvas.getContext('2d');
    const img = previewImage;

    // Imposta dimensioni canvas
    canvas.width = img.offsetWidth;
    canvas.height = img.offsetHeight;

    // Pulisci canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!value) return;

    const bbox = findWordBbox(value);
    if (!bbox) {
        console.log(`Nessun bbox trovato per il valore: "${value}"`);
        return;
    }

    // Verifica che il bbox non sia fittizio (0,0,0,0)
    if (bbox.x0 === 0 && bbox.y0 === 0 && bbox.x1 === 0 && bbox.y1 === 0) {
        console.log(`Bbox fittizio per il valore: "${value}" - impossibile evidenziare`);
        return;
    }

    // Calcola il fattore di scala
    const scaleX = img.offsetWidth / ocrImageWidth;
    const scaleY = img.offsetHeight / ocrImageHeight;

    // Disegna il rettangolo di evidenziazione
    const x = bbox.x0 * scaleX;
    const y = bbox.y0 * scaleY;
    const width = (bbox.x1 - bbox.x0) * scaleX;
    const height = (bbox.y1 - bbox.y0) * scaleY;

    console.log(`Evidenziazione bbox: (${bbox.x0}, ${bbox.y0}) -> (${bbox.x1}, ${bbox.y1}), scala: ${scaleX.toFixed(2)}x${scaleY.toFixed(2)}`);

    // Rettangolino verde piccolo e visibile
    ctx.strokeStyle = '#10b981';
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, width, height);

    // Sfondo verde molto leggero
    ctx.fillStyle = 'rgba(16, 185, 129, 0.15)';
    ctx.fillRect(x, y, width, height);

    // Aggiungi un piccolo indicatore verde brillante nell'angolo
    const indicatorSize = Math.min(8, width / 3, height / 3);
    ctx.fillStyle = '#10b981';
    ctx.fillRect(x - 1, y - 1, indicatorSize, indicatorSize);
}

// Funzione per mostrare notifica per valori PDF (senza coordinate)
function showPdfValueNotification(value) {
    // Rimuovi notifiche precedenti
    const existingNotification = document.getElementById('pdf-value-notification');
    if (existingNotification) {
        existingNotification.remove();
    }

    // Crea notifica
    const notification = document.createElement('div');
    notification.id = 'pdf-value-notification';
    notification.style.cssText = `
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%);
        color: white;
        padding: 20px 30px;
        border-radius: 12px;
        box-shadow: 0 8px 16px rgba(0,0,0,0.3);
        z-index: 10000;
        font-size: 1.2em;
        font-weight: 600;
        text-align: center;
        animation: fadeInScale 0.3s ease-out;
    `;

    notification.innerHTML = `
        <div style="margin-bottom: 10px; font-size: 2em;">📄</div>
        <div>Valore selezionato: <span style="font-size: 1.3em; font-weight: 700;">${value}</span></div>
        <div style="margin-top: 8px; font-size: 0.85em; opacity: 0.9;">Estratto direttamente dal PDF (senza coordinate)</div>
    `;

    // Aggiungi stile animazione se non esiste
    if (!document.getElementById('pdf-notification-style')) {
        const style = document.createElement('style');
        style.id = 'pdf-notification-style';
        style.textContent = `
            @keyframes fadeInScale {
                from {
                    opacity: 0;
                    transform: translate(-50%, -50%) scale(0.8);
                }
                to {
                    opacity: 1;
                    transform: translate(-50%, -50%) scale(1);
                }
            }
            @keyframes fadeOut {
                from {
                    opacity: 1;
                    transform: translate(-50%, -50%) scale(1);
                }
                to {
                    opacity: 0;
                    transform: translate(-50%, -50%) scale(0.8);
                }
            }
        `;
        document.head.appendChild(style);
    }

    document.body.appendChild(notification);

    // Rimuovi dopo 2.5 secondi con animazione
    setTimeout(() => {
        notification.style.animation = 'fadeOut 0.3s ease-out';
        setTimeout(() => {
            notification.remove();
        }, 300);
    }, 2500);
}

// Funzione per creare un elemento valore
function createValueElement(value, type, confidence) {
    const div = document.createElement('div');
    div.className = 'value-item';
    div.dataset.value = value;
    div.dataset.type = type;

    const leftSection = document.createElement('div');
    leftSection.className = 'value-left';

    const valueText = document.createElement('span');
    valueText.className = 'value-text';
    valueText.textContent = value;

    const confText = document.createElement('span');
    confText.className = 'confidence-badge';
    confText.textContent = `${confidence}%`;

    // Colora il badge in base alla confidenza
    if (confidence >= 80) {
        confText.classList.add('conf-high');
    } else if (confidence >= 50) {
        confText.classList.add('conf-medium');
    } else {
        confText.classList.add('conf-low');
    }

    leftSection.appendChild(valueText);
    leftSection.appendChild(confText);

    const valueType = document.createElement('span');
    valueType.className = `value-type ${type}`;
    valueType.textContent = type;

    div.appendChild(leftSection);
    div.appendChild(valueType);

    // Gestione click per evidenziazione
    div.addEventListener('click', function() {
        // Rimuovi selezione precedente
        document.querySelectorAll('.value-item').forEach(item => {
            item.classList.remove('selected');
        });

        // Aggiungi selezione corrente
        this.classList.add('selected');

        // Evidenzia sull'immagine
        highlightValue(value);
    });

    return div;
}

// Funzione per ottenere confidenza per un valore
function getConfidenceForValue(value) {
    const bbox = findWordBbox(value);
    if (!bbox) return 0;

    // Trova la parola corrispondente
    for (let word of ocrWords) {
        if (word.bbox.x0 === bbox.x0 && word.bbox.y0 === bbox.y0) {
            return word.confidence;
        }
    }
    return 0;
}

// Funzione per visualizzare valori separati per rotazione
function displayValuesByRotation(valuesByRotation) {
    verticalValuesList.innerHTML = '';
    let totalCount = 0;

    // Per ogni rotazione (0, 90, 180, 270)
    [0, 90, 180, 270].forEach(angle => {
        const values = valuesByRotation[angle] || [];

        if (values.length > 0) {
            // Crea intestazione per la rotazione
            const header = document.createElement('div');
            header.style.cssText = 'background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 12px 15px; margin: 10px 0 5px 0; border-radius: 8px; font-weight: 600; font-size: 1.05em;';
            header.textContent = `Rotazione ${angle}° - ${values.length} valori trovati`;
            verticalValuesList.appendChild(header);

            // Filtra solo valori numerici e ordina per confidenza
            const numericValues = values.filter(v => /\d/.test(v.text));
            numericValues.sort((a, b) => (b.confidence || 0) - (a.confidence || 0));

            // Crea elementi per ogni valore
            numericValues.forEach(item => {
                const element = createValueElement(item.text, 'number', item.confidence || 0);
                verticalValuesList.appendChild(element);
            });

            totalCount += numericValues.length;
        }
    });

    totalValues.textContent = totalCount;
}

// Funzione per visualizzare lista unificata di tutti i valori numerici
function displayUnifiedNumericList(unifiedList) {
    // FILTRA valori con confidenza < 10%
    const filteredList = unifiedList.filter(item => item.confidence >= 10);

    console.log(`Filtro confidenza: ${unifiedList.length} valori totali, ${filteredList.length} con confidenza >= 10%`);

    // Salva valori FILTRATI in allValues per l'analisi LLM
    allValues = filteredList.map(item => ({
        value: item.value,
        type: 'number',
        confidence: item.confidence,
        source: item.source
    }));

    // AGGIORNA IL CONTATORE TOTALE VALORI (con valori filtrati)
    totalValues.textContent = filteredList.length;

    // Crea intestazione speciale per lista unificata
    const unifiedHeader = document.createElement('div');
    unifiedHeader.style.cssText = 'background: linear-gradient(135deg, #f59e0b 0%, #ef4444 100%); color: white; padding: 15px; margin: 20px 0 10px 0; border-radius: 10px; font-weight: 700; font-size: 1.15em; text-align: center; box-shadow: 0 4px 6px rgba(0,0,0,0.1);';
    unifiedHeader.textContent = `📋 LISTA UNIFICATA FINALE - ${unifiedList.length} valori numerici unici (PDF + OCR 0°/90°/180°/270°)`;
    verticalValuesList.appendChild(unifiedHeader);

    // Info sull'origine dei dati con dettagli bbox
    const pdfCount = unifiedList.filter(v => v.source === 'pdf').length;
    const pdfWithBboxCount = unifiedList.filter(v => v.source === 'pdf' && v.hasValidBbox).length;
    const pdfWithoutBboxCount = pdfCount - pdfWithBboxCount;
    const ocrCount = unifiedList.filter(v => v.source === 'ocr').length;

    if (pdfCount > 0 || ocrCount > 0) {
        const infoDiv = document.createElement('div');
        infoDiv.style.cssText = 'background: #f3f4f6; padding: 12px; margin: 5px 0; border-radius: 6px; font-size: 0.9em; color: #4b5563; line-height: 1.6;';

        let pdfInfo = '';
        if (pdfCount > 0) {
            pdfInfo = `<span style="color: #ef4444;">📄 PDF: ${pdfCount}</span>`;
            if (pdfWithBboxCount > 0) {
                pdfInfo += ` <span style="color: #10b981; font-size: 0.85em;">(${pdfWithBboxCount} evidenziabili ✓)</span>`;
            }
            if (pdfWithoutBboxCount > 0) {
                pdfInfo += ` <span style="color: #9ca3af; font-size: 0.85em;">(${pdfWithoutBboxCount} solo testo)</span>`;
            }
        }

        infoDiv.innerHTML = `
            <strong>Origine dati:</strong><br>
            ${pdfInfo}
            ${pdfCount > 0 && ocrCount > 0 ? '<br>' : ''}
            ${ocrCount > 0 ? `<span style="color: #3b82f6;">🔍 OCR: ${ocrCount}</span>` : ''}
        `;
        verticalValuesList.appendChild(infoDiv);
    }

    // Crea sezione compatta con i valori
    const valuesGrid = document.createElement('div');
    valuesGrid.style.cssText = 'display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 8px; margin: 10px 0;';

    unifiedList.forEach(item => {
        const valueBox = document.createElement('div');
        valueBox.style.cssText = `
            background: ${item.source === 'pdf' ? 'linear-gradient(135deg, #fef3c7 0%, #fde68a 100%)' : 'linear-gradient(135deg, #dbeafe 0%, #bfdbfe 100%)'};
            padding: 10px;
            border-radius: 8px;
            text-align: center;
            border: 2px solid ${item.source === 'pdf' ? '#f59e0b' : '#3b82f6'};
            cursor: pointer;
            transition: all 0.2s;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        `;

        const valueText = document.createElement('div');
        valueText.style.cssText = 'font-weight: 700; font-size: 1.1em; color: #1f2937; margin-bottom: 4px;';
        valueText.textContent = item.value;

        const metaInfo = document.createElement('div');
        metaInfo.style.cssText = 'font-size: 0.75em; color: #6b7280;';

        // Determina l'icona e il testo per la source
        let sourceIcon = '';
        let sourceText = '';
        if (item.source === 'pdf') {
            if (item.hasValidBbox) {
                sourceIcon = '📄✓';  // PDF con bbox
                sourceText = 'PDF+OCR';
            } else {
                sourceIcon = '📄';  // PDF senza bbox
                sourceText = 'Solo PDF';
            }
        } else {
            sourceIcon = '🔍';  // OCR
            sourceText = `${item.rotation}°`;
        }

        metaInfo.innerHTML = `
            <span style="background: ${item.confidence >= 80 ? '#10b981' : item.confidence >= 50 ? '#f59e0b' : '#ef4444'}; color: white; padding: 2px 6px; border-radius: 4px; margin-right: 4px;">${item.confidence}%</span>
            <span title="${sourceText}">${sourceIcon}</span>
        `;

        valueBox.appendChild(valueText);
        valueBox.appendChild(metaInfo);

        // Hover effect
        valueBox.addEventListener('mouseenter', function() {
            this.style.transform = 'scale(1.05)';
            this.style.boxShadow = '0 4px 8px rgba(0,0,0,0.2)';
        });

        valueBox.addEventListener('mouseleave', function() {
            this.style.transform = 'scale(1)';
            this.style.boxShadow = '0 2px 4px rgba(0,0,0,0.1)';
        });

        // Click per evidenziare
        valueBox.addEventListener('click', function() {
            // Rimuovi selezione precedente
            document.querySelectorAll('.unified-value-box').forEach(box => {
                box.style.border = box.dataset.source === 'pdf' ? '2px solid #f59e0b' : '2px solid #3b82f6';
            });

            // Aggiungi selezione corrente
            this.style.border = this.dataset.source === 'pdf' ? '4px solid #f59e0b' : '4px solid #3b82f6';

            // Verifica se il valore ha un bbox valido (anche se proviene da PDF)
            const hasValidBbox = item.hasValidBbox || false;

            if (hasValidBbox) {
                // Ha coordinate valide - evidenzia sull'immagine
                console.log(`Evidenziazione valore ${item.source}: "${item.value}" con bbox valido`);

                if (item.originalText) {
                    highlightValue(item.originalText);
                } else {
                    highlightValue(item.value);
                }

                // Se è un valore PDF con bbox, mostra anche un messaggio di successo
                if (item.source === 'pdf') {
                    console.log(`Valore PDF "${item.value}" evidenziato con successo (bbox trovato dall'OCR)`);
                }
            } else {
                // Nessun bbox valido - mostra solo notifica
                console.log(`Valore ${item.source} "${item.value}" senza bbox - mostra solo notifica`);

                // Pulisci evidenziazione precedente
                const canvas = highlightCanvas;
                const ctx = canvas.getContext('2d');
                ctx.clearRect(0, 0, canvas.width, canvas.height);

                // Mostra notifica visiva (solo per valori PDF senza coordinate)
                if (item.source === 'pdf') {
                    showPdfValueNotification(item.value);
                }
            }
        });

        // Aggiungi classe per selezione
        valueBox.classList.add('unified-value-box');
        valueBox.dataset.source = item.source;

        valuesGrid.appendChild(valueBox);
    });

    verticalValuesList.appendChild(valuesGrid);
}

// Funzione per visualizzare tutti i valori
function displayAllValues(data) {
    allValues = [];
    verticalValuesList.innerHTML = '';

    // Dimensioni
    if (data.dimensions && data.dimensions.length > 0) {
        data.dimensions.forEach(d => {
            const value = `${d.value} ${d.unit}`;
            const conf = getConfidenceForValue(value);
            allValues.push({ value, type: 'dimension', confidence: conf });
        });
    }

    // Diametri
    if (data.diameters && data.diameters.length > 0) {
        data.diameters.forEach(d => {
            const value = `Ø ${d}`;
            const conf = getConfidenceForValue(d);
            allValues.push({ value, type: 'diameter', confidence: conf });
        });
    }

    // Angoli
    if (data.angles && data.angles.length > 0) {
        data.angles.forEach(a => {
            const value = `${a}°`;
            const conf = getConfidenceForValue(a);
            allValues.push({ value, type: 'angle', confidence: conf });
        });
    }

    // Tolleranze
    if (data.tolerances && data.tolerances.length > 0) {
        data.tolerances.forEach(t => {
            const conf = getConfidenceForValue(t);
            allValues.push({ value: t, type: 'tolerance', confidence: conf });
        });
    }

    // Numeri
    if (data.allNumbers && data.allNumbers.length > 0) {
        data.allNumbers.forEach(n => {
            // Evita duplicati
            if (!allValues.some(v => v.value.includes(n))) {
                const conf = getConfidenceForValue(n);
                allValues.push({ value: n, type: 'number', confidence: conf });
            }
        });
    }

    // Ordina per confidenza decrescente
    allValues.sort((a, b) => (b.confidence || 0) - (a.confidence || 0));

    // Crea elementi
    allValues.forEach(item => {
        const element = createValueElement(item.value, item.type, item.confidence || 0);
        verticalValuesList.appendChild(element);
    });

    totalValues.textContent = allValues.length;
}

// Gestione filtri
document.querySelectorAll('.filter-btn').forEach(btn => {
    btn.addEventListener('click', function() {
        // Update active button
        document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
        this.classList.add('active');

        const filter = this.dataset.filter;

        // Mostra/nascondi valori in base al filtro
        document.querySelectorAll('.value-item').forEach(item => {
            if (filter === 'all') {
                item.style.display = 'flex';
            } else if (filter === 'dimensions' && item.dataset.type === 'dimension') {
                item.style.display = 'flex';
            } else if (filter === 'diameters' && item.dataset.type === 'diameter') {
                item.style.display = 'flex';
            } else if (filter === 'angles' && item.dataset.type === 'angle') {
                item.style.display = 'flex';
            } else if (filter === 'tolerances' && item.dataset.type === 'tolerance') {
                item.style.display = 'flex';
            } else if (filter === 'numbers' && item.dataset.type === 'number') {
                item.style.display = 'flex';
            } else {
                item.style.display = 'none';
            }
        });
    });
});

// Gestione OCR
ocrButton.addEventListener('click', async function() {
    if (!currentImage) return;

    ocrButton.disabled = true;
    progressSection.style.display = 'block';
    progressFill.style.width = '0%';
    valuesListContainer.style.display = 'none';

    const formData = new FormData();
    formData.append('image', currentImage);

    // Aggiungi parametri preprocessing
    const preprocessParams = getPreprocessingParams();
    Object.keys(preprocessParams).forEach(key => {
        formData.append(key, preprocessParams[key]);
    });

    // Aggiungi parametri PDF se necessario
    if (isPdfFile) {
        formData.append('sessionKey', pdfSessionKey);
        formData.append('pdfPage', pdfCurrentPage);
    }

    try {
        const response = await fetch('/api/ocr', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error('Errore durante l\'elaborazione OCR');
        }

        // Gestione streaming della risposta
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { done, value } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    const data = JSON.parse(line.substring(6));

                    if (data.status === 'preprocessing') {
                        progressFill.style.width = '10%';
                        progressText.textContent = 'Ottimizzazione immagine...';
                    } else if (data.status === 'preprocessing complete') {
                        progressFill.style.width = '30%';
                        progressText.textContent = 'Ottimizzazione completata';
                    } else if (data.status && data.status.includes('Rotazione')) {
                        // Messaggi specifici per le rotazioni
                        const progress = Math.round(data.progress * 100);
                        progressFill.style.width = progress + '%';
                        progressText.textContent = data.status;
                    } else if (data.status === 'recognizing text') {
                        const progress = Math.round(data.progress * 100);
                        progressFill.style.width = progress + '%';
                        progressText.textContent = `Riconoscimento testo: ${progress}%`;
                    } else if (data.status === 'merging results') {
                        progressFill.style.width = '80%';
                        progressText.textContent = 'Unione risultati da tutte le rotazioni...';
                    } else if (data.status === 'extracting values') {
                        progressFill.style.width = '95%';
                        progressText.textContent = 'Estrazione valori tecnici...';
                    } else if (data.status === 'complete') {
                        progressSection.style.display = 'none';

                        // Salva dati OCR
                        ocrWords = data.words || [];
                        ocrImageWidth = data.imageWidth || 1;
                        ocrImageHeight = data.imageHeight || 1;

                        // Mostra statistiche
                        confidence.textContent = data.confidence + '%';

                        // Mostra SOLO lista unificata finale
                        if (data.unifiedNumericList) {
                            verticalValuesList.innerHTML = '';  // Pulisci prima
                            displayUnifiedNumericList(data.unifiedNumericList);
                            valuesListContainer.style.display = 'flex';
                        } else if (data.valuesByRotation) {
                            // Fallback: mostra per rotazione se lista unificata non disponibile
                            displayValuesByRotation(data.valuesByRotation);
                            valuesListContainer.style.display = 'flex';
                        } else if (data.technicalData) {
                            // Fallback al vecchio metodo
                            displayAllValues(data.technicalData);
                            valuesListContainer.style.display = 'flex';
                        }

                        // Abilita pulsante Analisi LLM dopo OCR
                        llmButton.disabled = false;
                    }
                }
            }
        }
    } catch (error) {
        console.error('Errore:', error);
        progressSection.style.display = 'none';
        alert('Errore durante l\'elaborazione OCR. Riprova.');
    } finally {
        ocrButton.disabled = false;
    }
});

// Aggiorna canvas quando l'immagine viene ridimensionata
window.addEventListener('resize', function() {
    const selectedItem = document.querySelector('.value-item.selected');
    if (selectedItem) {
        highlightValue(selectedItem.dataset.value);
    }
});

// Pulisci evidenziazione quando si cambia immagine
previewImage.addEventListener('load', function() {
    const ctx = highlightCanvas.getContext('2d');
    ctx.clearRect(0, 0, highlightCanvas.width, highlightCanvas.height);
});

// ===== GESTIONE PDF =====

// Funzione per caricare un PDF
async function handlePdfUpload(file) {
    try {
        previewBtn.disabled = true;
        ocrButton.disabled = true;

        // Mostra barra di caricamento
        uploadProgress.style.display = 'block';
        uploadProgressFill.style.width = '0%';
        uploadProgressText.textContent = 'Caricamento PDF...';

        const formData = new FormData();
        formData.append('file', file);

        // Simula progresso durante upload
        let progress = 0;
        const progressInterval = setInterval(() => {
            progress += 5;
            if (progress <= 90) {
                uploadProgressFill.style.width = progress + '%';
            }
        }, 100);

        const response = await fetch('/api/upload-pdf', {
            method: 'POST',
            body: formData
        });

        clearInterval(progressInterval);
        uploadProgressFill.style.width = '95%';
        uploadProgressText.textContent = 'Conversione PDF in immagini...';

        if (!response.ok) {
            throw new Error('Errore nel caricamento PDF');
        }

        const data = await response.json();

        uploadProgressFill.style.width = '100%';
        uploadProgressText.textContent = 'Completato!';

        // Imposta variabili PDF
        isPdfFile = true;
        pdfSessionKey = data.sessionKey;
        pdfTotalPages = data.totalPages;
        pdfCurrentPage = 1;

        // Mostra prima pagina
        originalImageSrc = data.firstPageImage;
        previewImage.src = originalImageSrc;
        imageContainer.style.display = 'block';
        placeholder.style.display = 'none';

        // Mostra navigazione PDF
        pdfNavigation.style.display = 'block';
        updatePdfNavigation();

        // Abilita bottoni
        previewBtn.disabled = false;
        ocrButton.disabled = false;
        imageToggle.style.display = 'none';
        processedImageSrc = null;

        // Reset risultati precedenti
        valuesListContainer.style.display = 'none';
        allValues = [];
        ocrWords = [];

        // Reset zoom e pan
        zoomLevel = 1;
        panX = 0;
        panY = 0;
        applyTransform();

        // Nascondi barra di caricamento dopo 1 secondo
        setTimeout(() => {
            uploadProgress.style.display = 'none';
        }, 1000);

    } catch (error) {
        console.error('Errore:', error);
        uploadProgress.style.display = 'none';
        alert('Errore nel caricamento del PDF. Assicurati che Poppler sia installato.');
    }
}

// Funzione per caricare una pagina specifica del PDF
async function loadPdfPage(pageNumber) {
    try {
        const response = await fetch('/api/get-pdf-page', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                sessionKey: pdfSessionKey,
                pageNumber: pageNumber
            })
        });

        if (!response.ok) {
            throw new Error('Errore nel caricamento della pagina');
        }

        const data = await response.json();

        // Aggiorna immagine
        originalImageSrc = data.image;
        previewImage.src = originalImageSrc;
        pdfCurrentPage = pageNumber;

        // Reset visualizzazioni
        imageToggle.style.display = 'none';
        processedImageSrc = null;
        valuesListContainer.style.display = 'none';

        // Reset zoom e pan
        zoomLevel = 1;
        panX = 0;
        panY = 0;
        applyTransform();

        updatePdfNavigation();

    } catch (error) {
        console.error('Errore:', error);
        alert('Errore nel caricamento della pagina');
    }
}

// Aggiorna UI navigazione PDF
function updatePdfNavigation() {
    pdfPageInfo.textContent = `Pagina ${pdfCurrentPage} di ${pdfTotalPages}`;
    pdfPageInput.value = pdfCurrentPage;
    pdfPageInput.max = pdfTotalPages;

    // Disabilita bottoni se necessario
    prevPageBtn.disabled = pdfCurrentPage <= 1;
    nextPageBtn.disabled = pdfCurrentPage >= pdfTotalPages;
}

// Event listeners navigazione PDF
prevPageBtn.addEventListener('click', function() {
    if (pdfCurrentPage > 1) {
        loadPdfPage(pdfCurrentPage - 1);
    }
});

nextPageBtn.addEventListener('click', function() {
    if (pdfCurrentPage < pdfTotalPages) {
        loadPdfPage(pdfCurrentPage + 1);
    }
});

pdfPageInput.addEventListener('change', function() {
    let pageNum = parseInt(this.value);
    if (pageNum < 1) pageNum = 1;
    if (pageNum > pdfTotalPages) pageNum = pdfTotalPages;

    if (pageNum !== pdfCurrentPage) {
        loadPdfPage(pageNum);
    }
});

// ===== FINE GESTIONE PDF =====

// Sistema di zoom e pan avanzato
let zoomLevel = 1;
let panX = 0;
let panY = 0;
let isPanning = false;
let startX = 0;
let startY = 0;

const imagePreviewContainer = document.getElementById('imagePreview');

// Funzione per applicare trasformazioni
function applyTransform() {
    const transform = `translate(${panX}px, ${panY}px) scale(${zoomLevel})`;
    imageContainer.style.transform = transform;
}

// Zoom con rotella del mouse
imagePreviewContainer.addEventListener('wheel', function(e) {
    if (imageContainer.style.display === 'none') return;

    e.preventDefault();

    // Calcola il nuovo livello di zoom
    const delta = e.deltaY > 0 ? -0.1 : 0.1;
    const oldZoom = zoomLevel;
    zoomLevel = Math.max(0.5, Math.min(5, zoomLevel + delta));

    // Calcola la posizione del mouse rispetto al container
    const rect = imagePreviewContainer.getBoundingClientRect();
    const mouseX = e.clientX - rect.left;
    const mouseY = e.clientY - rect.top;

    // Aggiusta il pan per zoomare verso il punto del mouse
    const zoomRatio = zoomLevel / oldZoom;
    panX = mouseX - (mouseX - panX) * zoomRatio;
    panY = mouseY - (mouseY - panY) * zoomRatio;

    applyTransform();
}, { passive: false });

// Pan con trascinamento mouse
imagePreviewContainer.addEventListener('mousedown', function(e) {
    if (imageContainer.style.display === 'none') return;

    // Solo con tasto sinistro del mouse
    if (e.button === 0) {
        isPanning = true;
        startX = e.clientX - panX;
        startY = e.clientY - panY;
        imagePreviewContainer.style.cursor = 'grabbing';
        e.preventDefault();
    }
});

imagePreviewContainer.addEventListener('mousemove', function(e) {
    if (!isPanning) return;

    panX = e.clientX - startX;
    panY = e.clientY - startY;
    applyTransform();
});

imagePreviewContainer.addEventListener('mouseup', function() {
    if (isPanning) {
        isPanning = false;
        imagePreviewContainer.style.cursor = 'grab';
    }
});

imagePreviewContainer.addEventListener('mouseleave', function() {
    if (isPanning) {
        isPanning = false;
        imagePreviewContainer.style.cursor = 'grab';
    }
});

// Reset zoom e pan con doppio click
imagePreviewContainer.addEventListener('dblclick', function() {
    zoomLevel = 1;
    panX = 0;
    panY = 0;
    applyTransform();
});

// ===== GESTIONE ANALISI LLM =====

// Chiudi risultati LLM
closeLlmResults.addEventListener('click', function() {
    llmResultsContainer.style.display = 'none';
});

// Gestione pulsante Analisi LLM
llmButton.addEventListener('click', async function() {
    console.log('🔵 CHECKPOINT 1: Click su pulsante Analisi LLM');

    // Verifica che l'OCR sia stato eseguito
    if (allValues.length === 0 && ocrWords.length === 0) {
        console.log('🔴 ERRORE: Nessun valore OCR disponibile');
        alert('Esegui prima l\'OCR per estrarre i valori dal disegno');
        return;
    }

    console.log(`🔵 CHECKPOINT 2: Valori OCR disponibili: ${allValues.length}`);

    llmButton.disabled = true;
    progressSection.style.display = 'block';
    progressFill.style.width = '0%';
    llmResultsContainer.style.display = 'none';

    // Prepara i valori OCR per il confronto
    const ocrValues = allValues.map(v => v.value);
    console.log(`🔵 CHECKPOINT 3: Valori OCR estratti:`, ocrValues);

    // Prepara dati per la richiesta
    const requestData = {
        sessionKey: isPdfFile ? pdfSessionKey : 'image',
        pageNumber: isPdfFile ? pdfCurrentPage : 1,
        ocrValues: ocrValues
    };
    console.log(`🔵 CHECKPOINT 4: Dati richiesta preparati:`, requestData);

    try {
        console.log('🔵 CHECKPOINT 5: Invio richiesta a /api/llm-analysis');
        const response = await fetch('/api/llm-analysis', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(requestData)
        });

        console.log(`🔵 CHECKPOINT 6: Risposta ricevuta - Status: ${response.status}`);
        console.log(`🔵 Response OK: ${response.ok}`);

        if (!response.ok) {
            console.log('🔴 ERRORE: Response non OK, status:', response.status);
            throw new Error('Errore durante l\'analisi LLM');
        }

        console.log('🔵 CHECKPOINT 7: Inizio lettura streaming');

        // Gestione streaming della risposta
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { done, value } = await reader.read();

            if (done) {
                console.log('🔵 CHECKPOINT 8: Streaming completato');
                break;
            }

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    console.log('🔵 CHECKPOINT 9: Dati ricevuti:', line);
                    const data = JSON.parse(line.substring(6));
                    console.log('🔵 CHECKPOINT 10: Dati parsati:', data);

                    if (data.status === 'classifying') {
                        progressFill.style.width = '10%';
                        progressText.textContent = data.message || 'Classificazione...';
                    } else if (data.status === 'classification_complete') {
                        progressFill.style.width = '30%';
                        progressText.textContent = data.message || 'Classificazione completata';
                    } else if (data.status === 'analyzing') {
                        progressFill.style.width = '40%';
                        progressText.textContent = data.message || 'Analisi LLM in corso...';
                    } else if (data.status === 'analysis_complete') {
                        progressFill.style.width = '70%';
                        progressText.textContent = data.message || 'Analisi completata';
                    } else if (data.status === 'parsing_complete') {
                        progressFill.style.width = '80%';
                        progressText.textContent = data.message || 'Parsing valori...';
                    } else if (data.status === 'comparing') {
                        progressFill.style.width = '90%';
                        progressText.textContent = data.message || 'Confronto valori...';
                    } else if (data.status === 'complete') {
                        progressFill.style.width = '100%';
                        progressText.textContent = 'Analisi LLM completata!';

                        // Mostra risultati
                        displayLlmResults(data);

                        // Nascondi progress dopo 1 secondo
                        setTimeout(() => {
                            progressSection.style.display = 'none';
                        }, 1000);
                    } else if (data.status === 'error') {
                        progressSection.style.display = 'none';
                        alert('Errore durante l\'analisi LLM: ' + data.message);
                    }
                }
            }
        }
    } catch (error) {
        console.error('🔴 CHECKPOINT ERRORE:', error);
        console.error('🔴 Stack trace:', error.stack);
        progressSection.style.display = 'none';
        alert('Errore durante l\'analisi LLM. Riprova.\n\nDettagli: ' + error.message);
    } finally {
        console.log('🔵 CHECKPOINT 11: Finally - riabilitazione pulsante');
        llmButton.disabled = false;
    }
});

// Funzione per visualizzare risultati LLM
function displayLlmResults(data) {
    llmResultsContent.innerHTML = '';

    // Header con classe predetta
    const classHeader = document.createElement('div');
    classHeader.style.cssText = 'background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 15px; margin-bottom: 15px; border-radius: 8px; text-align: center; font-weight: 700;';
    classHeader.innerHTML = `
        🤖 Classificazione CNN: <span style="font-size: 1.2em;">${data.predictedClass}</span>
    `;
    llmResultsContent.appendChild(classHeader);

    // Risposta LLM
    const responseDiv = document.createElement('div');
    responseDiv.style.cssText = 'background: #f9fafb; padding: 15px; margin-bottom: 15px; border-radius: 8px; border-left: 4px solid #3b82f6;';
    responseDiv.innerHTML = `
        <strong style="color: #1f2937; display: block; margin-bottom: 8px;">📝 Risposta LLM:</strong>
        <div style="color: #4b5563; line-height: 1.6;">${data.llmResponse}</div>
    `;
    llmResultsContent.appendChild(responseDiv);

    // Valori estratti
    const valuesDiv = document.createElement('div');
    valuesDiv.style.cssText = 'background: #ecfdf5; padding: 15px; margin-bottom: 15px; border-radius: 8px; border-left: 4px solid #10b981;';
    valuesDiv.innerHTML = `
        <strong style="color: #1f2937; display: block; margin-bottom: 8px;">🔢 Valori estratti dall'LLM:</strong>
        <div style="color: #065f46; font-size: 1.1em; font-weight: 600;">${data.llmValues.join(' × ')}</div>
    `;
    llmResultsContent.appendChild(valuesDiv);

    // Confronto con OCR
    const comparisonDiv = document.createElement('div');
    comparisonDiv.style.cssText = 'background: white; padding: 15px; border-radius: 8px; border: 2px solid #e5e7eb;';

    const matchPercentage = data.matchPercentage || 0;
    const matchColor = matchPercentage >= 80 ? '#10b981' : matchPercentage >= 50 ? '#f59e0b' : '#ef4444';

    comparisonDiv.innerHTML = `
        <strong style="color: #1f2937; display: block; margin-bottom: 12px;">✓ Confronto con valori OCR/PDF:</strong>

        <div style="margin-bottom: 15px;">
            <div style="background: ${matchColor}; color: white; padding: 12px; border-radius: 6px; text-align: center; font-size: 1.3em; font-weight: 700;">
                ${data.matchCount} / ${data.totalLlmValues} valori trovati (${matchPercentage}%)
            </div>
        </div>

        ${data.matches.length > 0 ? `
            <div style="margin-bottom: 10px;">
                <strong style="color: #10b981;">✅ Match trovati:</strong>
                <div style="color: #065f46; margin-top: 5px;">${data.matches.join(', ')}</div>
            </div>
        ` : ''}

        ${data.missing.length > 0 ? `
            <div>
                <strong style="color: #ef4444;">⚠️ Valori non trovati in OCR/PDF:</strong>
                <div style="color: #991b1b; margin-top: 5px;">${data.missing.join(', ')}</div>
            </div>
        ` : `
            <div style="color: #10b981; font-weight: 600;">
                🎯 Tutti i valori LLM trovano corrispondenza in OCR/PDF!
            </div>
        `}
    `;
    llmResultsContent.appendChild(comparisonDiv);

    // Mostra container risultati
    llmResultsContainer.style.display = 'block';
}

// ===== FINE GESTIONE ANALISI LLM =====
