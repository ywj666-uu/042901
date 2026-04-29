import time
from collections import deque
from typing import Dict, Optional, Any


class FatigueDetector:
    EAR_THRESHOLD = 0.25
    EAR_CONSEC_FRAMES = 48
    MAR_THRESHOLD = 0.6
    MAR_CONSEC_FRAMES = 30
    
    def __init__(self, 
                 ear_threshold: float = EAR_THRESHOLD,
                 ear_consec_frames: int = EAR_CONSEC_FRAMES,
                 mar_threshold: float = MAR_THRESHOLD,
                 mar_consec_frames: int = MAR_CONSEC_FRAMES,
                 history_size: int = 100):
        self.ear_threshold = ear_threshold
        self.ear_consec_frames = ear_consec_frames
        self.mar_threshold = mar_threshold
        self.mar_consec_frames = mar_consec_frames
        
        self.ear_counter: int = 0
        self.mar_counter: int = 0
        self.eyes_closed_start_time: Optional[float] = None
        self.yawning_start_time: Optional[float] = None
        
        self.eye_blink_count: int = 0
        self.yawn_count: int = 0
        self.fatigue_score: float = 0.0
        
        self.ear_history: Any = deque(maxlen=history_size)
        self.mar_history: Any = deque(maxlen=history_size)
        
        self.eyes_closed_duration: float = 0.0
        self.yawning_duration: float = 0.0
        self.eyes_closed_total: float = 0.0
        self.yawning_total: float = 0.0
        
        self.is_eyes_closed: bool = False
        self.is_yawning: bool = False
    
    def update(self, ear: float, mar: float) -> Dict[str, Any]:
        current_time = time.time()
        
        self.ear_history.append(ear)
        self.mar_history.append(mar)
        
        if ear < self.ear_threshold:
            self.ear_counter += 1
            
            if self.ear_counter >= self.ear_consec_frames:
                if not self.is_eyes_closed:
                    self.is_eyes_closed = True
                    self.eyes_closed_start_time = current_time
                    
                self.eyes_closed_duration = current_time - self.eyes_closed_start_time
        else:
            if self.is_eyes_closed:
                self.eyes_closed_total += self.eyes_closed_duration
                if self.eyes_closed_duration > 2.0:
                    self.eye_blink_count += 1
                
            self.is_eyes_closed = False
            self.ear_counter = 0
            self.eyes_closed_start_time = None
            self.eyes_closed_duration = 0.0
        
        if mar > self.mar_threshold:
            self.mar_counter += 1
            
            if self.mar_counter >= self.mar_consec_frames:
                if not self.is_yawning:
                    self.is_yawning = True
                    self.yawning_start_time = current_time
                    
                self.yawning_duration = current_time - self.yawning_start_time
        else:
            if self.is_yawning:
                self.yawning_total += self.yawning_duration
                if self.yawning_duration > 1.5:
                    self.yawn_count += 1
                
            self.is_yawning = False
            self.mar_counter = 0
            self.yawning_start_time = None
            self.yawning_duration = 0.0
        
        self._calculate_fatigue_score()
        
        return {
            "is_eyes_closed": self.is_eyes_closed,
            "is_yawning": self.is_yawning,
            "eye_blink_count": self.eye_blink_count,
            "yawn_count": self.yawn_count,
            "fatigue_score": self.fatigue_score,
            "eyes_closed_duration": self.eyes_closed_duration,
            "yawning_duration": self.yawning_duration,
            "eyes_closed_total": self.eyes_closed_total,
            "yawning_total": self.yawning_total,
            "ear_counter": self.ear_counter,
            "mar_counter": self.mar_counter
        }
    
    def _calculate_fatigue_score(self) -> float:
        score: float = 0.0
        
        if self.ear_history:
            avg_ear = sum(self.ear_history) / len(self.ear_history)
            if avg_ear < self.ear_threshold:
                score += 0.4 * (self.ear_threshold - avg_ear) / self.ear_threshold
        
        if self.is_eyes_closed:
            score += min(0.3, self.eyes_closed_duration * 0.05)
        
        if self.is_yawning:
            score += min(0.2, self.yawning_duration * 0.05)
        
        if self.yawn_count > 0:
            score += min(0.3, self.yawn_count * 0.1)
        
        self.fatigue_score = min(1.0, score)
        return self.fatigue_score
    
    def get_fatigue_level(self) -> str:
        if self.fatigue_score < 0.2:
            return "清醒"
        elif self.fatigue_score < 0.4:
            return "轻微疲劳"
        elif self.fatigue_score < 0.6:
            return "中度疲劳"
        elif self.fatigue_score < 0.8:
            return "重度疲劳"
        else:
            return "极度疲劳"
    
    def get_fatigue_color(self) -> tuple:
        if self.fatigue_score < 0.3:
            return (0, 255, 0)
        elif self.fatigue_score < 0.6:
            return (0, 255, 255)
        else:
            return (0, 0, 255)
    
    def reset(self) -> None:
        self.ear_counter = 0
        self.mar_counter = 0
        self.eyes_closed_start_time = None
        self.yawning_start_time = None
        
        self.eye_blink_count = 0
        self.yawn_count = 0
        self.fatigue_score = 0.0
        
        self.ear_history.clear()
        self.mar_history.clear()
        
        self.eyes_closed_duration = 0.0
        self.yawning_duration = 0.0
        self.eyes_closed_total = 0.0
        self.yawning_total = 0.0
        
        self.is_eyes_closed = False
        self.is_yawning = False
