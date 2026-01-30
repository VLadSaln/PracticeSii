let currentFile = null;

// Drag and drop
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const fileInfo = document.getElementById('fileInfo');
const processBtn = document.getElementById('processBtn');

uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.style.borderColor = '#667eea';
    uploadArea.style.background = '#f7fafc';
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.style.borderColor = '#cbd5e0';
    uploadArea.style.background = 'white';
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.style.borderColor = '#cbd5e0';
    uploadArea.style.background = 'white';
    
    if (e.dataTransfer.files.length) {
        handleFile(e.dataTransfer.files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length) {
        handleFile(e.target.files[0]);
    }
});

async function handleFile(file) {
    if (!file.type.match('image.*')) {
        alert('Пожалуйста, загрузите файл изображения');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        
        if (data.success) {
            currentFile = data.filename;
            
            // Показываем информацию о файле
            fileInfo.innerHTML = `
                <div class="fade-in">
                    <strong>Файл:</strong> ${data.filename}<br>
                    <strong>Размер:</strong> ${(file.size / 1024 / 1024).toFixed(2)} MB
                </div>
            `;
            fileInfo.style.display = 'block';
            
            // Активируем кнопку обработки
            processBtn.disabled = false;
            
            // Показываем оригинальное изображение
            const originalImage = document.getElementById('originalImage');
            originalImage.innerHTML = `
                <img src="/uploads/${data.filename}" 
                     alt="Оригинальное изображение"
                     onload="this.style.display='block'">
            `;
            
            // Очищаем результат обработки
            document.getElementById('processedImage').innerHTML = `
                <i class="fas fa-search fa-5x"></i>
                <p>Результат появится здесь</p>
            `;
            
            // Скрываем результаты
            document.getElementById('resultsSection').style.display = 'none';
            
            loadHistory();
        } else {
            alert('Ошибка загрузки: ' + data.error);
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Ошибка при загрузке файла');
    }
}

// Обработка изображения
processBtn.addEventListener('click', async () => {
    if (!currentFile) return;
    
    processBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Обработка...';
    processBtn.disabled = true;
    
    try {
        const response = await fetch('/process', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ filename: currentFile })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showResults(data.results);
            loadHistory();
        } else {
            alert('Ошибка обработки: ' + data.error);
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Ошибка при обработке изображения');
    } finally {
        processBtn.innerHTML = '<i class="fas fa-play"></i> Запустить обработку';
        processBtn.disabled = false;
    }
});

function showResults(results) {
    const resultsSection = document.getElementById('resultsSection');
    resultsSection.style.display = 'block';
    
    // Обновляем статистику
    document.getElementById('totalShips').textContent = results.total_ships;
    
    // Вычисляем среднюю уверенность
    if (results.detections.length > 0) {
        const avgConf = results.detections.reduce((sum, det) => sum + det.confidence, 0) / results.detections.length;
        document.getElementById('avgConfidence').textContent = (avgConf * 100).toFixed(1) + '%';
    }
    
    // Показываем статистику по классам
    const classStatsDiv = document.getElementById('classStats');
    classStatsDiv.innerHTML = '';
    
    for (const [className, count] of Object.entries(results.class_stats)) {
        const classTag = document.createElement('div');
        classTag.className = 'class-tag fade-in';
        classTag.innerHTML = `<strong>${className}:</strong> ${count}`;
        classStatsDiv.appendChild(classTag);
    }
    
    // Показываем обработанное изображение
    const processedImage = document.getElementById('processedImage');
    processedImage.innerHTML = `
        <img src="${results.processed_image}" 
             alt="Результат обработки"
             onload="this.style.display='block'">
    `;
    
    resultsSection.classList.add('fade-in');
}

// Загрузка истории
async function loadHistory() {
    try {
        const response = await fetch('/history');
        const history = await response.json();
        
        const historyList = document.getElementById('historyList');
        
        if (history.length === 0) {
            historyList.innerHTML = `
                <div class="empty-history">
                    <i class="fas fa-clock fa-2x"></i>
                    <p>История обработки пуста</p>
                </div>
            `;
            return;
        }
        
        historyList.innerHTML = '';
        
        // Показываем последние 10 записей
        history.slice(0, 10).forEach(item => {
            const historyItem = document.createElement('div');
            historyItem.className = 'history-item fade-in';
            
            const date = new Date(item.timestamp);
            const timeString = date.toLocaleString('ru-RU');
            
            historyItem.innerHTML = `
                <div class="history-item-header">
                    <span class="history-filename">${item.filename}</span>
                    <span class="history-time">${timeString}</span>
                </div>
                <div class="history-stats">
                    <span><i class="fas fa-ship"></i> ${item.total_ships} судов</span>
                    <span><i class="fas fa-tags"></i> ${Object.keys(item.class_stats || {}).length} классов</span>
                </div>
            `;
            
            historyList.appendChild(historyItem);
        });
    } catch (error) {
        console.error('Error loading history:', error);
    }
}

// Генерация отчета
async function generateReport() {
    try {
        const response = await fetch('/report');
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `ship_report_${new Date().toISOString().slice(0, 10)}.xlsx`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
        } else {
            alert('Ошибка при генерации отчета');
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Ошибка при генерации отчета');
    }
}

// Очистка истории
async function clearHistory() {
    if (!confirm('Вы уверены, что хотите очистить всю историю?')) return;
    
    try {
        const response = await fetch('/clear_history', {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.success) {
            loadHistory();
            alert('История очищена');
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Ошибка при очистке истории');
    }
}

// Загружаем историю при загрузке страницы
document.addEventListener('DOMContentLoaded', loadHistory);
