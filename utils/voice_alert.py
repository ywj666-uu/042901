import time
import threading
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass, field
from queue import Queue, Empty


@dataclass
class AlertConfig:
    cooldown_period: float = 5.0
    voice_enabled: bool = True
    visual_enabled: bool = True
    voice_rate: int = 150
    voice_volume: float = 0.8


@dataclass
class AlertEvent:
    alert_type: str
    message: str
    timestamp: float
    duration: float = 0.0


FATIGUE_MESSAGES = [
    "检测到您可能疲劳，请休息一下",
    "您看起来有些困倦，建议站起来活动一下",
    "注意休息，长时间工作容易疲劳"
]

POSTURE_MESSAGES = [
    "您的坐姿不正确，请调整坐姿",
    "请保持正确的坐姿，抬头挺胸",
    "检测到不良坐姿，请注意调整"
]

DISTRACTION_MESSAGES = [
    "您似乎有些分心，请专注工作",
    "检测到分心状态，请集中注意力",
    "请注意专注当前任务"
]


class AlertService:
    ALERT_TYPES = ["fatigue", "posture", "distraction", "custom"]
    
    def __init__(self, config: Optional[AlertConfig] = None):
        self.config = config or AlertConfig()
        
        self._engine: Optional[Any] = None
        self._message_queue: Queue = Queue()
        self._speaking_thread: Optional[threading.Thread] = None
        self._running = False
        
        self._last_alert_time: Dict[str, float] = {
            "fatigue": 0.0,
            "posture": 0.0,
            "distraction": 0.0,
            "custom": 0.0
        }
        
        self._message_index: Dict[str, int] = {
            "fatigue": 0,
            "posture": 0,
            "distraction": 0
        }
        
        self._alert_history: list = []
        
        self.on_alert_start: Optional[Callable[[str], None]] = None
        self.on_alert_end: Optional[Callable[[str], None]] = None
        
        self._init_engine()
    
    def _init_engine(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty('rate', self.config.voice_rate)
            self._engine.setProperty('volume', self.config.voice_volume)
            
            voices = self._engine.getProperty('voices')
            if voices:
                for voice in voices:
                    if 'chinese' in voice.name.lower() or 'zh' in voice.id.lower():
                        self._engine.setProperty('voice', voice.id)
                        break
        except ImportError:
            try:
                import win32com.client
                self._engine = win32com.client.Dispatch("SAPI.SpVoice")
                self._engine.Rate = self.config.voice_rate // 10
            except ImportError:
                self._engine = None
                print("警告: 未找到语音引擎。请安装 pyttsx3 或 pywin32")
    
    def _speak_worker(self):
        while self._running:
            try:
                message = self._message_queue.get(timeout=0.5)
                if message is None:
                    continue
                
                if self.on_alert_start:
                    self.on_alert_start(message)
                
                self._speak_message(message)
                
                if self.on_alert_end:
                    self.on_alert_end(message)
                    
            except Empty:
                continue
    
    def _speak_message(self, message: str):
        if self._engine is None:
            return
        
        try:
            if hasattr(self._engine, 'say'):
                self._engine.say(message)
                self._engine.runAndWait()
            elif hasattr(self._engine, 'Speak'):
                self._engine.Speak(message)
        except Exception as e:
            print(f"语音播报错误: {e}")
    
    def _check_cooldown(self, alert_type: str) -> bool:
        current_time = time.time()
        last_time = self._last_alert_time.get(alert_type, 0.0)
        
        if current_time - last_time < self.config.cooldown_period:
            return False
        
        self._last_alert_time[alert_type] = current_time
        return True
    
    def alert_fatigue(self) -> bool:
        if not self.config.voice_enabled:
            return False
        
        if not self._check_cooldown("fatigue"):
            return False
        
        msg_idx = self._message_index["fatigue"]
        message = FATIGUE_MESSAGES[msg_idx]
        self._message_index["fatigue"] = (msg_idx + 1) % len(FATIGUE_MESSAGES)
        
        if self.config.voice_enabled:
            self._message_queue.put(message)
        
        self._alert_history.append(AlertEvent(
            alert_type="fatigue",
            message=message,
            timestamp=time.time()
        ))
        
        return True
    
    def alert_posture(self, issues: list = None) -> bool:
        if not self.config.voice_enabled:
            return False
        
        if not self._check_cooldown("posture"):
            return False
        
        if issues:
            issue_str = "、".join(issues)
            message = f"检测到{issue_str}，请调整坐姿"
        else:
            msg_idx = self._message_index["posture"]
            message = POSTURE_MESSAGES[msg_idx]
            self._message_index["posture"] = (msg_idx + 1) % len(POSTURE_MESSAGES)
        
        if self.config.voice_enabled:
            self._message_queue.put(message)
        
        self._alert_history.append(AlertEvent(
            alert_type="posture",
            message=message,
            timestamp=time.time()
        ))
        
        return True
    
    def alert_distraction(self) -> bool:
        if not self.config.voice_enabled:
            return False
        
        if not self._check_cooldown("distraction"):
            return False
        
        msg_idx = self._message_index["distraction"]
        message = DISTRACTION_MESSAGES[msg_idx]
        self._message_index["distraction"] = (msg_idx + 1) % len(DISTRACTION_MESSAGES)
        
        if self.config.voice_enabled:
            self._message_queue.put(message)
        
        self._alert_history.append(AlertEvent(
            alert_type="distraction",
            message=message,
            timestamp=time.time()
        ))
        
        return True
    
    def alert_custom(self, message: str, alert_type: str = "custom") -> bool:
        if not self.config.voice_enabled:
            return False
        
        if not self._check_cooldown(alert_type):
            return False
        
        if self.config.voice_enabled:
            self._message_queue.put(message)
        
        self._alert_history.append(AlertEvent(
            alert_type=alert_type,
            message=message,
            timestamp=time.time()
        ))
        
        return True
    
    def start(self):
        if self._running:
            return
        
        self._running = True
        self._speaking_thread = threading.Thread(target=self._speak_worker, daemon=True)
        self._speaking_thread.start()
    
    def stop(self):
        self._running = False
        if self._speaking_thread:
            self._speaking_thread.join(timeout=2.0)
    
    def reset_cooldown(self):
        for key in self._last_alert_time:
            self._last_alert_time[key] = 0.0
    
    def get_alert_history(self) -> list:
        return self._alert_history.copy()
    
    def get_alert_count_by_type(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for event in self._alert_history:
            counts[event.alert_type] = counts.get(event.alert_type, 0) + 1
        return counts
    
    def clear_history(self):
        self._alert_history.clear()
    
    def is_available(self) -> bool:
        return self._engine is not None
    
    def update_config(self,
                      cooldown_period: Optional[float] = None,
                      voice_enabled: Optional[bool] = None,
                      visual_enabled: Optional[bool] = None,
                      voice_rate: Optional[int] = None,
                      voice_volume: Optional[float] = None):
        if cooldown_period is not None:
            self.config.cooldown_period = cooldown_period
        
        if voice_enabled is not None:
            self.config.voice_enabled = voice_enabled
        
        if visual_enabled is not None:
            self.config.visual_enabled = visual_enabled
        
        if voice_rate is not None:
            self.config.voice_rate = voice_rate
            if self._engine:
                if hasattr(self._engine, 'setProperty'):
                    self._engine.setProperty('rate', voice_rate)
                elif hasattr(self._engine, 'Rate'):
                    self._engine.Rate = voice_rate // 10
        
        if voice_volume is not None:
            self.config.voice_volume = max(0.0, min(1.0, voice_volume))
            if self._engine and hasattr(self._engine, 'setProperty'):
                self._engine.setProperty('volume', self.config.voice_volume)
