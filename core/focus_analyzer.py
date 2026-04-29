import time
from collections import deque
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any


class FocusAnalyzer:
    DISTRACTED_THRESHOLD = 3.0
    FOCUS_BLOCK_DURATION = 60.0
    
    def __init__(self,
                 distracted_threshold: float = DISTRACTED_THRESHOLD,
                 history_size: int = 500):
        self.distracted_threshold = distracted_threshold
        
        self.session_start_time: float = time.time()
        self.last_update_time: float = time.time()
        
        self.focus_duration: float = 0.0
        self.distracted_duration: float = 0.0
        
        self.distracted_count: int = 0
        self.distracted_start_time: Optional[float] = None
        self.current_distracted_duration: float = 0.0
        
        self.is_distracted: bool = False
        
        self.focus_history: Any = deque(maxlen=history_size)
        self.distraction_events: List[Dict[str, Any]] = []
        self.focus_blocks: List[Dict[str, Any]] = []
        
        self.current_focus_block_start: Optional[float] = None
        self.focus_score: float = 1.0
        
        self.total_eye_blinks: int = 0
        self.total_yawns: int = 0
        self.total_bad_posture: int = 0
        
        self.last_activity_time: float = time.time()
    
    def update(self, 
               is_eyes_closed: bool,
               is_yawning: bool,
               is_bad_posture: bool,
               fatigue_score: float,
               posture_score: float) -> Dict[str, Any]:
        current_time = time.time()
        time_delta = current_time - self.last_update_time
        self.last_update_time = current_time
        
        distracted: bool = False
        distracted_reason: List[str] = []
        
        if is_eyes_closed:
            distracted = True
            distracted_reason.append("闭眼")
        
        if is_yawning:
            distracted = True
            distracted_reason.append("打哈欠")
        
        if is_bad_posture:
            distracted = True
            distracted_reason.append("不良坐姿")
        
        if fatigue_score > 0.6:
            distracted = True
            distracted_reason.append("疲劳")
        
        if distracted:
            if not self.is_distracted:
                self.is_distracted = True
                self.distracted_start_time = current_time
                self.distracted_count += 1
                
                if self.current_focus_block_start:
                    block_duration = current_time - self.current_focus_block_start
                    if block_duration >= 10:
                        self.focus_blocks.append({
                            "start_time": self.current_focus_block_start,
                            "end_time": current_time,
                            "duration": block_duration
                        })
                    self.current_focus_block_start = None
            else:
                self.current_distracted_duration = current_time - self.distracted_start_time
                
                if self.current_distracted_duration >= self.distracted_threshold:
                    if not any(e["start_time"] == self.distracted_start_time for e in self.distraction_events):
                        self.distraction_events.append({
                            "start_time": self.distracted_start_time,
                            "end_time": None,
                            "duration": self.current_distracted_duration,
                            "reasons": distracted_reason
                        })
            
            self.distracted_duration += time_delta
        else:
            if self.is_distracted:
                if self.current_distracted_duration >= self.distracted_threshold:
                    for event in self.distraction_events:
                        if event["start_time"] == self.distracted_start_time:
                            event["end_time"] = current_time
                            event["duration"] = current_time - self.distracted_start_time
                
                self.current_focus_block_start = current_time
                
            self.is_distracted = False
            self.distracted_start_time = None
            self.current_distracted_duration = 0.0
            
            self.focus_duration += time_delta
            self.last_activity_time = current_time
        
        self._calculate_focus_score(fatigue_score, posture_score)
        
        if not self.current_focus_block_start and not self.is_distracted:
            self.current_focus_block_start = current_time
        
        self.focus_history.append({
            "time": current_time,
            "is_focused": not self.is_distracted,
            "fatigue_score": fatigue_score,
            "posture_score": posture_score
        })
        
        return {
            "is_distracted": self.is_distracted,
            "distracted_reason": distracted_reason if self.is_distracted else [],
            "current_distracted_duration": self.current_distracted_duration,
            "focus_duration": self.focus_duration,
            "distracted_duration": self.distracted_duration,
            "distracted_count": self.distracted_count,
            "focus_score": self.focus_score,
            "session_duration": current_time - self.session_start_time
        }
    
    def _calculate_focus_score(self, fatigue_score: float, posture_score: float) -> float:
        if not self.focus_history:
            self.focus_score = 1.0
            return self.focus_score
        
        recent_focus = list(self.focus_history)[-50:]
        focused_count = sum(1 for item in recent_focus if item["is_focused"])
        focus_ratio = focused_count / len(recent_focus) if recent_focus else 1.0
        
        distraction_penalty: float = 0.0
        if self.is_distracted:
            distraction_penalty = min(0.3, self.current_distracted_duration * 0.05)
        
        fatigue_penalty = fatigue_score * 0.3
        posture_penalty = (1.0 - posture_score) * 0.2
        
        score = focus_ratio * 0.5 - distraction_penalty - fatigue_penalty - posture_penalty
        self.focus_score = max(0.0, min(1.0, score + 0.5))
        
        return self.focus_score
    
    def get_focus_level(self) -> str:
        if self.focus_score >= 0.8:
            return "高度专注"
        elif self.focus_score >= 0.6:
            return "专注"
        elif self.focus_score >= 0.4:
            return "一般"
        elif self.focus_score >= 0.2:
            return "分心"
        else:
            return "严重分心"
    
    def get_focus_color(self) -> tuple:
        if self.focus_score >= 0.6:
            return (0, 255, 0)
        elif self.focus_score >= 0.4:
            return (0, 255, 255)
        else:
            return (0, 0, 255)
    
    def get_session_statistics(self) -> Dict[str, Any]:
        current_time = time.time()
        total_duration = current_time - self.session_start_time
        
        if total_duration == 0:
            return {
                "total_duration": 0,
                "focus_duration": 0,
                "distracted_duration": 0,
                "focus_ratio": 1.0,
                "distraction_count": 0,
                "avg_focus_block_duration": 0,
                "avg_distraction_duration": 0,
                "focus_blocks_count": 0
            }
        
        focus_ratio = self.focus_duration / total_duration
        
        avg_focus_block: float = 0.0
        if self.focus_blocks:
            avg_focus_block = sum(b["duration"] for b in self.focus_blocks) / len(self.focus_blocks)
        
        avg_distraction: float = 0.0
        valid_distractions = [e for e in self.distraction_events if e["end_time"] is not None]
        if valid_distractions:
            avg_distraction = sum(e["duration"] for e in valid_distractions) / len(valid_distractions)
        
        return {
            "total_duration": total_duration,
            "focus_duration": self.focus_duration,
            "distracted_duration": self.distracted_duration,
            "focus_ratio": focus_ratio,
            "distraction_count": self.distracted_count,
            "avg_focus_block_duration": avg_focus_block,
            "avg_distraction_duration": avg_distraction,
            "focus_blocks_count": len(self.focus_blocks)
        }
    
    def get_distraction_reasons_summary(self) -> Dict[str, int]:
        reason_counts: Dict[str, int] = {}
        for event in self.distraction_events:
            for reason in event["reasons"]:
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
        return reason_counts
    
    def reset(self) -> None:
        self.session_start_time = time.time()
        self.last_update_time = time.time()
        
        self.focus_duration = 0.0
        self.distracted_duration = 0.0
        
        self.distracted_count = 0
        self.distracted_start_time = None
        self.current_distracted_duration = 0.0
        
        self.is_distracted = False
        
        self.focus_history.clear()
        self.distraction_events.clear()
        self.focus_blocks.clear()
        
        self.current_focus_block_start = None
        self.focus_score = 1.0
        
        self.total_eye_blinks = 0
        self.total_yawns = 0
        self.total_bad_posture = 0
        
        self.last_activity_time = time.time()
