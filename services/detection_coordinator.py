import threading
import time
from typing import Dict, Optional, Any, Tuple
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

from .event_bus import EventBus, EventType, global_event_bus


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


class IVideoCaptureService(ABC):
    @abstractmethod
    def start(self) -> bool: pass
    
    @abstractmethod
    def stop(self): pass
    
    @abstractmethod
    def pause(self): pass
    
    @abstractmethod
    def resume(self): pass
    
    @abstractmethod
    def get_latest_frame(self) -> Tuple[bool, Any]: pass
    
    @abstractmethod
    def is_running(self) -> bool: pass


class IDetectionService(ABC):
    @abstractmethod
    def initialize(self) -> bool: pass
    
    @abstractmethod
    def release(self): pass
    
    @abstractmethod
    def detect_face(self, frame: Any) -> Any: pass
    
    @abstractmethod
    def detect_pose(self, frame: Any) -> Any: pass


class IFrameDrawingService(ABC):
    @abstractmethod
    def draw_all(self, *args, **kwargs) -> Any: pass


class IAlertService(ABC):
    @abstractmethod
    def start(self): pass
    
    @abstractmethod
    def stop(self): pass
    
    @abstractmethod
    def alert_fatigue(self) -> bool: pass
    
    @abstractmethod
    def alert_posture(self, issues: list = None) -> bool: pass


class IFatigueDetector(ABC):
    @abstractmethod
    def update(self, ear: float, mar: float) -> Dict[str, Any]: pass
    
    @abstractmethod
    def reset(self): pass


class IPostureDetector(ABC):
    @abstractmethod
    def update(self, head_angles: Tuple[float, float, float], 
               pose_metrics: Dict[str, Any]) -> Dict[str, Any]: pass
    
    @abstractmethod
    def reset(self): pass


class IFocusAnalyzer(ABC):
    @abstractmethod
    def update(self, is_eyes_closed: bool, is_yawning: bool, is_bad_posture: bool,
               fatigue_score: float, posture_score: float) -> Dict[str, Any]: pass
    
    @abstractmethod
    def reset(self): pass


class IReportGenerator(ABC):
    @abstractmethod
    def start_new_session(self): pass
    
    @abstractmethod
    def end_current_session(self): pass
    
    @abstractmethod
    def update_session_data(self, **kwargs): pass
    
    @abstractmethod
    def save_report(self) -> str: pass
    
    @abstractmethod
    def save_session_json(self) -> str: pass


class DetectionCoordinator:
    def __init__(self,
                 video_service: IVideoCaptureService,
                 detection_service: IDetectionService,
                 drawing_service: IFrameDrawingService,
                 alert_service: IAlertService,
                 fatigue_detector: IFatigueDetector,
                 posture_detector: IPostureDetector,
                 focus_analyzer: IFocusAnalyzer,
                 report_generator: IReportGenerator,
                 event_bus: Optional[EventBus] = None,
                 coordinator_name: str = "DetectionCoordinator"):
        
        self._video_service = video_service
        self._detection_service = detection_service
        self._drawing_service = drawing_service
        self._alert_service = alert_service
        self._fatigue_detector = fatigue_detector
        self._posture_detector = posture_detector
        self._focus_analyzer = focus_analyzer
        self._report_generator = report_generator
        
        self._event_bus = event_bus or global_event_bus
        self._name = coordinator_name
        
        self._is_running = False
        self._is_paused = False
        self._lock = threading.Lock()
        
        self._worker_thread: Optional[threading.Thread] = None
        
        self._last_alert_time: Dict[str, float] = {
            "fatigue": 0.0,
            "posture": 0.0,
            "distraction": 0.0
        }
        
        self._alert_cooldown: float = 5.0
    
    def set_alert_cooldown(self, cooldown: float):
        self._alert_cooldown = cooldown
    
    def start(self) -> bool:
        with self._lock:
            if self._is_running:
                return True
            self._is_running = True
            self._is_paused = False
        
        self._detection_service.initialize()
        self._alert_service.start()
        self._report_generator.start_new_session()
        
        self._video_service.start()
        
        self._event_bus.publish_session_start(self._name)
        self._event_bus.publish_state_changed(self._name, "running")
        
        self._worker_thread = threading.Thread(target=self._detection_loop, daemon=True)
        self._worker_thread.start()
        
        return True
    
    def _detection_loop(self):
        while self._is_running:
            if self._is_paused:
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
            
            self._event_bus.publish_frame_ready(self._name, frame_with_drawings)
            self._event_bus.publish_metrics_ready(self._name, self._metrics_to_dict(metrics))
            
            time.sleep(0.03)
    
    def _process_frame(self, frame: Any) -> DetectionMetrics:
        metrics = DetectionMetrics()
        
        face_result = self._detection_service.detect_face(frame)
        metrics.face_detected = face_result.success
        metrics.ear = face_result.ear
        metrics.mar = face_result.mar
        metrics.head_angles = face_result.head_angles
        
        pose_result = self._detection_service.detect_pose(frame)
        metrics.pose_detected = pose_result.success
        
        if face_result.success:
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
        
        metrics.posture = self._posture_detector.update(
            head_angles_tuple,
            pose_metrics_data
        )
        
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
        face_landmarks = None
        pose_landmarks = None
        
        face_result = self._detection_service.detect_face(frame)
        if face_result.success:
            face_landmarks = face_result.landmarks
        
        pose_result = self._detection_service.detect_pose(frame)
        if pose_result.success:
            pose_landmarks = pose_result.landmarks
        
        drawing_utils = self._detection_service.get_drawing_utils() if hasattr(self._detection_service, 'get_drawing_utils') else None
        face_connections = self._detection_service.get_face_mesh_connections() if hasattr(self._detection_service, 'get_face_mesh_connections') else None
        pose_connections = self._detection_service.get_pose_connections() if hasattr(self._detection_service, 'get_pose_connections') else None
        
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
        
        fatigue = metrics.fatigue
        if fatigue.get("is_eyes_closed", False) or fatigue.get("is_yawning", False):
            if current_time - self._last_alert_time["fatigue"] > self._alert_cooldown:
                self._last_alert_time["fatigue"] = current_time
                self._alert_service.alert_fatigue()
                self._event_bus.publish_alert(self._name, "检测到疲劳！请休息一下", "warning")
        
        posture = metrics.posture
        if posture.get("is_bad_posture", False):
            if current_time - self._last_alert_time["posture"] > self._alert_cooldown:
                self._last_alert_time["posture"] = current_time
                issues = posture.get("current_issues", [])
                self._alert_service.alert_posture(issues)
                issue_text = ", ".join(issues) if issues else "请调整坐姿"
                self._event_bus.publish_alert(self._name, f"不良坐姿: {issue_text}", "error")
        
        focus = metrics.focus
        if focus.get("is_distracted", False):
            if current_time - self._last_alert_time["distraction"] > self._alert_cooldown:
                self._last_alert_time["distraction"] = current_time
                self._event_bus.publish_alert(self._name, "检测到分心，请专注", "warning")
    
    def _update_report_generator(self, metrics: DetectionMetrics):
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
        
        self._video_service.stop()
        self._alert_service.stop()
        self._detection_service.release()
        
        if self._report_generator and hasattr(self._report_generator, 'current_session'):
            self._report_generator.end_current_session()
            self._report_generator.save_session_json()
        
        self._event_bus.publish_session_end(self._name)
        self._event_bus.publish_state_changed(self._name, "stopped")
    
    def pause(self):
        self._is_paused = True
        self._video_service.pause()
        self._event_bus.publish_state_changed(self._name, "paused")
    
    def resume(self):
        self._is_paused = False
        self._video_service.resume()
        self._event_bus.publish_state_changed(self._name, "running")
    
    def reset_session(self):
        self._fatigue_detector.reset()
        self._posture_detector.reset()
        self._focus_analyzer.reset()
        
        if self._report_generator and hasattr(self._report_generator, 'current_session'):
            if self._report_generator.current_session:
                self._report_generator.end_current_session()
                self._report_generator.save_session_json()
            self._report_generator.start_new_session()
        
        for key in self._last_alert_time:
            self._last_alert_time[key] = 0.0
        
        if hasattr(self._alert_service, 'reset_cooldown'):
            self._alert_service.reset_cooldown()
    
    def save_report(self) -> str:
        if self._report_generator:
            if hasattr(self._report_generator, 'current_session') and self._report_generator.current_session:
                self._report_generator.end_current_session()
                self._report_generator.save_session_json()
            
            return self._report_generator.save_report()
        
        return ""
    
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
