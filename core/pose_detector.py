import cv2
import mediapipe as mp
import numpy as np
from typing import Dict, Tuple, Optional


class PoseDetector:
    def __init__(self, 
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
            static_image_mode=False
        )
        
        self.results = None
        self.landmarks = None
        
    def detect(self, frame: np.ndarray) -> bool:
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        self.results = self.pose.process(frame_rgb)
        frame_rgb.flags.writeable = True
        
        if self.results.pose_landmarks:
            self.landmarks = self.results.pose_landmarks.landmark
            return True
        return False
    
    def get_shoulder_angles(self, frame_shape: Tuple[int, int]) -> Dict[str, float]:
        if not self.landmarks:
            return {"left_shoulder_angle": 0.0, "right_shoulder_angle": 0.0}
        
        h, w = frame_shape[:2]
        
        left_shoulder = self._get_landmark_coord(self.mp_pose.PoseLandmark.LEFT_SHOULDER, w, h)
        right_shoulder = self._get_landmark_coord(self.mp_pose.PoseLandmark.RIGHT_SHOULDER, w, h)
        left_ear = self._get_landmark_coord(self.mp_pose.PoseLandmark.LEFT_EAR, w, h)
        right_ear = self._get_landmark_coord(self.mp_pose.PoseLandmark.RIGHT_EAR, w, h)
        
        shoulder_midpoint = (
            (left_shoulder[0] + right_shoulder[0]) / 2,
            (left_shoulder[1] + right_shoulder[1]) / 2
        )
        ear_midpoint = (
            (left_ear[0] + right_ear[0]) / 2,
            (left_ear[1] + right_ear[1]) / 2
        )
        
        vertical_vector = (0, -1)
        head_vector = (
            ear_midpoint[0] - shoulder_midpoint[0],
            ear_midpoint[1] - shoulder_midpoint[1]
        )
        
        head_tilt_angle = self._calculate_angle(vertical_vector, head_vector)
        
        left_shoulder_angle = self._calculate_shoulder_slope(left_shoulder, right_shoulder, is_left=True)
        right_shoulder_angle = self._calculate_shoulder_slope(left_shoulder, right_shoulder, is_left=False)
        
        return {
            "head_tilt_angle": head_tilt_angle,
            "left_shoulder_angle": left_shoulder_angle,
            "right_shoulder_angle": right_shoulder_angle,
            "shoulder_midpoint": shoulder_midpoint,
            "ear_midpoint": ear_midpoint
        }
    
    def get_posture_metrics(self, frame_shape: Tuple[int, int]) -> Dict[str, float]:
        if not self.landmarks:
            return {
                "forward_head_distance": 0.0,
                "shoulder_symmetry": 1.0,
                "overall_posture_score": 1.0
            }
        
        h, w = frame_shape[:2]
        
        nose = self._get_landmark_coord(self.mp_pose.PoseLandmark.NOSE, w, h)
        left_shoulder = self._get_landmark_coord(self.mp_pose.PoseLandmark.LEFT_SHOULDER, w, h)
        right_shoulder = self._get_landmark_coord(self.mp_pose.PoseLandmark.RIGHT_SHOULDER, w, h)
        
        shoulder_midpoint_x = (left_shoulder[0] + right_shoulder[0]) / 2
        forward_head_distance = abs(nose[0] - shoulder_midpoint_x) / w
        
        shoulder_height_diff = abs(left_shoulder[1] - right_shoulder[1]) / h
        shoulder_symmetry = 1.0 - min(shoulder_height_diff * 5, 1.0)
        
        overall_posture_score = (1.0 - min(forward_head_distance * 3, 1.0)) * 0.5 + shoulder_symmetry * 0.5
        
        return {
            "forward_head_distance": forward_head_distance,
            "shoulder_symmetry": shoulder_symmetry,
            "overall_posture_score": overall_posture_score
        }
    
    def draw_landmarks(self, frame: np.ndarray) -> np.ndarray:
        if self.results and self.results.pose_landmarks:
            self.mp_drawing.draw_landmarks(
                frame,
                self.results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                self.mp_drawing.DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=2),
                self.mp_drawing.DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2)
            )
        return frame
    
    def _get_landmark_coord(self, landmark_idx: int, width: int, height: int) -> Tuple[float, float]:
        landmark = self.landmarks[landmark_idx]
        return (landmark.x * width, landmark.y * height)
    
    def _calculate_angle(self, vector1: Tuple[float, float], vector2: Tuple[float, float]) -> float:
        dot_product = vector1[0] * vector2[0] + vector1[1] * vector2[1]
        mag1 = np.sqrt(vector1[0]**2 + vector1[1]**2)
        mag2 = np.sqrt(vector2[0]**2 + vector2[1]**2)
        
        if mag1 == 0 or mag2 == 0:
            return 0.0
        
        cos_angle = dot_product / (mag1 * mag2)
        angle_rad = np.arccos(max(-1.0, min(1.0, cos_angle)))
        return np.degrees(angle_rad)
    
    def _calculate_shoulder_slope(self, left_shoulder: Tuple[float, float], 
                                   right_shoulder: Tuple[float, float], 
                                   is_left: bool) -> float:
        dx = right_shoulder[0] - left_shoulder[0]
        dy = right_shoulder[1] - left_shoulder[1]
        
        if abs(dx) < 1:
            return 0.0
        
        slope = dy / dx
        angle = np.degrees(np.arctan(abs(slope)))
        
        if is_left:
            return -angle if slope > 0 else angle
        else:
            return angle if slope > 0 else -angle
    
    def release(self):
        self.pose.close()
