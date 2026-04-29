import threading
import time
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass, field
from queue import Queue

from .video_capture_service import VideoCaptureService
from .detection_service import DetectionService, FaceDetectionResult, PoseDetectionResult
from .frame_drawing_service import FrameDrawingService, DrawingConfig
from .alert_service import AlertService, AlertConfig

from core import FatigueDetector, PostureDetector, FocusAnalyzer
from utils import ReportGenerator


@dataclass
class CoordinatorConfig:
    camera_index: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    camera_fps: int = 30
    
    ear_threshold: float = 0.25
    mar_threshold: float = 0.6
    head_tilt_threshold: float = 15.0
    head_yaw_threshold: float = 20.0
    head_pitch_threshold: float = 25.0
    
    alert_cooldown: float = 5.0
    voice_enabled: bool = True
    visual_enabled: bool = True
    
    show_landmarks: bool = True
    show_eye_contours: bool = True
    show_mouth_contour: bool = True


@dataclass
class DetectionMetrics:
    face_detected: bool = False
    pose_detected: bool = False
    
    ear: Dict[str, float] = field(default_factory=lambda: {
        "left_ear": 0.0, "right_ear": 0.0, "avg_ear": 0.0
    })
    mar: float = 0.0
    head_angles: Dict[str, float] = field(default_factory=lambda: {
        "pitch": 0.0, "yaw": 0.0, "roll": 0.0
    })
    
    fatigue: Dict[str, Any] = field(default_factory=dict)
    posture: Dict[str, Any] = field(default_factory=dict)
    focus: Dict[str, Any] = field(default_factory=dict)


class DetectionCoordinator:
    def __init__(self, config: Optional[CoordinatorConfig] = None):
        self.config = config or CoordinatorConfig()
        
        self._is_running = False
        self._is_paused = False
        self._lock = threading.Lock()
        
        self.frame_ready: Optional[Callable[[Any], None]] = None
        self.metrics_ready: Optional[Callable[[Dict], None]] = None
        self.alert_signal: Optional[Callable[[str, str], None]] = None
        
        self._video_service: Optional[VideoCaptureService] = None
        self._detection_service: Optional[DetectionService] = None
        self._drawing_service: Optional[FrameDrawingService] = None
        self._alert_service: Optional[AlertService] = None
        
        self._fatigue_detector: Optional[FatigueDetector] = None
        self._posture_detector: Optional[PostureDetector] = None
        self._focus_analyzer: Optional[FocusAnalyzer] = None
        self._report_generator: Optional[ReportGenerator] = None
        
        self._worker_thread: Optional[threading.Thread] = None
        
        self._last_alert_time: Dict[str, float] = {
            "fatigue": 0.0,
            "posture": 0.0,
            "distraction": 0.0
        }
    
    def _initialize_services(self):
        self._video_service = VideoCaptureService(
            camera_index=self.config.camera_index,
            width=self.config.camera_width,
            height=self.config.camera_height,
            fps=self.config.camera_fps
        )
        
        self._detection_service = DetectionService(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        drawing_config = DrawingConfig(
            show_face_landmarks=self.config.show_landmarks,
            show_pose_landmarks=self.config.show_landmarks,
            show_eye_contours=self.config.show_eye_contours,
            show_mouth_contour=self.config.show_mouth_contour
        )
        self._drawing_service = FrameDrawingService(drawing_config)
        
        alert_config = AlertConfig(
            cooldown_period=self.config.alert_cooldown,
            voice_enabled=self.config.voice_enabled,
            visual_enabled=self.config.visual_enabled
        )
        self._alert_service = AlertService(alert_config)
        
        self._fatigue_detector = FatigueDetector(
            ear_threshold=self.config.ear_threshold,
            mar_threshold=self.config.mar_threshold
        )
        
        self._posture_detector = PostureDetector(
            head_tilt_threshold=self.config.head_tilt_threshold,
            head_yaw_threshold=self.config.head_yaw_threshold,
            head_pitch_threshold=self.config.head_pitch_threshold
        )
        
        self._focus_analyzer = FocusAnalyzer()
        
        self._report_generator = ReportGenerator()
    
    def start(self) -> bool:
        with self._lock:
            if self._is_running:
                return True
            self._is_running = True
            self._is_paused = False
        
        self._initialize_services()
        self._detection_service.initialize()
        self._alert_service.start()
        self._report_generator.start_new_session()
        
        self._video_service.start()
        
        self._worker_thread = threading.Thread(target=self._detection_loop, daemon=True)
        self._worker_thread.start()
        
        return True
    
    def _detection_loop(self):
        while self._is_running:
            if self._is_paused:
                time.sleep(0.1)
                continue
            
            if not self._video_service:
                time.sleep(0.1)
                continue
            
            ret, frame = self._video_service.get_latest_frame()
            if not ret or frame is None:
                time.sleep(0.03)
                continue
            
            metrics = self._process_frame(frame)
            
            frame_with_drawings = self._draw_on_frame(frame, metrics)
            
            self._check_and_trigger_alerts(metrics)
            
            self._update_report_generator(metrics)
            
            if self.frame_ready:
                self.frame_ready(frame_with_drawings)
            
            if self.metrics_ready:
                self.metrics_ready(self._metrics_to_dict(metrics))
            
            time.sleep(0.03)
    
    def _process_frame(self, frame: Any) -> DetectionMetrics:
        metrics = DetectionMetrics()
        
        if self._detection_service is None:
            return metrics
        
        face_result = self._detection_service.detect_face(frame)
        metrics.face_detected = face_result.success
        metrics.ear = face_result.ear
        metrics.mar = face_result.mar
        metrics.head_angles = face_result.head_angles
        
        pose_result = self._detection_service.detect_pose(frame)
        metrics.pose_detected = pose_result.success
        
        if face_result.success and self._fatigue_detector:
            metrics.fatigue = self._fatigue_detector.update(
                face_result.ear["avg_ear"],
                face_result.mar
            )
        
        head_angles_tuple = (
            metrics.head_angles["pitch"],
            metrics.head_angles["yaw"],
            metrics.head_angles["roll"]
        )
        
        pose_metrics_data = pose_result.posture_metrics if pose_result.success else {
            "forward_head_distance": 0.0,
            "shoulder_symmetry": 1.0,
            "overall_posture_score": 1.0
        }
        
        if self._posture_detector:
            metrics.posture = self._posture_detector.update(
                head_angles_tuple,
                pose_metrics_data
            )
        
        if self._focus_analyzer:
            is_eyes_closed = metrics.fatigue.get("is_eyes_closed", False)
            is_yawning = metrics.fatigue.get("is_yawning", False)
            is_bad_posture = metrics.posture.get("is_bad_posture", False)
            fatigue_score = metrics.fatigue.get("fatigue_score", 0.0)
            posture_score = metrics.posture.get("posture_score", 1.0)
            
            metrics.focus = self._focus_analyzer.update(
                is_eyes_closed,
                is_yawning,
                is_bad_posture,
                fatigue_score,
                posture_score
            )
        
        return metrics
    
    def _draw_on_frame(self, frame: Any, metrics: DetectionMetrics) -> Any:
        if not self._drawing_service:
            return frame
        
        face_landmarks = None
        pose_landmarks = None
        
        if self._detection_service:
            face_result = self._detection_service.detect_face(frame)
            if face_result.success:
                face_landmarks = face_result.landmarks
            
            pose_result = self._detection_service.detect_pose(frame)
            if pose_result.success:
                pose_landmarks = pose_result.landmarks
        
        drawing_utils = self._detection_service.get_drawing_utils() if self._detection_service else None
        face_connections = self._detection_service.get_face_mesh_connections() if self._detection_service else None
        pose_connections = self._detection_service.get_pose_connections() if self._detection_service else None
        
        is_warning = (
            metrics.fatigue.get("is_eyes_closed", False) or
            metrics.fatigue.get("is_yawning", False) or
            metrics.posture.get("is_bad_posture", False)
        )
        
        warning_type = ""
        if metrics.posture.get("current_issues"):
            warning_type = ", ".join(metrics.posture["current_issues"])
        elif metrics.fatigue.get("is_eyes_closed", False):
            warning_type = "检测到闭眼"
        elif metrics.fatigue.get("is_yawning", False):
            warning_type = "检测到打哈欠"
        
        return self._drawing_service.draw_all(
            frame=frame,
            face_landmarks=face_landmarks,
            pose_landmarks=pose_landmarks,
            drawing_utils=drawing_utils,
            face_connections=face_connections,
            pose_connections=pose_connections,
            face_detected=metrics.face_detected,
            pose_detected=metrics.pose_detected,
            ear=metrics.ear["avg_ear"],
            mar=metrics.mar,
            fatigue_score=metrics.fatigue.get("fatigue_score", 0.0),
            is_warning=is_warning,
            warning_type=warning_type
        )
    
    def _check_and_trigger_alerts(self, metrics: DetectionMetrics):
        current_time = time.time()
        
        if not self._alert_service or not self.config.voice_enabled:
            return
        
        fatigue = metrics.fatigue
        if fatigue.get("is_eyes_closed", False) or fatigue.get("is_yawning", False):
            if current_time - self._last_alert_time["fatigue"] > self.config.alert_cooldown:
                self._last_alert_time["fatigue"] = current_time
                self._alert_service.alert_fatigue()
                
                if self.alert_signal:
                    self.alert_signal("检测到疲劳！请休息一下", "warning")
        
        posture = metrics.posture
        if posture.get("is_bad_posture", False):
            if current_time - self._last_alert_time["posture"] > self.config.alert_cooldown:
                self._last_alert_time["posture"] = current_time
                issues = posture.get("current_issues", [])
                self._alert_service.alert_posture(issues)
                
                if self.alert_signal:
                    issue_text = ", ".join(issues) if issues else "请调整坐姿"
                    self.alert_signal(f"不良坐姿: {issue_text}", "error")
        
        focus = metrics.focus
        if focus.get("is_distracted", False):
            if current_time - self._last_alert_time["distraction"] > self.config.alert_cooldown:
                self._last_alert_time["distraction"] = current_time
                if self.config.visual_enabled and self.alert_signal:
                    self.alert_signal("检测到分心，请专注", "warning")
    
    def _update_report_generator(self, metrics: DetectionMetrics):
        if not self._report_generator:
            return
        
        focus_score = metrics.focus.get("focus_score", 0.0)
        fatigue_score = metrics.fatigue.get("fatigue_score", 0.0)
        posture_score = metrics.posture.get("posture_score", 1.0)
        
        self._report_generator.update_session_data(
            focus_score=focus_score,
            fatigue_score=fatigue_score,
            posture_score=posture_score,
            focus_duration=metrics.focus.get("focus_duration", 0.0),
            distracted_duration=metrics.focus.get("distracted_duration", 0.0),
            distraction_count=metrics.focus.get("distracted_count", 0),
            yawn_count=metrics.fatigue.get("yawn_count", 0),
            eye_blink_count=metrics.fatigue.get("eye_blink_count", 0),
            eyes_closed_total=metrics.fatigue.get("eyes_closed_total", 0.0),
            bad_posture_count=metrics.posture.get("bad_posture_count", 0),
            bad_posture_total=metrics.posture.get("bad_posture_total", 0.0),
            head_tilt=metrics.posture.get("head_tilt", 0.0),
            head_yaw=metrics.posture.get("head_yaw", 0.0),
            head_pitch=metrics.posture.get("head_pitch", 0.0)
        )
    
    def _metrics_to_dict(self, metrics: DetectionMetrics) -> Dict:
        return {
            "face_detected": metrics.face_detected,
            "pose_detected": metrics.pose_detected,
            "ear": metrics.ear,
            "mar": metrics.mar,
            "head_angles": metrics.head_angles,
            "fatigue": metrics.fatigue,
            "posture": metrics.posture,
            "focus": metrics.focus
        }
    
    def stop(self):
        with self._lock:
            self._is_running = False
            self._is_paused = False
        
        if self._video_service:
            self._video_service.stop()
        
        if self._alert_service:
            self._alert_service.stop()
        
        if self._detection_service:
            self._detection_service.release()
        
        if self._report_generator and self._report_generator.current_session:
            self._report_generator.end_current_session()
            self._report_generator.save_session_json()
    
    def pause(self):
        self._is_paused = True
        if self._video_service:
            self._video_service.pause()
    
    def resume(self):
        self._is_paused = False
        if self._video_service:
            self._video_service.resume()
    
    def reset_session(self):
        if self._fatigue_detector:
            self._fatigue_detector.reset()
        
        if self._posture_detector:
            self._posture_detector.reset()
        
        if self._focus_analyzer:
            self._focus_analyzer.reset()
        
        if self._report_generator:
            if self._report_generator.current_session:
                self._report_generator.end_current_session()
                self._report_generator.save_session_json()
            self._report_generator.start_new_session()
        
        for key in self._last_alert_time:
            self._last_alert_time[key] = 0.0
        
        if self._alert_service:
            self._alert_service.reset_cooldown()
    
    def save_report(self) -> str:
        if self._report_generator:
            if self._report_generator.current_session:
                self._report_generator.end_current_session()
                self._report_generator.save_session_json()
            
            return self._report_generator.save_report()
        
        return ""
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        
        if self._drawing_service:
            self._drawing_service.update_config(
                show_face_landmarks=kwargs.get("show_landmarks", self.config.show_landmarks),
                show_pose_landmarks=kwargs.get("show_landmarks", self.config.show_landmarks),
                show_eye_contours=kwargs.get("show_eye_contours", self.config.show_eye_contours),
                show_mouth_contour=kwargs.get("show_mouth_contour", self.config.show_mouth_contour)
            )
        
        if self._alert_service:
            self._alert_service.update_config(
                cooldown_period=kwargs.get("alert_cooldown", self.config.alert_cooldown),
                voice_enabled=kwargs.get("voice_enabled", self.config.voice_enabled),
                visual_enabled=kwargs.get("visual_enabled", self.config.visual_enabled)
            )
        
        if self._fatigue_detector:
            self._fatigue_detector.ear_threshold = kwargs.get("ear_threshold", self.config.ear_threshold)
            self._fatigue_detector.mar_threshold = kwargs.get("mar_threshold", self.config.mar_threshold)
        
        if self._posture_detector:
            self._posture_detector.head_tilt_threshold = kwargs.get("head_tilt_threshold", self.config.head_tilt_threshold)
            self._posture_detector.head_yaw_threshold = kwargs.get("head_yaw_threshold", self.config.head_yaw_threshold)
            self._posture_detector.head_pitch_threshold = kwargs.get("head_pitch_threshold", self.config.head_pitch_threshold)
    
    def is_running(self) -> bool:
        return self._is_running and not self._is_paused
    
    def is_paused(self) -> bool:
        return self._is_paused
    
    def get_detectors(self) -> Dict:
        return {
            "fatigue_detector": self._fatigue_detector,
            "posture_detector": self._posture_detector,
            "focus_analyzer": self._focus_analyzer,
            "report_generator": self._report_generator
        }
