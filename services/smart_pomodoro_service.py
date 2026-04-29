import time
import threading
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import deque


class PomodoroPhase(Enum):
    IDLE = "idle"
    WORKING = "working"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"


PHASE_NAMES = {
    PomodoroPhase.IDLE: "空闲",
    PomodoroPhase.WORKING: "工作中",
    PomodoroPhase.SHORT_BREAK: "短休息",
    PomodoroPhase.LONG_BREAK: "长休息",
}


@dataclass
class PomodoroConfig:
    work_duration: int = 25 * 60
    short_break_duration: int = 5 * 60
    long_break_duration: int = 15 * 60
    work_sessions_before_long_break: int = 4
    
    auto_adjust_enabled: bool = True
    min_work_duration: int = 15 * 60
    max_work_duration: int = 45 * 60
    min_break_duration: int = 3 * 60
    max_break_duration: int = 20 * 60
    
    focus_threshold_good: float = 0.7
    focus_threshold_bad: float = 0.3
    
    voice_enabled: bool = True
    notification_enabled: bool = True


@dataclass
class PomodoroSession:
    session_id: str = ""
    phase: PomodoroPhase = PomodoroPhase.IDLE
    start_time: float = 0.0
    expected_duration: float = 0.0
    actual_duration: float = 0.0
    avg_focus_score: float = 0.0
    completed: bool = False
    interrupted: bool = False


@dataclass
class PomodoroStatistics:
    total_work_sessions: int = 0
    total_break_sessions: int = 0
    total_work_duration: float = 0.0
    total_break_duration: float = 0.0
    avg_focus_during_work: float = 0.0
    completed_work_sessions: int = 0
    interrupted_work_sessions: int = 0


class SmartPomodoroService:
    def __init__(self, config: Optional[PomodoroConfig] = None):
        self.config = config or PomodoroConfig()
        
        self._current_phase: PomodoroPhase = PomodoroPhase.IDLE
        self._current_session: Optional[PomodoroSession] = None
        self._work_session_count: int = 0
        self._completed_sessions: List[PomodoroSession] = []
        self._statistics = PomodoroStatistics()
        
        self._phase_start_time: float = 0.0
        self._is_running: bool = False
        self._is_paused: bool = False
        self._pause_start_time: float = 0.0
        self._total_paused_time: float = 0.0
        
        self._focus_history: Any = deque(maxlen=60)
        self._current_avg_focus: float = 0.5
        
        self._timer_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        self._on_phase_change: Optional[Callable[[PomodoroPhase, PomodoroPhase], None]] = None
        self._on_timer_update: Optional[Callable[[float, float], None]] = None
        self._on_work_half: Optional[Callable[[], None]] = None
        self._on_break_half: Optional[Callable[[], None]] = None
        self._on_session_complete: Optional[Callable[[PomodoroSession], None]] = None
        
        self._half_way_notified: bool = False
    
    def start(self):
        if self._is_running:
            return
        
        self._is_running = True
        self._start_work_phase()
    
    def stop(self):
        with self._lock:
            self._is_running = False
            self._is_paused = False
            
            if self._current_session and not self._current_session.completed:
                self._current_session.actual_duration = time.time() - self._phase_start_time - self._total_paused_time
                self._current_session.interrupted = True
                self._completed_sessions.append(self._current_session)
            
            self._current_phase = PomodoroPhase.IDLE
            self._current_session = None
            self._work_session_count = 0
    
    def pause(self):
        if not self._is_running or self._is_paused:
            return
        
        self._is_paused = True
        self._pause_start_time = time.time()
    
    def resume(self):
        if not self._is_running or not self._is_paused:
            return
        
        if self._pause_start_time > 0:
            self._total_paused_time += time.time() - self._pause_start_time
        
        self._is_paused = False
        self._pause_start_time = 0.0
    
    def _start_work_phase(self):
        import uuid
        
        work_duration = self._calculate_adjusted_work_duration()
        
        old_phase = self._current_phase
        self._current_phase = PomodoroPhase.WORKING
        self._phase_start_time = time.time()
        self._total_paused_time = 0.0
        self._half_way_notified = False
        self._focus_history.clear()
        
        self._current_session = PomodoroSession(
            session_id=str(uuid.uuid4()),
            phase=PomodoroPhase.WORKING,
            start_time=self._phase_start_time,
            expected_duration=work_duration,
            actual_duration=0.0,
            avg_focus_score=0.0,
            completed=False,
            interrupted=False
        )
        
        if self._on_phase_change:
            self._on_phase_change(old_phase, self._current_phase)
    
    def _start_short_break(self):
        import uuid
        
        break_duration = self._calculate_adjusted_break_duration(False)
        
        old_phase = self._current_phase
        self._current_phase = PomodoroPhase.SHORT_BREAK
        self._phase_start_time = time.time()
        self._total_paused_time = 0.0
        self._half_way_notified = False
        
        self._current_session = PomodoroSession(
            session_id=str(uuid.uuid4()),
            phase=PomodoroPhase.SHORT_BREAK,
            start_time=self._phase_start_time,
            expected_duration=break_duration,
            actual_duration=0.0,
            avg_focus_score=0.0,
            completed=False,
            interrupted=False
        )
        
        if self._on_phase_change:
            self._on_phase_change(old_phase, self._current_phase)
    
    def _start_long_break(self):
        import uuid
        
        break_duration = self._calculate_adjusted_break_duration(True)
        
        old_phase = self._current_phase
        self._current_phase = PomodoroPhase.LONG_BREAK
        self._phase_start_time = time.time()
        self._total_paused_time = 0.0
        self._half_way_notified = False
        
        self._current_session = PomodoroSession(
            session_id=str(uuid.uuid4()),
            phase=PomodoroPhase.LONG_BREAK,
            start_time=self._phase_start_time,
            expected_duration=break_duration,
            actual_duration=0.0,
            avg_focus_score=0.0,
            completed=False,
            interrupted=False
        )
        
        self._work_session_count = 0
        
        if self._on_phase_change:
            self._on_phase_change(old_phase, self._current_phase)
    
    def _calculate_adjusted_work_duration(self) -> float:
        if not self.config.auto_adjust_enabled or len(self._focus_history) < 10:
            return self.config.work_duration
        
        avg_focus = self._current_avg_focus
        
        if avg_focus >= self.config.focus_threshold_good:
            adjustment = min(10 * 60, (avg_focus - 0.7) * 2000)
            return min(self.config.max_work_duration, self.config.work_duration + adjustment)
        elif avg_focus <= self.config.focus_threshold_bad:
            adjustment = min(10 * 60, (0.3 - avg_focus) * 2000)
            return max(self.config.min_work_duration, self.config.work_duration - adjustment)
        else:
            return self.config.work_duration
    
    def _calculate_adjusted_break_duration(self, is_long_break: bool) -> float:
        base_duration = self.config.long_break_duration if is_long_break else self.config.short_break_duration
        min_duration = self.config.min_break_duration
        max_duration = self.config.max_break_duration
        
        if not self.config.auto_adjust_enabled:
            return base_duration
        
        if len(self._focus_history) < 10:
            return base_duration
        
        avg_focus = self._current_avg_focus
        
        if avg_focus <= self.config.focus_threshold_bad:
            adjustment = min(5 * 60, (0.3 - avg_focus) * 1000)
            return min(max_duration, base_duration + adjustment)
        elif avg_focus >= self.config.focus_threshold_good:
            adjustment = min(2 * 60, (avg_focus - 0.7) * 1000)
            return max(min_duration, base_duration - adjustment)
        else:
            return base_duration
    
    def update_focus_score(self, focus_score: float):
        if not self._is_running:
            return
        
        with self._lock:
            self._focus_history.append(focus_score)
            
            if len(self._focus_history) > 0:
                self._current_avg_focus = sum(self._focus_history) / len(self._focus_history)
            
            if self._current_session:
                self._current_session.avg_focus_score = self._current_avg_focus
    
    def tick(self) -> Dict[str, Any]:
        if not self._is_running or self._is_paused:
            return {
                "phase": self._current_phase,
                "phase_name": PHASE_NAMES.get(self._current_phase, "未知"),
                "is_running": self._is_running,
                "is_paused": self._is_paused,
                "remaining": 0.0,
                "elapsed": 0.0,
                "duration": 0.0,
                "work_session_count": self._work_session_count,
                "avg_focus": self._current_avg_focus
            }
        
        current_time = time.time()
        elapsed = current_time - self._phase_start_time - self._total_paused_time
        
        expected_duration = self._current_session.expected_duration if self._current_session else 0.0
        remaining = max(0.0, expected_duration - elapsed)
        
        if not self._half_way_notified and elapsed >= expected_duration / 2:
            self._half_way_notified = True
            if self._current_phase == PomodoroPhase.WORKING:
                if self._on_work_half:
                    self._on_work_half()
            else:
                if self._on_break_half:
                    self._on_break_half()
        
        if remaining <= 0:
            self._complete_current_phase()
        
        if self._on_timer_update:
            self._on_timer_update(elapsed, remaining)
        
        return {
            "phase": self._current_phase,
            "phase_name": PHASE_NAMES.get(self._current_phase, "未知"),
            "is_running": self._is_running,
            "is_paused": self._is_paused,
            "remaining": remaining,
            "elapsed": elapsed,
            "duration": expected_duration,
            "work_session_count": self._work_session_count,
            "avg_focus": self._current_avg_focus
        }
    
    def _complete_current_phase(self):
        if self._current_session:
            self._current_session.actual_duration = self._current_session.expected_duration
            self._current_session.completed = True
            self._completed_sessions.append(self._current_session)
            
            if self._current_phase == PomodoroPhase.WORKING:
                self._work_session_count += 1
                self._statistics.total_work_sessions += 1
                self._statistics.total_work_duration += self._current_session.expected_duration
                self._statistics.completed_work_sessions += 1
            else:
                self._statistics.total_break_sessions += 1
                self._statistics.total_break_duration += self._current_session.expected_duration
            
            if self._on_session_complete:
                self._on_session_complete(self._current_session)
        
        if self._current_phase == PomodoroPhase.WORKING:
            if self._work_session_count >= self.config.work_sessions_before_long_break:
                self._start_long_break()
            else:
                self._start_short_break()
        elif self._current_phase in [PomodoroPhase.SHORT_BREAK, PomodoroPhase.LONG_BREAK]:
            self._start_work_phase()
    
    def skip_phase(self):
        if not self._is_running:
            return
        
        if self._current_session:
            self._current_session.actual_duration = time.time() - self._phase_start_time - self._total_paused_time
            self._current_session.interrupted = True
            self._completed_sessions.append(self._current_session)
            
            if self._current_phase == PomodoroPhase.WORKING:
                self._statistics.interrupted_work_sessions += 1
        
        if self._current_phase == PomodoroPhase.WORKING:
            if self._work_session_count >= self.config.work_sessions_before_long_break - 1:
                self._start_long_break()
            else:
                self._work_session_count += 1
                self._start_short_break()
        elif self._current_phase in [PomodoroPhase.SHORT_BREAK, PomodoroPhase.LONG_BREAK]:
            self._start_work_phase()
    
    def get_current_phase(self) -> PomodoroPhase:
        return self._current_phase
    
    def get_phase_name(self) -> str:
        return PHASE_NAMES.get(self._current_phase, "未知")
    
    def get_remaining_time(self) -> float:
        if not self._is_running or not self._current_session:
            return 0.0
        
        if self._is_paused:
            return self._current_session.expected_duration - (self._pause_start_time - self._phase_start_time - self._total_paused_time)
        
        elapsed = time.time() - self._phase_start_time - self._total_paused_time
        return max(0.0, self._current_session.expected_duration - elapsed)
    
    def get_statistics(self) -> PomodoroStatistics:
        return self._statistics
    
    def format_time(self, seconds: float) -> str:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"
    
    def set_on_phase_change(self, callback: Callable[[PomodoroPhase, PomodoroPhase], None]):
        self._on_phase_change = callback
    
    def set_on_timer_update(self, callback: Callable[[float, float], None]):
        self._on_timer_update = callback
    
    def set_on_work_half(self, callback: Callable[[], None]):
        self._on_work_half = callback
    
    def set_on_break_half(self, callback: Callable[[], None]):
        self._on_break_half = callback
    
    def set_on_session_complete(self, callback: Callable[[PomodoroSession], None]):
        self._on_session_complete = callback
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
    
    def reset(self):
        with self._lock:
            self._is_running = False
            self._is_paused = False
            self._current_phase = PomodoroPhase.IDLE
            self._current_session = None
            self._work_session_count = 0
            self._phase_start_time = 0.0
            self._pause_start_time = 0.0
            self._total_paused_time = 0.0
            self._focus_history.clear()
            self._current_avg_focus = 0.5
            self._half_way_notified = False
            self._completed_sessions.clear()
            self._statistics = PomodoroStatistics()
