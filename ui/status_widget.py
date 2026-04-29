import time
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QProgressBar, QGroupBox, QGridLayout, QFrame)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QColor
from typing import Optional, Dict, Any, List


class StatusBar(QProgressBar):
    def __init__(self, parent: Any = None, show_percentage: bool = True):
        super().__init__(parent)
        self._show_percentage = show_percentage
        self.setRange(0, 100)
        self.setValue(0)
        self.setTextVisible(show_percentage)
        self.setMinimumHeight(20)
        self.setMaximumHeight(25)
        self._color = (0, 255, 0)
        self._update_style()
    
    def set_value(self, value: float):
        percentage = int(value * 100)
        self.setValue(percentage)
        
        if percentage >= 70:
            self._color = (40, 167, 69)
        elif percentage >= 50:
            self._color = (255, 193, 7)
        else:
            self._color = (220, 53, 69)
        
        self._update_style()
    
    def _update_style(self):
        r, g, b = self._color
        self.setStyleSheet(f"""
            QProgressBar {{
                border: none;
                border-radius: 10px;
                background-color: #e9ecef;
                text-align: center;
                font-weight: bold;
            }}
            QProgressBar::chunk {{
                border-radius: 10px;
                background-color: rgb({r}, {g}, {b});
            }}
        """)


class StatusCard(QFrame):
    def __init__(self, title: str, icon: str = "", parent: Any = None):
        super().__init__(parent)
        self.setFrameStyle(QFrame.StyledPanel)
        self.setStyleSheet("""
            StatusCard {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                border-radius: 15px;
            }
        """)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        title_layout = QHBoxLayout()
        self.title_label = QLabel(f"{icon} {title}")
        self.title_label.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        self.title_label.setStyleSheet("color: #333333;")
        title_layout.addWidget(self.title_label)
        title_layout.addStretch()
        
        self.value_label = QLabel("--")
        self.value_label.setFont(QFont("Microsoft YaHei", 16, QFont.Bold))
        self.value_label.setStyleSheet("color: #667eea;")
        title_layout.addWidget(self.value_label)
        
        layout.addLayout(title_layout)
        
        self.progress_bar = StatusBar()
        layout.addWidget(self.progress_bar)
        
        self.info_label = QLabel("")
        self.info_label.setFont(QFont("Microsoft YaHei", 9))
        self.info_label.setStyleSheet("color: #6c757d;")
        layout.addWidget(self.info_label)
    
    def update_status(self, score: float, value_text: str = "", info_text: str = ""):
        self.progress_bar.set_value(score)
        if value_text:
            self.value_label.setText(value_text)
        if info_text:
            self.info_label.setText(info_text)


class AlertLabel(QLabel):
    def __init__(self, parent: Any = None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        self.setMinimumHeight(40)
        self._hide_timer = QTimer(self)
        self._hide_timer.timeout.connect(self.hide_alert)
        self._is_visible = False
        self.hide()
    
    def show_alert(self, message: str, alert_type: str = "warning", duration: int = 3000):
        if alert_type == "warning":
            bg_color = "#fff3cd"
            text_color = "#856404"
            border_color = "#ffeaa7"
        elif alert_type == "error":
            bg_color = "#f8d7da"
            text_color = "#721c24"
            border_color = "#f5c6cb"
        elif alert_type == "success":
            bg_color = "#d4edda"
            text_color = "#155724"
            border_color = "#c3e6cb"
        else:
            bg_color = "#cce5ff"
            text_color = "#004085"
            border_color = "#b8daff"
        
        self.setStyleSheet(f"""
            AlertLabel {{
                background-color: {bg_color};
                color: {text_color};
                border: 2px solid {border_color};
                border-radius: 10px;
                padding: 5px;
            }}
        """)
        
        self.setText(message)
        self.show()
        self._is_visible = True
        
        if duration > 0:
            self._hide_timer.start(duration)
    
    def hide_alert(self):
        self.hide()
        self._is_visible = False
        self._hide_timer.stop()


class StatusWidget(QWidget):
    def __init__(self, parent: Any = None):
        super().__init__(parent)
        self._init_ui()
        
        self._start_time = time.time()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update_elapsed_time)
        self._timer.start(1000)
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(10, 10, 10, 10)
        
        self.alert_label = AlertLabel()
        layout.addWidget(self.alert_label)
        
        time_group = QGroupBox("⏱ 会话统计")
        time_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #667eea;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #f8f9ff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #667eea;
            }
        """)
        
        time_layout = QGridLayout(time_group)
        time_layout.setSpacing(10)
        
        self.elapsed_label = self._create_stat_label("运行时间", "00:00:00")
        self.focus_label = self._create_stat_label("专注时长", "00:00:00")
        self.distract_label = self._create_stat_label("分心时长", "00:00:00")
        
        time_layout.addLayout(self.elapsed_label, 0, 0)
        time_layout.addLayout(self.focus_label, 0, 1)
        time_layout.addLayout(self.distract_label, 0, 2)
        
        layout.addWidget(time_group)
        
        self.focus_card = StatusCard("专注度", "🎯")
        layout.addWidget(self.focus_card)
        
        self.posture_card = StatusCard("坐姿", "💺")
        layout.addWidget(self.posture_card)
        
        self.fatigue_card = StatusCard("疲劳度", "😴")
        layout.addWidget(self.fatigue_card)
        
        details_group = QGroupBox("📊 详细信息")
        details_group.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                border: 2px solid #16213e;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #f8f9fa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #16213e;
            }
        """)
        
        details_layout = QGridLayout(details_group)
        details_layout.setSpacing(8)
        
        self.ear_label = self._create_detail_label("眼部纵横比 (EAR)", "--")
        self.mar_label = self._create_detail_label("嘴部纵横比 (MAR)", "--")
        self.head_tilt_label = self._create_detail_label("头部倾斜", "--")
        self.head_yaw_label = self._create_detail_label("头部转向", "--")
        self.head_pitch_label = self._create_detail_label("头部俯仰", "--")
        self.blink_label = self._create_detail_label("眨眼次数", "0")
        self.yawn_label = self._create_detail_label("打哈欠次数", "0")
        self.distract_count_label = self._create_detail_label("分心次数", "0")
        self.bad_posture_label = self._create_detail_label("不良坐姿次数", "0")
        
        details_layout.addLayout(self.ear_label, 0, 0)
        details_layout.addLayout(self.mar_label, 0, 1)
        details_layout.addLayout(self.head_tilt_label, 1, 0)
        details_layout.addLayout(self.head_yaw_label, 1, 1)
        details_layout.addLayout(self.head_pitch_label, 2, 0)
        details_layout.addLayout(self.blink_label, 2, 1)
        details_layout.addLayout(self.yawn_label, 3, 0)
        details_layout.addLayout(self.distract_count_label, 3, 1)
        details_layout.addLayout(self.bad_posture_label, 4, 0)
        
        layout.addWidget(details_group)
        
        layout.addStretch()
    
    def _create_stat_label(self, title: str, value: str) -> Any:
        layout = QVBoxLayout()
        layout.setSpacing(2)
        
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 9))
        title_label.setStyleSheet("color: #6c757d;")
        title_label.setAlignment(Qt.AlignCenter)
        
        value_label = QLabel(value)
        value_label.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        value_label.setStyleSheet("color: #667eea;")
        value_label.setAlignment(Qt.AlignCenter)
        
        layout.addWidget(title_label)
        layout.addWidget(value_label)
        
        return layout
    
    def _create_detail_label(self, title: str, value: str) -> Any:
        layout = QHBoxLayout()
        layout.setSpacing(10)
        
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 9))
        title_label.setStyleSheet("color: #495057;")
        
        value_label = QLabel(value)
        value_label.setFont(QFont("Microsoft YaHei", 9, QFont.Bold))
        value_label.setStyleSheet("color: #667eea;")
        value_label.setAlignment(Qt.AlignRight)
        
        layout.addWidget(title_label)
        layout.addStretch()
        layout.addWidget(value_label)
        
        return layout
    
    def update_focus_status(self, score: float, level: str, info_text: str = ""):
        self.focus_card.update_status(score, level, info_text)
    
    def update_posture_status(self, score: float, level: str, issues: Optional[List] = None):
        info_text = " | ".join(issues) if issues else "坐姿正常"
        self.posture_card.update_status(score, level, info_text)
    
    def update_fatigue_status(self, score: float, level: str):
        self.fatigue_card.update_status(1.0 - score, level, f"疲劳度: {int(score * 100)}%")
    
    def update_details(self, 
                       ear: float = 0.0,
                       mar: float = 0.0,
                       head_tilt: float = 0.0,
                       head_yaw: float = 0.0,
                       head_pitch: float = 0.0,
                       blink_count: int = 0,
                       yawn_count: int = 0,
                       distract_count: int = 0,
                       bad_posture_count: int = 0):
        self._update_label_value(self.ear_label, f"{ear:.3f}")
        self._update_label_value(self.mar_label, f"{mar:.3f}")
        self._update_label_value(self.head_tilt_label, f"{head_tilt:.1f}°")
        self._update_label_value(self.head_yaw_label, f"{head_yaw:.1f}°")
        self._update_label_value(self.head_pitch_label, f"{head_pitch:.1f}°")
        self._update_label_value(self.blink_label, str(blink_count))
        self._update_label_value(self.yawn_label, str(yawn_count))
        self._update_label_value(self.distract_count_label, str(distract_count))
        self._update_label_value(self.bad_posture_label, str(bad_posture_count))
    
    def _update_label_value(self, layout: Any, value: str):
        if layout and layout.count() > 0:
            value_label = layout.itemAt(layout.count() - 1).widget()
            if value_label:
                value_label.setText(value)
    
    def _update_label_text(self, layout: Any, text: str, is_title: bool = False):
        if layout and layout.count() > 0:
            idx = 0 if is_title else 1
            label = layout.itemAt(idx).widget()
            if label:
                label.setText(text)
    
    def update_time_stats(self, 
                          focus_duration: float = 0.0,
                          distracted_duration: float = 0.0):
        self._update_label_text(self.focus_label, self._format_duration(focus_duration), False)
        self._update_label_text(self.distract_label, self._format_duration(distracted_duration), False)
    
    def _update_elapsed_time(self):
        elapsed = time.time() - self._start_time
        self._update_label_text(self.elapsed_label, self._format_duration(elapsed), False)
    
    def _format_duration(self, seconds: float) -> str:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    
    def show_alert(self, message: str, alert_type: str = "warning"):
        self.alert_label.show_alert(message, alert_type)
    
    def reset(self):
        self._start_time = time.time()
        self.focus_card.update_status(1.0, "高度专注", "开始新会话")
        self.posture_card.update_status(1.0, "优秀", "坐姿正常")
        self.fatigue_card.update_status(1.0, "清醒", "疲劳度: 0%")
