import os
import sys
import json
import torch
import cv2
import numpy as np
from PIL import Image
import pandas as pd
from datetime import datetime
from pathlib import Path

# Добавляем yolov5 в путь
sys.path.insert(0, 'models/yolov5')  # Изменено здесь

try:
    from models.experimental import attempt_load
    from utils.general import non_max_suppression, scale_boxes
    from utils.torch_utils import select_device
    from utils.augmentations import letterbox
    from utils.general import check_img_size
except ImportError as e:
    print(f"Error importing YOLOv5 modules: {e}")
    print("Make sure you have cloned YOLOv5 repository to models/yolov5")
    raise

class YOLOv5Detector:
    def __init__(self, weights_path='weights/best.pt', device=''):
        print(f"Loading model from {weights_path}")
        self.device = select_device(device)
        self.model = attempt_load(weights_path, device=self.device)
        self.model.eval()
        self.stride = int(self.model.stride.max())
        self.names = self.model.module.names if hasattr(self.model, 'module') else self.model.names
        print(f"Model loaded successfully. Classes: {self.names}")
        
    def detect(self, img_path, conf_thres=0.25, iou_thres=0.45):
        # Загрузка изображения
        img0 = cv2.imread(img_path)
        if img0 is None:
            raise ValueError(f"Не удалось загрузить изображение: {img_path}")
        
        # Предобработка
        img = letterbox(img0, 640, stride=self.stride)[0]
        img = img[:, :, ::-1].transpose(2, 0, 1)  # BGR to RGB
        img = np.ascontiguousarray(img)
        
        # Конвертация в тензор
        img = torch.from_numpy(img).to(self.device)
        img = img.float() / 255.0
        if img.ndimension() == 3:
            img = img.unsqueeze(0)
        
        # Детекция
        with torch.no_grad():
            pred = self.model(img, augment=False)[0]
        
        # NMS
        pred = non_max_suppression(pred, conf_thres, iou_thres, classes=None, agnostic=False)
        
        # Обработка результатов
        detections = []
        for i, det in enumerate(pred):
            if len(det):
                det[:, :4] = scale_boxes(img.shape[2:], det[:, :4], img0.shape).round()
                for *xyxy, conf, cls in reversed(det):
                    detection = {
                        'class': self.names[int(cls)],
                        'class_id': int(cls),
                        'confidence': float(conf),
                        'bbox': [float(x) for x in xyxy],
                        'x1': float(xyxy[0]),
                        'y1': float(xyxy[1]),
                        'x2': float(xyxy[2]),
                        'y2': float(xyxy[3]),
                        'width': float(xyxy[2] - xyxy[0]),
                        'height': float(xyxy[3] - xyxy[1])
                    }
                    detections.append(detection)
        
        return img0, detections
    
    def draw_detections(self, img, detections):
        img_with_boxes = img.copy()
        for det in detections:
            x1, y1, x2, y2 = map(int, det['bbox'][:4])
            label = f"{det['class']} {det['confidence']:.2f}"
            
            # Выбираем цвет в зависимости от класса
            color = (0, 255, 0)  # Зеленый по умолчанию
            
            # Рисуем bounding box
            cv2.rectangle(img_with_boxes, (x1, y1), (x2, y2), color, 2)
            
            # Рисуем подпись
            (text_width, text_height), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2
            )
            cv2.rectangle(img_with_boxes, 
                         (x1, y1 - text_height - 10),
                         (x1 + text_width, y1),
                         color, -1)
            cv2.putText(img_with_boxes, label, 
                       (x1, y1 - 5),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        return img_with_boxes

# Инициализация детектора
try:
    detector = YOLOv5Detector()
    print("Detector initialized successfully")
except Exception as e:
    print(f"Failed to initialize detector: {e}")
    detector = None

def process_image(image_path):
    if detector is None:
        raise RuntimeError("Detector not initialized")
    
    # Детекция объектов
    img, detections = detector.detect(image_path)
    
    # Рисуем bounding boxes
    img_with_boxes = detector.draw_detections(img, detections)
    
    # Сохраняем обработанное изображение
    result_filename = f"result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
    result_path = os.path.join('static', 'results', result_filename)
    os.makedirs(os.path.dirname(result_path), exist_ok=True)
    cv2.imwrite(result_path, img_with_boxes)
    
    # Группируем по классам
    class_stats = {}
    for det in detections:
        class_name = det['class']
        if class_name not in class_stats:
            class_stats[class_name] = 0
        class_stats[class_name] += 1
    
    return {
        'detections': detections,
        'total_ships': len(detections),
        'class_stats': class_stats,
        'processed_image': f'/static/results/{result_filename}'
    }

def save_history(entry):
    history_file = 'history/detection_history.json'
    history = []
    
    os.makedirs(os.path.dirname(history_file), exist_ok=True)
    
    if os.path.exists(history_file):
        try:
            with open(history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            history = []
    
    history.append(entry)
    
    # Сохраняем только последние 1000 записей
    if len(history) > 1000:
        history = history[-1000:]
    
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

def generate_report():
    history_file = 'history/detection_history.json'
    
    if not os.path.exists(history_file):
        raise FileNotFoundError("История не найдена")
    
    with open(history_file, 'r', encoding='utf-8') as f:
        history = json.load(f)
    
    # Создаем DataFrame для отчета
    data = []
    for entry in history:
        for detection in entry.get('results', []):
            data.append({
                'Timestamp': entry['timestamp'],
                'Filename': entry['filename'],
                'Ship Class': detection['class'],
                'Confidence': detection['confidence'],
                'X1': detection['x1'],
                'Y1': detection['y1'],
                'X2': detection['x2'],
                'Y2': detection['y2'],
                'Width': detection['width'],
                'Height': detection['height'],
                'Total Ships in Image': entry['total_ships']
            })
    
    df = pd.DataFrame(data)
    
    # Создаем папку для отчетов если её нет
    os.makedirs('reports', exist_ok=True)
    
    # Сохраняем отчет
    report_path = f'reports/ship_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    with pd.ExcelWriter(report_path, engine='openpyxl') as writer:
        if not df.empty:
            df.to_excel(writer, sheet_name='Детекции', index=False)
            
            # Генерируем сводную статистику
            summary = df.groupby('Ship Class').agg({
                'Confidence': ['count', 'mean', 'min', 'max'],
                'Width': 'mean',
                'Height': 'mean'
            }).round(2)
            summary.columns = ['Количество', 'Средняя уверенность', 'Мин уверенность', 
                             'Макс уверенность', 'Средняя ширина', 'Средняя высота']
            summary.to_excel(writer, sheet_name='Статистика')
            
            # Добавляем временную статистику
            df['Timestamp'] = pd.to_datetime(df['Timestamp'])
            time_stats = df.groupby(df['Timestamp'].dt.date).agg({
                'Ship Class': 'count',
                'Confidence': 'mean'
            }).rename(columns={'Ship Class': 'Количество судов', 
                             'Confidence': 'Средняя уверенность'})
            time_stats.to_excel(writer, sheet_name='Временная статистика')
        else:
            # Создаем пустой отчет
            empty_df = pd.DataFrame({'Message': ['Нет данных для отчета']})
            empty_df.to_excel(writer, sheet_name='Детекции', index=False)
    
    return report_path
