from typing import Dict, Any, Optional
from dataclasses import dataclass

from .video_capture_service import VideoCaptureService
from .detection_service import DetectionService
from .frame_drawing_service import FrameDrawingService, DrawingConfig
from .alert_service import AlertService, AlertConfig
from .detection_coordinator import (
    DetectionCoordinator,
    IVideoCaptureService,
    IDetectionService,
    IFrameDrawingService,
    IAlertService
)
from .event_bus import EventBus, global_event_bus

from core import FatigueDetector, PostureDetector, FocusAnalyzer
from utils import ReportGenerator


@dataclass
class ServiceConfig:
    camera_index: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    camera_fps: int = 30
    
    ear_threshold: float = 0.25
    mar_threshold: float = 0.6
    head_tilt_threshold: float = 15.0
    head_yaw_threshold: float = 20.0
    head_pitch_threshold: float = 25.0
    
    min_detection_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    
    alert_cooldown: float = 5.0
    voice_enabled: bool = True
    visual_enabled: bool = True
    voice_rate: int = 150
    voice_volume: float = 0.8
    
    show_landmarks: bool = True
    show_eye_contours: bool = True
    show_mouth_contour: bool = True
    show_status_overlay: bool = True


class ServiceFactory:
    def __init__(self, config: Optional[ServiceConfig] = None, event_bus: Optional[EventBus] = None):
        self.config = config or ServiceConfig()
        self.event_bus = event_bus or global_event_bus
        
        self._video_service: Optional[VideoCaptureService] = None
        self._detection_service: Optional[DetectionService] = None
        self._drawing_service: Optional[FrameDrawingService] = None
        self._alert_service: Optional[AlertService] = None
        self._fatigue_detector: Optional[FatigueDetector] = None
        self._posture_detector: Optional[PostureDetector] = None
        self._focus_analyzer: Optional[FocusAnalyzer] = None
        self._report_generator: Optional[ReportGenerator] = None
    
    def create_video_service(self) -> VideoCaptureService:
        self._video_service = VideoCaptureService(
            camera_index=self.config.camera_index,
            width=self.config.camera_width,
            height=self.config.camera_height,
            fps=self.config.camera_fps
        )
        return self._video_service
    
    def create_detection_service(self) -> DetectionService:
        self._detection_service = DetectionService(
            min_detection_confidence=self.config.min_detection_confidence,
            min_tracking_confidence=self.config.min_tracking_confidence
        )
        return self._detection_service
    
    def create_drawing_service(self) -> FrameDrawingService:
        drawing_config = DrawingConfig(
            show_face_landmarks=self.config.show_landmarks,
            show_pose_landmarks=self.config.show_landmarks,
            show_eye_contours=self.config.show_eye_contours,
            show_mouth_contour=self.config.show_mouth_contour,
            show_status_overlay=self.config.show_status_overlay
        )
        self._drawing_service = FrameDrawingService(drawing_config)
        return self._drawing_service
    
    def create_alert_service(self) -> AlertService:
        alert_config = AlertConfig(
            cooldown_period=self.config.alert_cooldown,
            voice_enabled=self.config.voice_enabled,
            visual_enabled=self.config.visual_enabled,
            voice_rate=self.config.voice_rate,
            voice_volume=self.config.voice_volume
        )
        self._alert_service = AlertService(alert_config)
        return self._alert_service
    
    def create_fatigue_detector(self) -> FatigueDetector:
        self._fatigue_detector = FatigueDetector(
            ear_threshold=self.config.ear_threshold,
            mar_threshold=self.config.mar_threshold
        )
        return self._fatigue_detector
    
    def create_posture_detector(self) -> PostureDetector:
        self._posture_detector = PostureDetector(
            head_tilt_threshold=self.config.head_tilt_threshold,
            head_yaw_threshold=self.config.head_yaw_threshold,
            head_pitch_threshold=self.config.head_pitch_threshold
        )
        return self._posture_detector
    
    def create_focus_analyzer(self) -> FocusAnalyzer:
        self._focus_analyzer = FocusAnalyzer()
        return self._focus_analyzer
    
    def create_report_generator(self) -> ReportGenerator:
        self._report_generator = ReportGenerator()
        return self._report_generator
    
    def create_all_services(self) -> Dict[str, Any]:
        return {
            "video_service": self.create_video_service(),
            "detection_service": self.create_detection_service(),
            "drawing_service": self.create_drawing_service(),
            "alert_service": self.create_alert_service(),
            "fatigue_detector": self.create_fatigue_detector(),
            "posture_detector": self.create_posture_detector(),
            "focus_analyzer": self.create_focus_analyzer(),
            "report_generator": self.create_report_generator()
        }
    
    def create_coordinator(self) -> DetectionCoordinator:
        services = self.create_all_services()
        
        coordinator = DetectionCoordinator(
            video_service=services["video_service"],
            detection_service=services["detection_service"],
            drawing_service=services["drawing_service"],
            alert_service=services["alert_service"],
            fatigue_detector=services["fatigue_detector"],
            posture_detector=services["posture_detector"],
            focus_analyzer=services["focus_analyzer"],
            report_generator=services["report_generator"],
            event_bus=self.event_bus,
            coordinator_name="MainDetectionCoordinator"
        )
        
        coordinator.set_alert_cooldown(self.config.alert_cooldown)
        
        return coordinator
    
    def get_services(self) -> Dict[str, Any]:
        return {
            "video_service": self._video_service,
            "detection_service": self._detection_service,
            "drawing_service": self._drawing_service,
            "alert_service": self._alert_service,
            "fatigue_detector": self._fatigue_detector,
            "posture_detector": self._posture_detector,
            "focus_analyzer": self._focus_analyzer,
            "report_generator": self._report_generator
        }
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
    
    def get_config(self) -> ServiceConfig:
        return self.config


def create_default_config() -> ServiceConfig:
    return ServiceConfig()


def create_coordinator_with_config(config: Optional[ServiceConfig] = None, 
                                    event_bus: Optional[EventBus] = None) -> DetectionCoordinator:
    factory = ServiceFactory(config, event_bus)
    return factory.create_coordinator()
