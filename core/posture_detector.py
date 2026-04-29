import time
from collections import deque
from typing import Dict, List, Tuple, Optional, Any


class PostureDetector:
    HEAD_TILT_THRESHOLD = 15.0
    HEAD_YAW_THRESHOLD = 20.0
    HEAD_PITCH_THRESHOLD = 25.0
    FORWARD_HEAD_THRESHOLD = 0.08
    SHOULDER_SYMMETRY_THRESHOLD = 0.7
    
    def __init__(self,
                 head_tilt_threshold: float = HEAD_TILT_THRESHOLD,
                 head_yaw_threshold: float = HEAD_YAW_THRESHOLD,
                 head_pitch_threshold: float = HEAD_PITCH_THRESHOLD,
                 forward_head_threshold: float = FORWARD_HEAD_THRESHOLD,
                 shoulder_symmetry_threshold: float = SHOULDER_SYMMETRY_THRESHOLD,
                 history_size: int = 100):
        self.head_tilt_threshold = head_tilt_threshold
        self.head_yaw_threshold = head_yaw_threshold
        self.head_pitch_threshold = head_pitch_threshold
        self.forward_head_threshold = forward_head_threshold
        self.shoulder_symmetry_threshold = shoulder_symmetry_threshold
        
        self.head_tilt_history: Any = deque(maxlen=history_size)
        self.head_yaw_history: Any = deque(maxlen=history_size)
        self.head_pitch_history: Any = deque(maxlen=history_size)
        self.forward_head_history: Any = deque(maxlen=history_size)
        self.shoulder_symmetry_history: Any = deque(maxlen=history_size)
        
        self.bad_posture_start_time: Optional[float] = None
        self.bad_posture_duration: float = 0.0
        self.bad_posture_total: float = 0.0
        self.bad_posture_count: int = 0
        
        self.is_bad_posture: bool = False
        self.current_issues: List[str] = []
        
        self.posture_score: float = 1.0
    
    def update(self, 
               head_angles: Tuple[float, float, float],
               pose_metrics: Dict[str, Any]) -> Dict[str, Any]:
        pitch, yaw, roll = head_angles
        current_time = time.time()
        
        head_tilt = abs(roll)
        head_yaw = abs(yaw)
        head_pitch = abs(pitch)
        
        forward_head = pose_metrics.get("forward_head_distance", 0.0)
        shoulder_symmetry = pose_metrics.get("shoulder_symmetry", 1.0)
        
        self.head_tilt_history.append(head_tilt)
        self.head_yaw_history.append(head_yaw)
        self.head_pitch_history.append(head_pitch)
        self.forward_head_history.append(forward_head)
        self.shoulder_symmetry_history.append(shoulder_symmetry)
        
        issues: List[str] = []
        
        if head_tilt > self.head_tilt_threshold:
            issues.append("歪头")
        
        if head_yaw > self.head_yaw_threshold:
            issues.append("转头")
        
        if head_pitch > self.head_pitch_threshold:
            issues.append("低头")
        
        if forward_head > self.forward_head_threshold:
            issues.append("探颈")
        
        if shoulder_symmetry < self.shoulder_symmetry_threshold:
            issues.append("肩倾斜")
        
        self.current_issues = issues
        
        if issues:
            if not self.is_bad_posture:
                self.is_bad_posture = True
                self.bad_posture_start_time = current_time
                self.bad_posture_count += 1
            
            self.bad_posture_duration = current_time - self.bad_posture_start_time
        else:
            if self.is_bad_posture:
                self.bad_posture_total += self.bad_posture_duration
                
            self.is_bad_posture = False
            self.bad_posture_start_time = None
            self.bad_posture_duration = 0.0
        
        self._calculate_posture_score(head_tilt, head_yaw, head_pitch,
                                       forward_head, shoulder_symmetry)
        
        return {
            "is_bad_posture": self.is_bad_posture,
            "current_issues": self.current_issues,
            "posture_score": self.posture_score,
            "bad_posture_count": self.bad_posture_count,
            "bad_posture_duration": self.bad_posture_duration,
            "bad_posture_total": self.bad_posture_total,
            "head_tilt": head_tilt,
            "head_yaw": head_yaw,
            "head_pitch": head_pitch,
            "forward_head": forward_head,
            "shoulder_symmetry": shoulder_symmetry
        }
    
    def _calculate_posture_score(self, head_tilt: float, head_yaw: float,
                                  head_pitch: float, forward_head: float,
                                  shoulder_symmetry: float) -> float:
        score: float = 1.0
        
        tilt_penalty: float = 0.0
        if head_tilt > self.head_tilt_threshold * 0.5:
            tilt_penalty = min(0.3, (head_tilt / self.head_tilt_threshold) * 0.15)
        
        yaw_penalty: float = 0.0
        if head_yaw > self.head_yaw_threshold * 0.5:
            yaw_penalty = min(0.2, (head_yaw / self.head_yaw_threshold) * 0.1)
        
        pitch_penalty: float = 0.0
        if head_pitch > self.head_pitch_threshold * 0.5:
            pitch_penalty = min(0.3, (head_pitch / self.head_pitch_threshold) * 0.15)
        
        forward_penalty: float = 0.0
        if forward_head > self.forward_head_threshold * 0.5:
            forward_penalty = min(0.2, (forward_head / self.forward_head_threshold) * 0.1)
        
        shoulder_penalty: float = min(0.2, (1.0 - shoulder_symmetry) * 0.4)
        
        total_penalty = tilt_penalty + yaw_penalty + pitch_penalty + forward_penalty + shoulder_penalty
        
        self.posture_score = max(0.0, 1.0 - total_penalty)
        return self.posture_score
    
    def get_posture_level(self) -> str:
        if self.posture_score >= 0.85:
            return "优秀"
        elif self.posture_score >= 0.7:
            return "良好"
        elif self.posture_score >= 0.5:
            return "一般"
        elif self.posture_score >= 0.3:
            return "较差"
        else:
            return "很差"
    
    def get_posture_color(self) -> tuple:
        if self.posture_score >= 0.7:
            return (0, 255, 0)
        elif self.posture_score >= 0.5:
            return (0, 255, 255)
        else:
            return (0, 0, 255)
    
    def get_average_metrics(self) -> Dict[str, float]:
        if not self.head_tilt_history:
            return {
                "avg_head_tilt": 0.0,
                "avg_head_yaw": 0.0,
                "avg_head_pitch": 0.0,
                "avg_forward_head": 0.0,
                "avg_shoulder_symmetry": 1.0
            }
        
        return {
            "avg_head_tilt": sum(self.head_tilt_history) / len(self.head_tilt_history),
            "avg_head_yaw": sum(self.head_yaw_history) / len(self.head_yaw_history),
            "avg_head_pitch": sum(self.head_pitch_history) / len(self.head_pitch_history),
            "avg_forward_head": sum(self.forward_head_history) / len(self.forward_head_history),
            "avg_shoulder_symmetry": sum(self.shoulder_symmetry_history) / len(self.shoulder_symmetry_history)
        }
    
    def reset(self) -> None:
        self.head_tilt_history.clear()
        self.head_yaw_history.clear()
        self.head_pitch_history.clear()
        self.forward_head_history.clear()
        self.shoulder_symmetry_history.clear()
        
        self.bad_posture_start_time = None
        self.bad_posture_duration = 0.0
        self.bad_posture_total = 0.0
        self.bad_posture_count = 0
        
        self.is_bad_posture = False
        self.current_issues = []
        
        self.posture_score = 1.0
