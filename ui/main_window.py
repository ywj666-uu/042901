import sys
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Callable

from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QToolBar, QAction, QStatusBar, QSplitter, QMessageBox,
                             QFileDialog, QMenu, QTabWidget, QLabel)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QSize
from PyQt5.QtGui import QFont, QIcon, QColor

from services import (
    ServiceFactory, ServiceConfig, DetectionCoordinator,
    EventBus, EventType, Event, global_event_bus
)
from .video_widget import VideoWidget
from .status_widget import StatusWidget
from .settings_dialog import SettingsDialog


class SignalBridge(QObject):
    frame_ready = pyqtSignal(object)
    metrics_ready = pyqtSignal(dict)
    alert_signal = pyqtSignal(str, str)
    state_changed = pyqtSignal(str, dict)


class MainWindow(QMainWindow):
    def __init__(self, event_bus: Optional[EventBus] = None):
        super().__init__()
        
        self._event_bus = event_bus or global_event_bus
        self._service_factory: Optional[ServiceFactory] = None
        self._coordinator: Optional[DetectionCoordinator] = None
        self._signal_bridge = SignalBridge()
        
        self._is_detecting = False
        self._is_paused = False
        
        self._config = self._get_default_config()
        
        self._init_signal_connections()
        self._subscribe_to_event_bus()
        self._init_ui()
        self._init_menu()
        self._init_toolbar()
        self._init_statusbar()
    
    def _get_default_config(self) -> ServiceConfig:
        return ServiceConfig(
            camera_index=0,
            camera_width=1280,
            camera_height=720,
            camera_fps=30,
            ear_threshold=0.25,
            mar_threshold=0.6,
            head_tilt_threshold=15.0,
            head_yaw_threshold=20.0,
            head_pitch_threshold=25.0,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
            alert_cooldown=5.0,
            voice_enabled=True,
            visual_enabled=True,
            voice_rate=150,
            voice_volume=0.8,
            show_landmarks=True,
            show_eye_contours=True,
            show_mouth_contour=True,
            show_status_overlay=True
        )
    
    def _init_signal_connections(self):
        self._signal_bridge.frame_ready.connect(self._on_frame_ready)
        self._signal_bridge.metrics_ready.connect(self._on_metrics_ready)
        self._signal_bridge.alert_signal.connect(self._on_alert)
        self._signal_bridge.state_changed.connect(self._on_state_changed)
    
    def _subscribe_to_event_bus(self):
        def on_frame_ready(event: Event):
            self._signal_bridge.frame_ready.emit(event.data)
        
        def on_metrics_ready(event: Event):
            self._signal_bridge.metrics_ready.emit(event.data)
        
        def on_alert(event: Event):
            if event.data:
                self._signal_bridge.alert_signal.emit(
                    event.data.get("message", ""),
                    event.data.get("type", "warning")
                )
        
        def on_state_changed(event: Event):
            if event.data:
                self._signal_bridge.state_changed.emit(
                    event.data.get("state", ""),
                    event.data.get("details", {})
                )
        
        self._event_bus.subscribe(EventType.FRAME_READY, on_frame_ready)
        self._event_bus.subscribe(EventType.METRICS_READY, on_metrics_ready)
        self._event_bus.subscribe(EventType.ALERT, on_alert)
        self._event_bus.subscribe(EventType.STATE_CHANGED, on_state_changed)
    
    def _init_ui(self):
        self.setWindowTitle("智能坐姿矫正与专注度分析系统")
        self.setMinimumSize(1200, 800)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f0f2f5;
            }
            QMenuBar {
                background-color: #667eea;
                color: white;
                padding: 5px;
            }
            QMenuBar::item {
                padding: 5px 15px;
                background-color: transparent;
            }
            QMenuBar::item:selected {
                background-color: #5a6fd8;
            }
            QMenu {
                background-color: white;
                border: 1px solid #dee2e6;
            }
            QMenu::item {
                padding: 8px 25px;
            }
            QMenu::item:selected {
                background-color: #667eea;
                color: white;
            }
            QToolBar {
                background-color: #ffffff;
                border: none;
                border-bottom: 1px solid #dee2e6;
                padding: 5px;
            }
            QToolBar::separator {
                background-color: #dee2e6;
                width: 1px;
                margin: 5px 10px;
            }
            QStatusBar {
                background-color: #ffffff;
                color: #667eea;
                border-top: 1px solid #dee2e6;
            }
        """)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        splitter = QSplitter(Qt.Horizontal)
        
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setSpacing(10)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        self.video_widget = VideoWidget()
        left_layout.addWidget(self.video_widget)
        
        splitter.addWidget(left_widget)
        
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setSpacing(10)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        self.status_widget = StatusWidget()
        right_layout.addWidget(self.status_widget)
        
        splitter.addWidget(right_widget)
        
        splitter.setSizes([700, 400])
        
        main_layout.addWidget(splitter)
    
    def _init_menu(self):
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu("文件(&F)")
        
        start_action = QAction("开始检测(&S)", self)
        start_action.setShortcut("Ctrl+S")
        start_action.triggered.connect(self._start_detection)
        file_menu.addAction(start_action)
        
        pause_action = QAction("暂停检测(&P)", self)
        pause_action.setShortcut("Ctrl+P")
        pause_action.triggered.connect(self._pause_detection)
        pause_action.setEnabled(False)
        self.pause_action = pause_action
        file_menu.addAction(pause_action)
        
        stop_action = QAction("停止检测(&T)", self)
        stop_action.setShortcut("Ctrl+T")
        stop_action.triggered.connect(self._stop_detection)
        stop_action.setEnabled(False)
        self.stop_action = stop_action
        file_menu.addAction(stop_action)
        
        file_menu.addSeparator()
        
        reset_action = QAction("重置会话(&R)", self)
        reset_action.setShortcut("Ctrl+R")
        reset_action.triggered.connect(self._reset_session)
        file_menu.addAction(reset_action)
        
        report_action = QAction("生成报告(&G)", self)
        report_action.setShortcut("Ctrl+G")
        report_action.triggered.connect(self._generate_report)
        file_menu.addAction(report_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("退出(&X)", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        settings_menu = menubar.addMenu("设置(&E)")
        
        config_action = QAction("检测设置(&C)", self)
        config_action.setShortcut("F5")
        config_action.triggered.connect(self._show_settings)
        settings_menu.addAction(config_action)
        
        help_menu = menubar.addMenu("帮助(&H)")
        
        about_action = QAction("关于(&A)", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _init_toolbar(self):
        toolbar = self.addToolBar("主工具栏")
        toolbar.setMovable(False)
        
        self.start_btn_action = QAction("▶ 开始", self)
        self.start_btn_action.triggered.connect(self._start_detection)
        toolbar.addAction(self.start_btn_action)
        
        self.pause_btn_action = QAction("⏸ 暂停", self)
        self.pause_btn_action.triggered.connect(self._pause_detection)
        self.pause_btn_action.setEnabled(False)
        toolbar.addAction(self.pause_btn_action)
        
        toolbar.addSeparator()
        
        reset_action = QAction("🔄 重置", self)
        reset_action.triggered.connect(self._reset_session)
        toolbar.addAction(reset_action)
        
        report_action = QAction("📊 报告", self)
        report_action.triggered.connect(self._generate_report)
        toolbar.addAction(report_action)
        
        toolbar.addSeparator()
        
        settings_action = QAction("⚙ 设置", self)
        settings_action.triggered.connect(self._show_settings)
        toolbar.addAction(settings_action)
    
    def _init_statusbar(self):
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        
        self.detection_status_label = QLabel("状态: 未开始")
        self.detection_status_label.setFont(QFont("Microsoft YaHei", 10))
        self.statusbar.addWidget(self.detection_status_label)
        
        self.statusbar.addPermanentWidget(QLabel(" "))
    
    def _start_detection(self):
        if self._is_detecting:
            return
        
        self._service_factory = ServiceFactory(self._config, self._event_bus)
        self._coordinator = self._service_factory.create_coordinator()
        
        self._coordinator.start()
        
        self._is_detecting = True
        self._is_paused = False
        
        self._update_ui_state(True)
        self.detection_status_label.setText("状态: 检测中")
        self.detection_status_label.setStyleSheet("color: #28a745; font-weight: bold;")
    
    def _pause_detection(self):
        if not self._is_detecting or not self._coordinator:
            return
        
        if self._is_paused:
            self._coordinator.resume()
            self._is_paused = False
            self.pause_btn_action.setText("⏸ 暂停")
            self.pause_action.setText("暂停检测(&P)")
            self.detection_status_label.setText("状态: 检测中")
            self.detection_status_label.setStyleSheet("color: #28a745; font-weight: bold;")
        else:
            self._coordinator.pause()
            self._is_paused = True
            self.pause_btn_action.setText("▶ 继续")
            self.pause_action.setText("继续检测(&P)")
            self.detection_status_label.setText("状态: 已暂停")
            self.detection_status_label.setStyleSheet("color: #ffc107; font-weight: bold;")
    
    def _stop_detection(self):
        if not self._is_detecting:
            return
        
        if self._coordinator:
            self._coordinator.stop()
        
        self._is_detecting = False
        self._is_paused = False
        
        self._update_ui_state(False)
        self.video_widget.clear()
        self.detection_status_label.setText("状态: 已停止")
        self.detection_status_label.setStyleSheet("color: #dc3545; font-weight: bold;")
    
    def _update_ui_state(self, detecting: bool):
        self.start_btn_action.setEnabled(not detecting)
        self.pause_btn_action.setEnabled(detecting)
        self.pause_action.setEnabled(detecting)
        self.stop_action.setEnabled(detecting)
        
        if not detecting:
            self.pause_btn_action.setText("⏸ 暂停")
            self.pause_action.setText("暂停检测(&P)")
    
    def _reset_session(self):
        if self._coordinator:
            self._coordinator.reset_session()
        
        self.status_widget.reset()
        
        QMessageBox.information(self, "提示", "会话已重置")
    
    def _generate_report(self):
        if self._coordinator:
            report_path = self._coordinator.save_report()
            
            if report_path and os.path.exists(report_path):
                QMessageBox.information(
                    self,
                    "报告生成成功",
                    f"报告已保存至:\n{report_path}\n\n请在浏览器中打开查看。"
                )
                
                import webbrowser
                webbrowser.open(f"file:///{report_path}")
            else:
                QMessageBox.warning(self, "警告", "没有数据可生成报告")
        else:
            QMessageBox.warning(self, "警告", "请先开始检测")
    
    def _show_settings(self):
        dialog_config = {
            "detection": {
                "ear_threshold": self._config.ear_threshold,
                "mar_threshold": self._config.mar_threshold,
                "head_tilt_threshold": self._config.head_tilt_threshold,
                "head_yaw_threshold": self._config.head_yaw_threshold,
                "head_pitch_threshold": self._config.head_pitch_threshold,
                "forward_head_threshold": 0.08
            },
            "alert": {
                "cooldown_period": self._config.alert_cooldown,
                "voice_enabled": self._config.voice_enabled,
                "visual_enabled": self._config.visual_enabled,
                "voice_rate": self._config.voice_rate,
                "voice_volume": self._config.voice_volume
            },
            "display": {
                "show_landmarks": self._config.show_landmarks,
                "show_eye_contours": self._config.show_eye_contours,
                "show_mouth_contour": self._config.show_mouth_contour,
                "camera_index": self._config.camera_index
            }
        }
        
        dialog = SettingsDialog(self, dialog_config)
        
        if dialog.exec_() == SettingsDialog.Accepted:
            new_config = dialog.get_config()
            
            self._config.ear_threshold = new_config["detection"]["ear_threshold"]
            self._config.mar_threshold = new_config["detection"]["mar_threshold"]
            self._config.head_tilt_threshold = new_config["detection"]["head_tilt_threshold"]
            self._config.head_yaw_threshold = new_config["detection"]["head_yaw_threshold"]
            self._config.head_pitch_threshold = new_config["detection"]["head_pitch_threshold"]
            self._config.alert_cooldown = new_config["alert"]["cooldown_period"]
            self._config.voice_enabled = new_config["alert"]["voice_enabled"]
            self._config.show_landmarks = new_config["display"]["show_landmarks"]
            self._config.show_eye_contours = new_config["display"]["show_eye_contours"]
            self._config.show_mouth_contour = new_config["display"]["show_mouth_contour"]
            self._config.camera_index = new_config["display"]["camera_index"]
            
            if self._coordinator:
                self._coordinator.set_alert_cooldown(self._config.alert_cooldown)
            
            QMessageBox.information(self, "设置已保存", "设置已更新，新设置将在下次启动时生效")
    
    def _show_about(self):
        QMessageBox.about(
            self,
            "关于",
            "智能坐姿矫正与专注度分析系统\n\n"
            "版本: 3.0.0 (依赖注入架构)\n\n"
            "功能:\n"
            "• 实时面部关键点检测\n"
            "• 身体骨骼姿态检测\n"
            "• 疲劳状态检测（打哈欠、闭眼）\n"
            "• 不良坐姿检测（低头、歪头）\n"
            "• 专注度分析\n"
            "• 语音提醒\n"
            "• 每日健康报告\n\n"
            "架构: 依赖注入 + EventBus\n"
            "• ServiceFactory - 服务工厂\n"
            "• EventBus - 事件总线\n"
            "• DetectionCoordinator - 依赖注入协调器\n"
            "• 接口抽象: IVideoCaptureService, IDetectionService 等\n\n"
            "技术栈:\n"
            "• Python + PyQt5\n"
            "• OpenCV\n"
            "• MediaPipe"
        )
    
    def _on_frame_ready(self, frame: Any):
        self.video_widget.set_frame(frame)
    
    def _on_metrics_ready(self, metrics: Dict):
        fatigue = metrics.get("fatigue", {})
        posture = metrics.get("posture", {})
        focus = metrics.get("focus", {})
        
        if focus:
            focus_score = focus.get("focus_score", 0.0)
            focus_level = self._get_focus_level(focus_score)
            self.status_widget.update_focus_status(focus_score, focus_level)
        
        if posture:
            posture_score = posture.get("posture_score", 0.0)
            posture_level = self._get_posture_level(posture_score)
            issues = posture.get("current_issues", [])
            self.status_widget.update_posture_status(posture_score, posture_level, issues)
        
        if fatigue:
            fatigue_score = fatigue.get("fatigue_score", 0.0)
            fatigue_level = self._get_fatigue_level(fatigue_score)
            self.status_widget.update_fatigue_status(fatigue_score, fatigue_level)
        
        ear = metrics.get("ear", {"avg_ear": 0.0})
        self.status_widget.update_details(
            ear=ear.get("avg_ear", 0.0),
            mar=metrics.get("mar", 0.0),
            head_tilt=posture.get("head_tilt", 0.0),
            head_yaw=posture.get("head_yaw", 0.0),
            head_pitch=posture.get("head_pitch", 0.0),
            blink_count=fatigue.get("eye_blink_count", 0),
            yawn_count=fatigue.get("yawn_count", 0),
            distract_count=focus.get("distracted_count", 0),
            bad_posture_count=posture.get("bad_posture_count", 0)
        )
        
        if focus:
            self.status_widget.update_time_stats(
                focus_duration=focus.get("focus_duration", 0.0),
                distracted_duration=focus.get("distracted_duration", 0.0)
            )
    
    def _on_alert(self, message: str, alert_type: str):
        self.status_widget.show_alert(message, alert_type)
    
    def _on_state_changed(self, state: str, details: Dict):
        pass
    
    def _get_focus_level(self, score: float) -> str:
        if score >= 0.8:
            return "高度专注"
        elif score >= 0.6:
            return "专注"
        elif score >= 0.4:
            return "一般"
        elif score >= 0.2:
            return "分心"
        else:
            return "严重分心"
    
    def _get_posture_level(self, score: float) -> str:
        if score >= 0.85:
            return "优秀"
        elif score >= 0.7:
            return "良好"
        elif score >= 0.5:
            return "一般"
        elif score >= 0.3:
            return "较差"
        else:
            return "很差"
    
    def _get_fatigue_level(self, score: float) -> str:
        if score < 0.2:
            return "清醒"
        elif score < 0.4:
            return "轻微疲劳"
        elif score < 0.6:
            return "中度疲劳"
        elif score < 0.8:
            return "重度疲劳"
        else:
            return "极度疲劳"
    
    def closeEvent(self, event):
        if self._is_detecting and self._coordinator:
            reply = QMessageBox.question(
                self,
                "确认退出",
                "检测正在进行中，确定要退出吗？\n\n当前会话数据将自动保存。",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                event.ignore()
                return
            
            self._coordinator.stop()
        
        event.accept()
