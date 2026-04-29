from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QSpinBox, QDoubleSpinBox, QCheckBox, QGroupBox,
                             QPushButton, QSlider, QFormLayout, QTabWidget,
                             QWidget)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from typing import Dict, Any, Optional


class SettingsDialog(QDialog):
    def __init__(self, parent: Any = None, config: Optional[Dict] = None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setMinimumWidth(500)
        self.setStyleSheet("""
            QDialog {
                background-color: #f8f9fa;
            }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #667eea;
                border-radius: 10px;
                margin-top: 15px;
                padding-top: 15px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #667eea;
            }
            QLabel {
                color: #333333;
                font-size: 14px;
            }
            QSpinBox, QDoubleSpinBox {
                padding: 8px;
                border: 1px solid #ced4da;
                border-radius: 5px;
                background-color: #ffffff;
            }
            QSpinBox:focus, QDoubleSpinBox:focus {
                border-color: #667eea;
            }
            QCheckBox {
                font-size: 14px;
            }
            QSlider::groove:horizontal {
                border: 1px solid #bbb;
                background: white;
                height: 10px;
                border-radius: 4px;
            }
            QSlider::sub-page:horizontal {
                background: #667eea;
                border-radius: 4px;
            }
            QSlider::add-page:horizontal {
                background: #e9ecef;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #667eea;
                border: 1px solid #5a6fd8;
                width: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
            QPushButton {
                background-color: #667eea;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #5a6fd8;
            }
            QPushButton:pressed {
                background-color: #4a5fc8;
            }
            QTabWidget::pane {
                border: 1px solid #dee2e6;
                border-radius: 5px;
                background-color: white;
            }
            QTabBar::tab {
                background-color: #e9ecef;
                border: 1px solid #dee2e6;
                padding: 8px 20px;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: #667eea;
                color: white;
            }
        """)
        
        self.config = config or self._get_default_config()
        self._init_ui()
    
    def _get_default_config(self) -> Dict:
        return {
            "detection": {
                "ear_threshold": 0.25,
                "mar_threshold": 0.6,
                "head_tilt_threshold": 15.0,
                "head_yaw_threshold": 20.0,
                "head_pitch_threshold": 25.0,
                "forward_head_threshold": 0.08
            },
            "alert": {
                "cooldown_period": 5.0,
                "voice_enabled": True,
                "visual_enabled": True,
                "voice_rate": 150,
                "voice_volume": 0.8
            },
            "display": {
                "show_landmarks": True,
                "show_eye_contours": True,
                "show_mouth_contour": True,
                "camera_index": 0
            }
        }
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        tabs = QTabWidget()
        
        detection_tab = self._create_detection_tab()
        tabs.addTab(detection_tab, "🔍 检测设置")
        
        alert_tab = self._create_alert_tab()
        tabs.addTab(alert_tab, "🔔 提醒设置")
        
        display_tab = self._create_display_tab()
        tabs.addTab(display_tab, "🖥 显示设置")
        
        layout.addWidget(tabs)
        
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.reset_btn = QPushButton("恢复默认")
        self.reset_btn.clicked.connect(self._reset_to_default)
        button_layout.addWidget(self.reset_btn)
        
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)
        
        self.ok_btn = QPushButton("确定")
        self.ok_btn.clicked.connect(self._save_and_accept)
        button_layout.addWidget(self.ok_btn)
        
        layout.addLayout(button_layout)
    
    def _create_detection_tab(self) -> Any:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(15)
        
        fatigue_group = QGroupBox("😴 疲劳检测")
        fatigue_layout = QFormLayout(fatigue_group)
        fatigue_layout.setSpacing(10)
        
        self.ear_threshold = QDoubleSpinBox()
        self.ear_threshold.setRange(0.1, 0.5)
        self.ear_threshold.setSingleStep(0.01)
        self.ear_threshold.setValue(self.config["detection"]["ear_threshold"])
        self.ear_threshold.setDecimals(2)
        fatigue_layout.addRow("眼部纵横比阈值 (EAR):", self.ear_threshold)
        
        self.mar_threshold = QDoubleSpinBox()
        self.mar_threshold.setRange(0.3, 0.9)
        self.mar_threshold.setSingleStep(0.05)
        self.mar_threshold.setValue(self.config["detection"]["mar_threshold"])
        self.mar_threshold.setDecimals(2)
        fatigue_layout.addRow("嘴部纵横比阈值 (MAR):", self.mar_threshold)
        
        layout.addWidget(fatigue_group)
        
        posture_group = QGroupBox("💺 坐姿检测")
        posture_layout = QFormLayout(posture_group)
        posture_layout.setSpacing(10)
        
        self.head_tilt_threshold = QDoubleSpinBox()
        self.head_tilt_threshold.setRange(5.0, 45.0)
        self.head_tilt_threshold.setSingleStep(1.0)
        self.head_tilt_threshold.setValue(self.config["detection"]["head_tilt_threshold"])
        posture_layout.addRow("头部倾斜阈值 (度):", self.head_tilt_threshold)
        
        self.head_yaw_threshold = QDoubleSpinBox()
        self.head_yaw_threshold.setRange(10.0, 60.0)
        self.head_yaw_threshold.setSingleStep(1.0)
        self.head_yaw_threshold.setValue(self.config["detection"]["head_yaw_threshold"])
        posture_layout.addRow("头部转向阈值 (度):", self.head_yaw_threshold)
        
        self.head_pitch_threshold = QDoubleSpinBox()
        self.head_pitch_threshold.setRange(15.0, 60.0)
        self.head_pitch_threshold.setSingleStep(1.0)
        self.head_pitch_threshold.setValue(self.config["detection"]["head_pitch_threshold"])
        posture_layout.addRow("头部俯仰阈值 (度):", self.head_pitch_threshold)
        
        layout.addWidget(posture_group)
        layout.addStretch()
        
        return widget
    
    def _create_alert_tab(self) -> Any:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(15)
        
        general_group = QGroupBox("⚙ 通用设置")
        general_layout = QFormLayout(general_group)
        general_layout.setSpacing(10)
        
        self.cooldown_period = QDoubleSpinBox()
        self.cooldown_period.setRange(1.0, 30.0)
        self.cooldown_period.setSingleStep(1.0)
        self.cooldown_period.setValue(self.config["alert"]["cooldown_period"])
        general_layout.addRow("提醒冷却时间 (秒):", self.cooldown_period)
        
        layout.addWidget(general_group)
        
        voice_group = QGroupBox("🔊 语音设置")
        voice_layout = QVBoxLayout(voice_group)
        
        self.voice_enabled = QCheckBox("启用语音提醒")
        self.voice_enabled.setChecked(self.config["alert"]["voice_enabled"])
        voice_layout.addWidget(self.voice_enabled)
        
        voice_rate_layout = QHBoxLayout()
        voice_rate_layout.addWidget(QLabel("语速:"))
        
        self.voice_rate = QSlider(Qt.Horizontal)
        self.voice_rate.setRange(50, 300)
        self.voice_rate.setValue(self.config["alert"]["voice_rate"])
        self.voice_rate_label = QLabel(str(self.config["alert"]["voice_rate"]))
        self.voice_rate.valueChanged.connect(
            lambda v: self.voice_rate_label.setText(str(v))
        )
        
        voice_rate_layout.addWidget(self.voice_rate)
        voice_rate_layout.addWidget(self.voice_rate_label)
        voice_layout.addLayout(voice_rate_layout)
        
        volume_layout = QHBoxLayout()
        volume_layout.addWidget(QLabel("音量:"))
        
        self.voice_volume = QSlider(Qt.Horizontal)
        self.voice_volume.setRange(0, 100)
        self.voice_volume.setValue(int(self.config["alert"]["voice_volume"] * 100))
        self.voice_volume_label = QLabel(f"{int(self.config['alert']['voice_volume'] * 100)}%")
        self.voice_volume.valueChanged.connect(
            lambda v: self.voice_volume_label.setText(f"{v}%")
        )
        
        volume_layout.addWidget(self.voice_volume)
        volume_layout.addWidget(self.voice_volume_label)
        voice_layout.addLayout(volume_layout)
        
        layout.addWidget(voice_group)
        
        visual_group = QGroupBox("👁 视觉提醒")
        visual_layout = QVBoxLayout(visual_group)
        
        self.visual_enabled = QCheckBox("启用视觉提醒（界面高亮）")
        self.visual_enabled.setChecked(self.config["alert"]["visual_enabled"])
        visual_layout.addWidget(self.visual_enabled)
        
        layout.addWidget(visual_group)
        layout.addStretch()
        
        return widget
    
    def _create_display_tab(self) -> Any:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(15)
        
        landmarks_group = QGroupBox("📍 标记显示")
        landmarks_layout = QVBoxLayout(landmarks_group)
        
        self.show_landmarks = QCheckBox("显示骨骼关键点")
        self.show_landmarks.setChecked(self.config["display"]["show_landmarks"])
        landmarks_layout.addWidget(self.show_landmarks)
        
        self.show_eye_contours = QCheckBox("显示眼部轮廓")
        self.show_eye_contours.setChecked(self.config["display"]["show_eye_contours"])
        landmarks_layout.addWidget(self.show_eye_contours)
        
        self.show_mouth_contour = QCheckBox("显示嘴部轮廓")
        self.show_mouth_contour.setChecked(self.config["display"]["show_mouth_contour"])
        landmarks_layout.addWidget(self.show_mouth_contour)
        
        layout.addWidget(landmarks_group)
        
        camera_group = QGroupBox("📷 摄像头设置")
        camera_layout = QFormLayout(camera_group)
        
        self.camera_index = QSpinBox()
        self.camera_index.setRange(0, 10)
        self.camera_index.setValue(self.config["display"]["camera_index"])
        camera_layout.addRow("摄像头索引:", self.camera_index)
        
        layout.addWidget(camera_group)
        layout.addStretch()
        
        return widget
    
    def _reset_to_default(self):
        default = self._get_default_config()
        
        self.ear_threshold.setValue(default["detection"]["ear_threshold"])
        self.mar_threshold.setValue(default["detection"]["mar_threshold"])
        self.head_tilt_threshold.setValue(default["detection"]["head_tilt_threshold"])
        self.head_yaw_threshold.setValue(default["detection"]["head_yaw_threshold"])
        self.head_pitch_threshold.setValue(default["detection"]["head_pitch_threshold"])
        
        self.cooldown_period.setValue(default["alert"]["cooldown_period"])
        self.voice_enabled.setChecked(default["alert"]["voice_enabled"])
        self.visual_enabled.setChecked(default["alert"]["visual_enabled"])
        self.voice_rate.setValue(default["alert"]["voice_rate"])
        self.voice_volume.setValue(int(default["alert"]["voice_volume"] * 100))
        
        self.show_landmarks.setChecked(default["display"]["show_landmarks"])
        self.show_eye_contours.setChecked(default["display"]["show_eye_contours"])
        self.show_mouth_contour.setChecked(default["display"]["show_mouth_contour"])
        self.camera_index.setValue(default["display"]["camera_index"])
    
    def _save_and_accept(self):
        self.config = {
            "detection": {
                "ear_threshold": self.ear_threshold.value(),
                "mar_threshold": self.mar_threshold.value(),
                "head_tilt_threshold": self.head_tilt_threshold.value(),
                "head_yaw_threshold": self.head_yaw_threshold.value(),
                "head_pitch_threshold": self.head_pitch_threshold.value(),
                "forward_head_threshold": 0.08
            },
            "alert": {
                "cooldown_period": self.cooldown_period.value(),
                "voice_enabled": self.voice_enabled.isChecked(),
                "visual_enabled": self.visual_enabled.isChecked(),
                "voice_rate": self.voice_rate.value(),
                "voice_volume": self.voice_volume.value() / 100.0
            },
            "display": {
                "show_landmarks": self.show_landmarks.isChecked(),
                "show_eye_contours": self.show_eye_contours.isChecked(),
                "show_mouth_contour": self.show_mouth_contour.isChecked(),
                "camera_index": self.camera_index.value()
            }
        }
        self.accept()
    
    def get_config(self) -> Dict:
        return self.config
