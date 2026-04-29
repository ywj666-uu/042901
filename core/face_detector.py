import cv2
import mediapipe as mp
import numpy as np
from typing import Dict, List, Tuple, Optional


class FaceDetector:
    LEFT_EYE = [33, 160, 158, 133, 153, 144]
    RIGHT_EYE = [362, 385, 387, 263, 373, 380]
    INNER_MOUTH = [13, 14, 78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191, 78]
    OUTER_MOUTH = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291]
    FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109, 10]
    
    def __init__(self, 
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5,
                 refine_landmarks: bool = True):
        self.mp_face_mesh = mp.solutions.face_mesh
        self.mp_drawing = mp.solutions.drawing_utils
        self.drawing_spec = self.mp_drawing.DrawingSpec(thickness=1, circle_radius=1)
        
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
            refine_landmarks=refine_landmarks,
            max_num_faces=1
        )
        
        self.results = None
        self.landmarks = None
        self.frame_shape = None
        
    def detect(self, frame: np.ndarray) -> bool:
        self.frame_shape = frame.shape
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        self.results = self.face_mesh.process(frame_rgb)
        frame_rgb.flags.writeable = True
        
        if self.results.multi_face_landmarks:
            self.landmarks = self.results.multi_face_landmarks[0].landmark
            return True
        return False
    
    def get_eye_aspect_ratio(self) -> Dict[str, float]:
        if not self.landmarks:
            return {"left_ear": 0.0, "right_ear": 0.0, "avg_ear": 0.0}
        
        left_ear = self._calculate_ear(self.LEFT_EYE)
        right_ear = self._calculate_ear(self.RIGHT_EYE)
        avg_ear = (left_ear + right_ear) / 2
        
        return {
            "left_ear": left_ear,
            "right_ear": right_ear,
            "avg_ear": avg_ear
        }
    
    def get_mouth_aspect_ratio(self) -> float:
        if not self.landmarks:
            return 0.0
        
        h, w = self.frame_shape[:2]
        
        upper_lip = self._get_landmark_coord(13, w, h)
        lower_lip = self._get_landmark_coord(14, w, h)
        
        left_corner = self._get_landmark_coord(61, w, h)
        right_corner = self._get_landmark_coord(291, w, h)
        
        mouth_height = np.sqrt((lower_lip[0] - upper_lip[0])**2 + 
                                (lower_lip[1] - upper_lip[1])**2)
        mouth_width = np.sqrt((right_corner[0] - left_corner[0])**2 + 
                               (right_corner[1] - left_corner[1])**2)
        
        if mouth_width == 0:
            return 0.0
        
        return mouth_height / mouth_width
    
    def get_head_euler_angles(self) -> Tuple[float, float, float]:
        if not self.landmarks or self.frame_shape is None:
            return (0.0, 0.0, 0.0)
        
        h, w = self.frame_shape[:2]
        focal_length = w
        center = (w / 2, h / 2)
        
        camera_matrix = np.array([
            [focal_length, 0, center[0]],
            [0, focal_length, center[1]],
            [0, 0, 1]
        ], dtype="double")
        
        dist_coeffs = np.zeros((4, 1))
        
        face_3d = []
        face_2d = []
        
        landmark_indices = [1, 33, 61, 199, 263, 291]
        
        for idx in landmark_indices:
            x, y = self._get_landmark_coord(idx, w, h)
            face_2d.append([x, y])
            
            z = self.landmarks[idx].z
            face_3d.append([x, y, z])
        
        face_2d = np.array(face_2d, dtype=np.float64)
        face_3d = np.array(face_3d, dtype=np.float64)
        
        success, rotation_vec, translation_vec = cv2.solvePnP(
            face_3d, face_2d, camera_matrix, dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE
        )
        
        if not success:
            return (0.0, 0.0, 0.0)
        
        rotation_matrix, _ = cv2.Rodrigues(rotation_vec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rotation_matrix)
        
        pitch = angles[0]
        yaw = angles[1]
        roll = angles[2]
        
        return (pitch, yaw, roll)
    
    def get_all_metrics(self) -> Dict:
        if not self.landmarks:
            return {
                "ear": {"left_ear": 0.0, "right_ear": 0.0, "avg_ear": 0.0},
                "mar": 0.0,
                "head_angles": {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}
            }
        
        ear = self.get_eye_aspect_ratio()
        mar = self.get_mouth_aspect_ratio()
        pitch, yaw, roll = self.get_head_euler_angles()
        
        return {
            "ear": ear,
            "mar": mar,
            "head_angles": {
                "pitch": pitch,
                "yaw": yaw,
                "roll": roll
            }
        }
    
    def draw_landmarks(self, frame: np.ndarray) -> np.ndarray:
        if self.results and self.results.multi_face_landmarks:
            for face_landmarks in self.results.multi_face_landmarks:
                self.mp_drawing.draw_landmarks(
                    image=frame,
                    landmark_list=face_landmarks,
                    connections=self.mp_face_mesh.FACEMESH_CONTOURS,
                    landmark_drawing_spec=self.drawing_spec,
                    connection_drawing_spec=self.drawing_spec
                )
        return frame
    
    def draw_eye_contours(self, frame: np.ndarray, color: Tuple[int, int, int] = (0, 255, 0)) -> np.ndarray:
        if not self.landmarks:
            return frame
        
        h, w = self.frame_shape[:2] if self.frame_shape else frame.shape[:2]
        
        for eye_landmarks in [self.LEFT_EYE, self.RIGHT_EYE]:
            points = []
            for idx in eye_landmarks:
                x, y = self._get_landmark_coord(idx, w, h)
                points.append((int(x), int(y)))
            
            points = np.array(points, dtype=np.int32)
            cv2.polylines(frame, [points], isClosed=True, color=color, thickness=2)
        
        return frame
    
    def draw_mouth_contour(self, frame: np.ndarray, color: Tuple[int, int, int] = (0, 255, 0)) -> np.ndarray:
        if not self.landmarks:
            return frame
        
        h, w = self.frame_shape[:2] if self.frame_shape else frame.shape[:2]
        
        points = []
        for idx in self.OUTER_MOUTH:
            x, y = self._get_landmark_coord(idx, w, h)
            points.append((int(x), int(y)))
        
        points = np.array(points, dtype=np.int32)
        cv2.polylines(frame, [points], isClosed=True, color=color, thickness=2)
        
        return frame
    
    def _calculate_ear(self, eye_indices: List[int]) -> float:
        if not self.landmarks or self.frame_shape is None:
            return 0.0
        
        h, w = self.frame_shape[:2]
        
        p1 = self._get_landmark_coord(eye_indices[0], w, h)
        p2 = self._get_landmark_coord(eye_indices[1], w, h)
        p3 = self._get_landmark_coord(eye_indices[2], w, h)
        p4 = self._get_landmark_coord(eye_indices[3], w, h)
        p5 = self._get_landmark_coord(eye_indices[4], w, h)
        p6 = self._get_landmark_coord(eye_indices[5], w, h)
        
        vertical_dist1 = np.sqrt((p2[0] - p6[0])**2 + (p2[1] - p6[1])**2)
        vertical_dist2 = np.sqrt((p3[0] - p5[0])**2 + (p3[1] - p5[1])**2)
        horizontal_dist = np.sqrt((p1[0] - p4[0])**2 + (p1[1] - p4[1])**2)
        
        if horizontal_dist == 0:
            return 0.0
        
        ear = (vertical_dist1 + vertical_dist2) / (2.0 * horizontal_dist)
        return ear
    
    def _get_landmark_coord(self, landmark_idx: int, width: int, height: int) -> Tuple[float, float]:
        landmark = self.landmarks[landmark_idx]
        return (landmark.x * width, landmark.y * height)
    
    def release(self):
        self.face_mesh.close()
