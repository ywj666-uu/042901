import cv2
import numpy as np
from PyQt5.QtWidgets import QLabel, QSizePolicy
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QImage, QPixmap
from typing import Any, Optional


class VideoWidget(QLabel):
    def __init__(self, parent: Any = None):
        super().__init__(parent)
        
        self.setMinimumSize(640, 480)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("""
            QLabel {
                background-color: #1a1a2e;
                border: 2px solid #16213e;
                border-radius: 10px;
            }
        """)
        
        self._default_text = "📷 等待摄像头..."
        self.setText(self._default_text)
        self.setStyleSheet(self.styleSheet() + """
            QLabel {
                color: #4a9eff;
                font-size: 16px;
                font-weight: bold;
            }
        """)
        
        self._frame: Any = None
        self._show_landmarks: bool = True
    
    def set_frame(self, frame: Any):
        if frame is None:
            self._frame = None
            self.setText(self._default_text)
            return
        
        self._frame = frame.copy()
        self._update_display()
    
    def _update_display(self):
        if self._frame is None:
            return
        
        frame_rgb = cv2.cvtColor(self._frame, cv2.COLOR_BGR2RGB)
        
        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        q_image = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        
        scaled_pixmap = QPixmap.fromImage(q_image).scaled(
            self.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        
        self.setPixmap(scaled_pixmap)
    
    def toggle_landmarks(self, show: bool):
        self._show_landmarks = show
    
    def resizeEvent(self, event: Any):
        super().resizeEvent(event)
        if self._frame is not None:
            self._update_display()
    
    def clear(self):
        self._frame = None
        self.setText(self._default_text)
