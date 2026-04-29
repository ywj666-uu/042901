from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass


@dataclass
class DrawingConfig:
    show_face_landmarks: bool = True
    show_pose_landmarks: bool = True
    show_eye_contours: bool = True
    show_mouth_contour: bool = True
    show_status_overlay: bool = True
    
    landmark_color: Tuple[int, int, int] = (245, 117, 66)
    connection_color: Tuple[int, int, int] = (245, 66, 230)
    eye_color: Tuple[int, int, int] = (0, 255, 0)
    mouth_color: Tuple[int, int, int] = (0, 255, 0)
    warning_color: Tuple[int, int, int] = (0, 0, 255)
    
    overlay_alpha: float = 0.6


LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]
OUTER_MOUTH = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 61, 
                185, 40, 39, 37, 0, 267, 269, 270, 409, 291]


class FrameDrawingService:
    def __init__(self, config: Optional[DrawingConfig] = None):
        self.config = config or DrawingConfig()
    
    def _get_cv2(self) -> Any:
        import cv2
        return cv2
    
    def _get_numpy(self) -> Any:
        import numpy as np
        return np
    
    def draw_face_mesh(self, 
                        frame: Any, 
                        landmarks: Any,
                        drawing_utils: Optional[Any] = None,
                        connections: Optional[Any] = None) -> Any:
        if not self.config.show_face_landmarks:
            return frame
        
        if drawing_utils and connections and landmarks:
            try:
                drawing_spec = drawing_utils.DrawingSpec(
                    thickness=1, 
                    circle_radius=1,
                    color=self.config.landmark_color
                )
                drawing_utils.draw_landmarks(
                    image=frame,
                    landmark_list=landmarks,
                    connections=connections,
                    landmark_drawing_spec=drawing_spec,
                    connection_drawing_spec=drawing_spec
                )
            except Exception:
                pass
        
        return frame
    
    def draw_pose_landmarks(self,
                             frame: Any,
                             landmarks: Any,
                             drawing_utils: Optional[Any] = None,
                             connections: Optional[Any] = None) -> Any:
        if not self.config.show_pose_landmarks:
            return frame
        
        if drawing_utils and connections and landmarks:
            try:
                landmark_spec = drawing_utils.DrawingSpec(
                    color=self.config.landmark_color,
                    thickness=2,
                    circle_radius=2
                )
                connection_spec = drawing_utils.DrawingSpec(
                    color=self.config.connection_color,
                    thickness=2,
                    circle_radius=2
                )
                drawing_utils.draw_landmarks(
                    frame,
                    landmarks,
                    connections,
                    landmark_spec,
                    connection_spec
                )
            except Exception:
                pass
        
        return frame
    
    def draw_eye_contours(self, frame: Any, landmarks: Any) -> Any:
        if not self.config.show_eye_contours:
            return frame
        
        if landmarks is None:
            return frame
        
        cv2 = self._get_cv2()
        np = self._get_numpy()
        h, w = frame.shape[:2]
        
        def get_coord(idx: int) -> Tuple[int, int]:
            lm = landmarks[idx]
            return (int(lm.x * w), int(lm.y * h))
        
        for eye_indices in [LEFT_EYE, RIGHT_EYE]:
            points = [get_coord(idx) for idx in eye_indices]
            points_np = np.array(points, dtype=np.int32)
            cv2.polylines(frame, [points_np], isClosed=True, 
                          color=self.config.eye_color, thickness=2)
        
        return frame
    
    def draw_mouth_contour(self, frame: Any, landmarks: Any) -> Any:
        if not self.config.show_mouth_contour:
            return frame
        
        if landmarks is None:
            return frame
        
        cv2 = self._get_cv2()
        np = self._get_numpy()
        h, w = frame.shape[:2]
        
        def get_coord(idx: int) -> Tuple[int, int]:
            lm = landmarks[idx]
            return (int(lm.x * w), int(lm.y * h))
        
        points = [get_coord(idx) for idx in OUTER_MOUTH]
        points_np = np.array(points, dtype=np.int32)
        cv2.polylines(frame, [points_np], isClosed=True,
                      color=self.config.mouth_color, thickness=2)
        
        return frame
    
    def draw_status_overlay(self, 
                             frame: Any,
                             face_detected: bool,
                             pose_detected: bool,
                             ear: float,
                             mar: float,
                             fatigue_score: float = 0.0) -> Any:
        if not self.config.show_status_overlay:
            return frame
        
        cv2 = self._get_cv2()
        
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (300, 130), (0, 0, 0), -1)
        cv2.addWeighted(overlay, self.config.overlay_alpha, frame, 
                        1.0 - self.config.overlay_alpha, 0, frame)
        
        status_color = (0, 255, 0) if (face_detected and pose_detected) else (0, 0, 255)
        status_text = "检测正常" if (face_detected and pose_detected) else "检测异常"
        cv2.putText(frame, f"状态: {status_text}", (20, 35),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)
        
        cv2.putText(frame, f"EAR: {ear:.3f}", (20, 60),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        cv2.putText(frame, f"MAR: {mar:.3f}", (20, 80),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        fatigue_color = (0, 255, 0) if fatigue_score < 0.3 else (0, 0, 255)
        cv2.putText(frame, f"疲劳: {int(fatigue_score * 100)}%", (20, 100),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, fatigue_color, 1)
        
        if face_detected:
            cv2.putText(frame, "面部: 已检测", (20, 120),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
        else:
            cv2.putText(frame, "面部: 未检测", (20, 120),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
        
        return frame
    
    def draw_warning_indicator(self, 
                                frame: Any,
                                is_warning: bool,
                                warning_type: str = "") -> Any:
        if not is_warning:
            return frame
        
        cv2 = self._get_cv2()
        h, w = frame.shape[:2]
        
        cv2.rectangle(frame, (0, 0), (w, h), 
                      self.config.warning_color, thickness=8)
        
        if warning_type:
            text_size = cv2.getTextSize(warning_type, cv2.FONT_HERSHEY_SIMPLEX, 1.2, 3)[0]
            text_x = (w - text_size[0]) // 2
            
            overlay = frame.copy()
            cv2.rectangle(overlay, 
                         (text_x - 20, h - 80), 
                         (text_x + text_size[0] + 20, h - 30),
                         (0, 0, 255), -1)
            cv2.addWeighted(overlay, 0.8, frame, 0.2, 0, frame)
            
            cv2.putText(frame, warning_type, (text_x, h - 45),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
        
        return frame
    
    def draw_all(self,
                 frame: Any,
                 face_landmarks: Any = None,
                 pose_landmarks: Any = None,
                 drawing_utils: Any = None,
                 face_connections: Any = None,
                 pose_connections: Any = None,
                 face_detected: bool = False,
                 pose_detected: bool = False,
                 ear: float = 0.0,
                 mar: float = 0.0,
                 fatigue_score: float = 0.0,
                 is_warning: bool = False,
                 warning_type: str = "") -> Any:
        result = frame.copy()
        
        if self.config.show_pose_landmarks and pose_landmarks:
            result = self.draw_pose_landmarks(
                result, pose_landmarks, drawing_utils, pose_connections
            )
        
        if self.config.show_face_landmarks and face_landmarks:
            result = self.draw_face_mesh(
                result, face_landmarks, drawing_utils, face_connections
            )
        
        if self.config.show_eye_contours and face_landmarks:
            result = self.draw_eye_contours(result, face_landmarks)
        
        if self.config.show_mouth_contour and face_landmarks:
            result = self.draw_mouth_contour(result, face_landmarks)
        
        result = self.draw_status_overlay(
            result, face_detected, pose_detected, ear, mar, fatigue_score
        )
        
        if is_warning:
            result = self.draw_warning_indicator(result, is_warning, warning_type)
        
        return result
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
