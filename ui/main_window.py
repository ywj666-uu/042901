import cv2
import numpy as np
import sys
import os
import threading
from datetime import datetime
from pathlib import Path

from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QToolBar, QAction, QStatusBar, QSplitter, QMessageBox,
                             QFileDialog, QMenu, QTabWidget, QLabel)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QIcon, QColor

from core import PoseDetector, FaceDetector, FatigueDetector, PostureDetector, FocusAnalyzer
from utils import VoiceAlert, ReportGenerator
from .video_widget import VideoWidget
from .status_widget import StatusWidget
from .settings_dialog import SettingsDialog


class DetectionWorker(QObject):
    frame_ready = pyqtSignal(np.ndarray)
    metrics_ready = pyqtSignal(dict)
    alert_signal = pyqtSignal(str, str)
    
    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self._running = False
        self._paused = False
        self._frame_lock = threading.Lock()
        
        self.face_detector = FaceDetector(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.pose_detector = PoseDetector(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        self.fatigue_detector = FatigueDetector(
            ear_threshold=config["detection"]["ear_threshold"],
            mar_threshold=config["detection"]["mar_threshold"]
        )
        self.posture_detector = PostureDetector(
            head_tilt_threshold=config["detection"]["head_tilt_threshold"],
            head_yaw_threshold=config["detection"]["head_yaw_threshold"],
            head_pitch_threshold=config["detection"]["head_pitch_threshold"]
        )
        self.focus_analyzer = FocusAnalyzer()
        
        self.voice_alert = VoiceAlert(
            cooldown_period=config["alert"]["cooldown_period"],
            enabled=config["alert"]["voice_enabled"],
            voice_rate=config["alert"]["voice_rate"],
            voice_volume=config["alert"]["voice_volume"]
        )
        self.voice_alert.start()
        
        self.report_generator = ReportGenerator()
        self.report_generator.start_new_session()
        
        self.cap = None
        self.camera_index = config["display"]["camera_index"]
        
        self._last_alert_time = {
            "fatigue": 0,
            "posture": 0,
            "distraction": 0
        }
    
    def start(self):
        self._running = True
        self._paused = False
        self._start_camera()
        
        self.detection_thread = threading.Thread(target=self._detection_loop, daemon=True)
        self.detection_thread.start()
    
    def stop(self):
        self._running = False
        if self.cap and self.cap.isOpened():
            self.cap.release()
        self.voice_alert.stop()
        
        if self.report_generator.current_session:
            self.report_generator.end_current_session()
            self.report_generator.save_session_json()
    
    def pause(self):
        self._paused = True
    
    def resume(self):
        self._paused = False
    
    def _start_camera(self):
        if self.cap:
            self.cap.release()
        
        self.cap = cv2.VideoCapture(self.camera_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
    
    def _detection_loop(self):
        while self._running:
            if self._paused:
                import time
                time.sleep(0.1)
                continue
            
            if not self.cap or not self.cap.isOpened():
                import time
                time.sleep(0.5)
                self._start_camera()
                continue
            
            ret, frame = self.cap.read()
            if not ret:
                continue
            
            frame = cv2.flip(frame, 1)
            
            face_detected = self.face_detector.detect(frame)
            pose_detected = self.pose_detector.detect(frame)
            
            metrics = {
                "face_detected": face_detected,
                "pose_detected": pose_detected,
                "ear": {"left_ear": 0.0, "right_ear": 0.0, "avg_ear": 0.0},
                "mar": 0.0,
                "head_angles": {"pitch": 0.0, "yaw": 0.0, "roll": 0.0},
                "fatigue": {},
                "posture": {},
                "focus": {}
            }
            
            if face_detected:
                face_metrics = self.face_detector.get_all_metrics()
                metrics["ear"] = face_metrics["ear"]
                metrics["mar"] = face_metrics["mar"]
                metrics["head_angles"] = face_metrics["head_angles"]
                
                if self.config["display"]["show_eye_contours"]:
                    frame = self.face_detector.draw_eye_contours(frame)
                if self.config["display"]["show_mouth_contour"]:
                    frame = self.face_detector.draw_mouth_contour(frame)
                
                fatigue_metrics = self.fatigue_detector.update(
                    face_metrics["ear"]["avg_ear"],
                    face_metrics["mar"]
                )
                metrics["fatigue"] = fatigue_metrics
            
            pose_metrics = {}
            if pose_detected:
                pose_metrics = self.pose_detector.get_posture_metrics(frame.shape)
                
                if self.config["display"]["show_landmarks"]:
                    frame = self.pose_detector.draw_landmarks(frame)
            
            if face_detected:
                head_angles = (
                    metrics["head_angles"]["pitch"],
                    metrics["head_angles"]["yaw"],
                    metrics["head_angles"]["roll"]
                )
                
                posture_metrics = self.posture_detector.update(
                    head_angles,
                    pose_metrics if pose_metrics else {"forward_head_distance": 0.0, "shoulder_symmetry": 1.0}
                )
                metrics["posture"] = posture_metrics
            
            if metrics["fatigue"] and metrics["posture"]:
                focus_metrics = self.focus_analyzer.update(
                    metrics["fatigue"].get("is_eyes_closed", False),
                    metrics["fatigue"].get("is_yawning", False),
                    metrics["posture"].get("is_bad_posture", False),
                    metrics["fatigue"].get("fatigue_score", 0.0),
                    metrics["posture"].get("posture_score", 1.0)
                )
                metrics["focus"] = focus_metrics
                
                self.report_generator.update_session_data(
                    focus_score=focus_metrics.get("focus_score", 0.0),
                    fatigue_score=metrics["fatigue"].get("fatigue_score", 0.0),
                    posture_score=metrics["posture"].get("posture_score", 1.0),
                    focus_duration=focus_metrics.get("focus_duration", 0.0),
                    distracted_duration=focus_metrics.get("distracted_duration", 0.0),
                    distraction_count=focus_metrics.get("distracted_count", 0),
                    yawn_count=metrics["fatigue"].get("yawn_count", 0),
                    eye_blink_count=metrics["fatigue"].get("eye_blink_count", 0),
                    eyes_closed_total=metrics["fatigue"].get("eyes_closed_total", 0.0),
                    bad_posture_count=metrics["posture"].get("bad_posture_count", 0),
                    bad_posture_total=metrics["posture"].get("bad_posture_total", 0.0),
                    posture_issues={},
                    head_tilt=metrics["posture"].get("head_tilt", 0.0),
                    head_yaw=metrics["posture"].get("head_yaw", 0.0),
                    head_pitch=metrics["posture"].get("head_pitch", 0.0)
                )
                
                self._check_alerts(metrics)
            
            frame = self._draw_status_on_frame(frame, metrics)
            
            self.frame_ready.emit(frame.copy())
            self.metrics_ready.emit(metrics)
            
            import time
            time.sleep(0.03)
    
    def _check_alerts(self, metrics: dict):
        import time
        current_time = time.time()
        
        fatigue = metrics.get("fatigue", {})
        if fatigue.get("is_eyes_closed", False) or fatigue.get("is_yawning", False):
            if current_time - self._last_alert_time["fatigue"] > self.config["alert"]["cooldown_period"]:
                self._last_alert_time["fatigue"] = current_time
                if self.config["alert"]["voice_enabled"]:
                    self.voice_alert.alert_fatigue()
                if self.config["alert"]["visual_enabled"]:
                    message = "检测到疲劳！请休息一下"
                    self.alert_signal.emit(message, "warning")
        
        posture = metrics.get("posture", {})
        if posture.get("is_bad_posture", False):
            if current_time - self._last_alert_time["posture"] > self.config["alert"]["cooldown_period"]:
                self._last_alert_time["posture"] = current_time
                issues = posture.get("current_issues", [])
                if self.config["alert"]["voice_enabled"]:
                    self.voice_alert.alert_posture(issues)
                if self.config["alert"]["visual_enabled"]:
                    message = f"不良坐姿: {', '.join(issues)}" if issues else "请调整坐姿"
                    self.alert_signal.emit(message, "error")
        
        focus = metrics.get("focus", {})
        if focus.get("is_distracted", False):
            if current_time - self._last_alert_time["distraction"] > self.config["alert"]["cooldown_period"]:
                self._last_alert_time["distraction"] = current_time
                if self.config["alert"]["visual_enabled"]:
                    message = "检测到分心，请专注"
                    self.alert_signal.emit(message, "warning")
    
    def _draw_status_on_frame(self, frame: np.ndarray, metrics: dict) -> np.ndarray:
        h, w = frame.shape[:2]
        
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (300, 120), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
        
        fatigue = metrics.get("fatigue", {})
        posture = metrics.get("posture", {})
        focus = metrics.get("focus", {})
        
        face_detected = metrics.get("face_detected", False)
        pose_detected = metrics.get("pose_detected", False)
        
        status_color = (0, 255, 0) if (face_detected and pose_detected) else (0, 0, 255)
        status_text = "检测正常" if (face_detected and pose_detected) else "未检测到"
        cv2.putText(frame, f"状态: {status_text}", (20, 35), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)
        
        if metrics["ear"]["avg_ear"] > 0:
            cv2.putText(frame, f"EAR: {metrics['ear']['avg_ear']:.3f}", (20, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        cv2.putText(frame, f"MAR: {metrics['mar']:.3f}", (20, 80),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        if fatigue:
            fatigue_score = fatigue.get("fatigue_score", 0.0)
            fatigue_color = (0, 255, 0) if fatigue_score < 0.3 else (0, 0, 255)
            cv2.putText(frame, f"疲劳: {int(fatigue_score * 100)}%", (20, 100),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, fatigue_color, 1)
        
        return frame
    
    def reset_session(self):
        if self.report_generator.current_session:
            self.report_generator.end_current_session()
            self.report_generator.save_session_json()
        
        self.fatigue_detector.reset()
        self.posture_detector.reset()
        self.focus_analyzer.reset()
        self.report_generator.start_new_session()
        
        self._last_alert_time = {
            "fatigue": 0,
            "posture": 0,
            "distraction": 0
        }
    
    def save_report(self) -> str:
        if self.report_generator.current_session:
            self.report_generator.end_current_session()
            self.report_generator.save_session_json()
        
        return self.report_generator.save_report()
    
    def update_config(self, config: dict):
        self.config = config
        self.fatigue_detector.ear_threshold = config["detection"]["ear_threshold"]
        self.fatigue_detector.mar_threshold = config["detection"]["mar_threshold"]
        self.posture_detector.head_tilt_threshold = config["detection"]["head_tilt_threshold"]
        self.posture_detector.head_yaw_threshold = config["detection"]["head_yaw_threshold"]
        self.posture_detector.head_pitch_threshold = config["detection"]["head_pitch_threshold"]
        
        self.voice_alert.set_enabled(config["alert"]["voice_enabled"])
        self.voice_alert.set_cooldown(config["alert"]["cooldown_period"])
        self.voice_alert.set_voice_rate(config["alert"]["voice_rate"])
        self.voice_alert.set_voice_volume(config["alert"]["voice_volume"])
        
        if config["display"]["camera_index"] != self.camera_index:
            self.camera_index = config["display"]["camera_index"]
            self._start_camera()
    
    def get_current_stats(self) -> dict:
        return {
            "fatigue_detector": self.fatigue_detector,
            "posture_detector": self.posture_detector,
            "focus_analyzer": self.focus_analyzer
        }


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.config = self._get_default_config()
        self._init_ui()
        self._init_menu()
        self._init_toolbar()
        self._init_statusbar()
        
        self.detection_worker = None
        self._is_detecting = False
        self._is_paused = False
    
    def _get_default_config(self) -> dict:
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
        
        self.detection_worker = DetectionWorker(self.config)
        self.detection_worker.frame_ready.connect(self._on_frame_ready)
        self.detection_worker.metrics_ready.connect(self._on_metrics_ready)
        self.detection_worker.alert_signal.connect(self._on_alert)
        
        self.detection_worker.start()
        
        self._is_detecting = True
        self._is_paused = False
        
        self._update_ui_state(True)
        self.detection_status_label.setText("状态: 检测中")
        self.detection_status_label.setStyleSheet("color: #28a745; font-weight: bold;")
    
    def _pause_detection(self):
        if not self._is_detecting:
            return
        
        if self._is_paused:
            self.detection_worker.resume()
            self._is_paused = False
            self.pause_btn_action.setText("⏸ 暂停")
            self.pause_action.setText("暂停检测(&P)")
            self.detection_status_label.setText("状态: 检测中")
        else:
            self.detection_worker.pause()
            self._is_paused = True
            self.pause_btn_action.setText("▶ 继续")
            self.pause_action.setText("继续检测(&P)")
            self.detection_status_label.setText("状态: 已暂停")
            self.detection_status_label.setStyleSheet("color: #ffc107; font-weight: bold;")
    
    def _stop_detection(self):
        if not self._is_detecting:
            return
        
        if self.detection_worker:
            self.detection_worker.stop()
        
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
        if self.detection_worker:
            self.detection_worker.reset_session()
        
        self.status_widget.reset()
        
        QMessageBox.information(self, "提示", "会话已重置")
    
    def _generate_report(self):
        if self.detection_worker:
            report_path = self.detection_worker.save_report()
            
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
        dialog = SettingsDialog(self, self.config)
        
        if dialog.exec_() == SettingsDialog.Accepted:
            self.config = dialog.get_config()
            
            if self.detection_worker:
                self.detection_worker.update_config(self.config)
            
            QMessageBox.information(self, "设置已保存", "设置已更新，新设置将立即生效")
    
    def _show_about(self):
        QMessageBox.about(
            self,
            "关于",
            "智能坐姿矫正与专注度分析系统\n\n"
            "版本: 1.0.0\n\n"
            "功能:\n"
            "• 实时面部关键点检测\n"
            "• 身体骨骼姿态检测\n"
            "• 疲劳状态检测（打哈欠、闭眼）\n"
            "• 不良坐姿检测（低头、歪头）\n"
            "• 专注度分析\n"
            "• 语音提醒\n"
            "• 每日健康报告\n\n"
            "技术栈:\n"
            "• Python + PyQt5\n"
            "• OpenCV\n"
            "• MediaPipe"
        )
    
    def _on_frame_ready(self, frame: np.ndarray):
        self.video_widget.set_frame(frame)
    
    def _on_metrics_ready(self, metrics: dict):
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
        
        self.status_widget.update_details(
            ear=metrics["ear"].get("avg_ear", 0.0),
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
        if self._is_detecting and self.detection_worker:
            reply = QMessageBox.question(
                self,
                "确认退出",
                "检测正在进行中，确定要退出吗？\n\n当前会话数据将自动保存。",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                event.ignore()
                return
            
            self.detection_worker.stop()
        
        event.accept()
