from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field


@dataclass
class FaceDetectionResult:
    success: bool = False
    landmarks: Optional[Any] = None
    ear: Dict[str, float] = field(default_factory=lambda: {
        "left_ear": 0.0, "right_ear": 0.0, "avg_ear": 0.0
    })
    mar: float = 0.0
    head_angles: Dict[str, float] = field(default_factory=lambda: {
        "pitch": 0.0, "yaw": 0.0, "roll": 0.0
    })


@dataclass
class PoseDetectionResult:
    success: bool = False
    landmarks: Optional[Any] = None
    shoulder_angles: Dict[str, float] = field(default_factory=lambda: {
        "left_shoulder_angle": 0.0, "right_shoulder_angle": 0.0,
        "head_tilt_angle": 0.0
    })
    posture_metrics: Dict[str, float] = field(default_factory=lambda: {
        "forward_head_distance": 0.0, "shoulder_symmetry": 1.0,
        "overall_posture_score": 1.0
    })


class DetectionService:
    LEFT_EYE = [33, 160, 158, 133, 153, 144]
    RIGHT_EYE = [362, 385, 387, 263, 373, 380]
    FACE_LANDMARK_INDICES = [1, 33, 61, 199, 263, 291]
    
    def __init__(self, 
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5,
                 refine_face_landmarks: bool = True):
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence
        self.refine_face_landmarks = refine_face_landmarks
        
        self._face_mesh: Optional[Any] = None
        self._pose: Optional[Any] = None
        self._mp_face_mesh: Optional[Any] = None
        self._mp_pose: Optional[Any] = None
        self._mp_drawing: Optional[Any] = None
        
        self._initialized = False
    
    def _get_mediapipe(self) -> Tuple[Any, Any]:
        import mediapipe as mp
        return mp.solutions.face_mesh, mp.solutions.pose
    
    def _get_numpy(self) -> Any:
        import numpy as np
        return np
    
    def _get_cv2(self) -> Any:
        import cv2
        return cv2
    
    def initialize(self) -> bool:
        if self._initialized:
            return True
        
        try:
            face_mesh_module, pose_module = self._get_mediapipe()
            
            import mediapipe as mp
            self._mp_face_mesh = mp.solutions.face_mesh
            self._mp_pose = mp.solutions.pose
            self._mp_drawing = mp.solutions.drawing_utils
            
            self._face_mesh = face_mesh_module.FaceMesh(
                min_detection_confidence=self.min_detection_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
                refine_landmarks=self.refine_face_landmarks,
                max_num_faces=1
            )
            
            self._pose = pose_module.Pose(
                min_detection_confidence=self.min_detection_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
                static_image_mode=False
            )
            
            self._initialized = True
            return True
            
        except Exception as e:
            print(f"初始化 MediaPipe 失败: {e}")
            return False
    
    def detect_face(self, frame: Any) -> FaceDetectionResult:
        if not self._initialized and not self.initialize():
            return FaceDetectionResult(success=False)
        
        cv2 = self._get_cv2()
        
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        
        try:
            results = self._face_mesh.process(frame_rgb)
        except Exception:
            return FaceDetectionResult(success=False)
        
        frame_rgb.flags.writeable = True
        
        if not results.multi_face_landmarks:
            return FaceDetectionResult(success=False)
        
        landmarks = results.multi_face_landmarks[0].landmark
        frame_shape = frame.shape
        
        ear = self._calculate_ear(landmarks, frame_shape)
        mar = self._calculate_mar(landmarks, frame_shape)
        head_angles = self._calculate_head_angles(landmarks, frame_shape)
        
        return FaceDetectionResult(
            success=True,
            landmarks=landmarks,
            ear=ear,
            mar=mar,
            head_angles=head_angles
        )
    
    def detect_pose(self, frame: Any) -> PoseDetectionResult:
        if not self._initialized and not self.initialize():
            return PoseDetectionResult(success=False)
        
        cv2 = self._get_cv2()
        
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        
        try:
            results = self._pose.process(frame_rgb)
        except Exception:
            return PoseDetectionResult(success=False)
        
        frame_rgb.flags.writeable = True
        
        if not results.pose_landmarks:
            return PoseDetectionResult(success=False)
        
        landmarks = results.pose_landmarks.landmark
        frame_shape = frame.shape
        
        shoulder_angles = self._calculate_shoulder_angles(landmarks, frame_shape)
        posture_metrics = self._calculate_posture_metrics(landmarks, frame_shape)
        
        return PoseDetectionResult(
            success=True,
            landmarks=landmarks,
            shoulder_angles=shoulder_angles,
            posture_metrics=posture_metrics
        )
    
    def _calculate_ear(self, landmarks: Any, frame_shape: Tuple[int, ...]) -> Dict[str, float]:
        np = self._get_numpy()
        h, w = frame_shape[:2]
        
        def get_ear(eye_indices: List[int]) -> float:
            points = []
            for idx in eye_indices:
                lm = landmarks[idx]
                points.append((lm.x * w, lm.y * h))
            
            if len(points) < 6:
                return 0.0
            
            p1, p2, p3, p4, p5, p6 = points
            
            v1 = np.sqrt((p2[0] - p6[0])**2 + (p2[1] - p6[1])**2)
            v2 = np.sqrt((p3[0] - p5[0])**2 + (p3[1] - p5[1])**2)
            h_dist = np.sqrt((p1[0] - p4[0])**2 + (p1[1] - p4[1])**2)
            
            if h_dist == 0:
                return 0.0
            
            return (v1 + v2) / (2.0 * h_dist)
        
        left_ear = get_ear(self.LEFT_EYE)
        right_ear = get_ear(self.RIGHT_EYE)
        
        return {
            "left_ear": left_ear,
            "right_ear": right_ear,
            "avg_ear": (left_ear + right_ear) / 2.0
        }
    
    def _calculate_mar(self, landmarks: Any, frame_shape: Tuple[int, ...]) -> float:
        np = self._get_numpy()
        h, w = frame_shape[:2]
        
        upper_lip = (landmarks[13].x * w, landmarks[13].y * h)
        lower_lip = (landmarks[14].x * w, landmarks[14].y * h)
        left_corner = (landmarks[61].x * w, landmarks[61].y * h)
        right_corner = (landmarks[291].x * w, landmarks[291].y * h)
        
        mouth_height = np.sqrt((lower_lip[0] - upper_lip[0])**2 + 
                                (lower_lip[1] - upper_lip[1])**2)
        mouth_width = np.sqrt((right_corner[0] - left_corner[0])**2 + 
                               (right_corner[1] - left_corner[1])**2)
        
        if mouth_width == 0:
            return 0.0
        
        return mouth_height / mouth_width
    
    def _calculate_head_angles(self, landmarks: Any, frame_shape: Tuple[int, ...]) -> Dict[str, float]:
        np = self._get_numpy()
        cv2 = self._get_cv2()
        
        h, w = frame_shape[:2]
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
        
        for idx in self.FACE_LANDMARK_INDICES:
            lm = landmarks[idx]
            x, y = lm.x * w, lm.y * h
            face_2d.append([x, y])
            face_3d.append([x, y, lm.z])
        
        face_2d = np.array(face_2d, dtype=np.float64)
        face_3d = np.array(face_3d, dtype=np.float64)
        
        try:
            success, rotation_vec, _ = cv2.solvePnP(
                face_3d, face_2d, camera_matrix, dist_coeffs,
                flags=cv2.SOLVEPNP_ITERATIVE
            )
            
            if not success:
                return {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}
            
            rotation_matrix, _ = cv2.Rodrigues(rotation_vec)
            angles, _, _, _, _, _ = cv2.RQDecomp3x3(rotation_matrix)
            
            return {
                "pitch": angles[0],
                "yaw": angles[1],
                "roll": angles[2]
            }
        except Exception:
            return {"pitch": 0.0, "yaw": 0.0, "roll": 0.0}
    
    def _calculate_shoulder_angles(self, landmarks: Any, frame_shape: Tuple[int, ...]) -> Dict[str, float]:
        np = self._get_numpy()
        h, w = frame_shape[:2]
        
        mp_pose = self._mp_pose
        if mp_pose is None:
            return {
                "left_shoulder_angle": 0.0,
                "right_shoulder_angle": 0.0,
                "head_tilt_angle": 0.0
            }
        
        def get_coord(landmark_idx: int) -> Tuple[float, float]:
            lm = landmarks[landmark_idx]
            return (lm.x * w, lm.y * h)
        
        left_shoulder = get_coord(mp_pose.PoseLandmark.LEFT_SHOULDER)
        right_shoulder = get_coord(mp_pose.PoseLandmark.RIGHT_SHOULDER)
        left_ear = get_coord(mp_pose.PoseLandmark.LEFT_EAR)
        right_ear = get_coord(mp_pose.PoseLandmark.RIGHT_EAR)
        
        shoulder_midpoint = (
            (left_shoulder[0] + right_shoulder[0]) / 2,
            (left_shoulder[1] + right_shoulder[1]) / 2
        )
        ear_midpoint = (
            (left_ear[0] + right_ear[0]) / 2,
            (left_ear[1] + right_ear[1]) / 2
        )
        
        def calc_angle(v1: Tuple[float, float], v2: Tuple[float, float]) -> float:
            dot = v1[0] * v2[0] + v1[1] * v2[1]
            mag1 = np.sqrt(v1[0]**2 + v1[1]**2)
            mag2 = np.sqrt(v2[0]**2 + v2[1]**2)
            
            if mag1 == 0 or mag2 == 0:
                return 0.0
            
            cos_angle = dot / (mag1 * mag2)
            angle_rad = np.arccos(max(-1.0, min(1.0, cos_angle)))
            return np.degrees(angle_rad)
        
        vertical = (0, -1)
        head_vector = (
            ear_midpoint[0] - shoulder_midpoint[0],
            ear_midpoint[1] - shoulder_midpoint[1]
        )
        
        head_tilt_angle = calc_angle(vertical, head_vector)
        
        dx = right_shoulder[0] - left_shoulder[0]
        dy = right_shoulder[1] - left_shoulder[1]
        
        if abs(dx) < 1:
            left_angle = 0.0
            right_angle = 0.0
        else:
            slope = dy / dx
            angle = np.degrees(np.arctan(abs(slope)))
            left_angle = -angle if slope > 0 else angle
            right_angle = angle if slope > 0 else -angle
        
        return {
            "head_tilt_angle": head_tilt_angle,
            "left_shoulder_angle": left_angle,
            "right_shoulder_angle": right_angle
        }
    
    def _calculate_posture_metrics(self, landmarks: Any, frame_shape: Tuple[int, ...]) -> Dict[str, float]:
        np = self._get_numpy()
        h, w = frame_shape[:2]
        
        mp_pose = self._mp_pose
        if mp_pose is None:
            return {
                "forward_head_distance": 0.0,
                "shoulder_symmetry": 1.0,
                "overall_posture_score": 1.0
            }
        
        def get_coord(landmark_idx: int) -> Tuple[float, float]:
            lm = landmarks[landmark_idx]
            return (lm.x * w, lm.y * h)
        
        nose = get_coord(mp_pose.PoseLandmark.NOSE)
        left_shoulder = get_coord(mp_pose.PoseLandmark.LEFT_SHOULDER)
        right_shoulder = get_coord(mp_pose.PoseLandmark.RIGHT_SHOULDER)
        
        shoulder_midpoint_x = (left_shoulder[0] + right_shoulder[0]) / 2
        forward_head_distance = abs(nose[0] - shoulder_midpoint_x) / w
        
        shoulder_height_diff = abs(left_shoulder[1] - right_shoulder[1]) / h
        shoulder_symmetry = 1.0 - min(shoulder_height_diff * 5, 1.0)
        
        forward_score = 1.0 - min(forward_head_distance * 3, 1.0)
        overall_score = forward_score * 0.5 + shoulder_symmetry * 0.5
        
        return {
            "forward_head_distance": forward_head_distance,
            "shoulder_symmetry": shoulder_symmetry,
            "overall_posture_score": overall_score
        }
    
    def get_face_mesh_connections(self) -> Any:
        if self._mp_face_mesh:
            return self._mp_face_mesh.FACEMESH_CONTOURS
        return None
    
    def get_pose_connections(self) -> Any:
        if self._mp_pose:
            return self._mp_pose.POSE_CONNECTIONS
        return None
    
    def get_drawing_utils(self) -> Any:
        return self._mp_drawing
    
    def release(self):
        if self._face_mesh:
            self._face_mesh.close()
            self._face_mesh = None
        
        if self._pose:
            self._pose.close()
            self._pose = None
        
        self._initialized = False
