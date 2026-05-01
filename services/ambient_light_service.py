import time
import threading
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from collections import deque
from enum import Enum


class LightLevel(Enum):
    UNKNOWN = "unknown"
    TOO_DARK = "too_dark"
    DIM = "dim"
    NORMAL = "normal"
    BRIGHT = "bright"
    TOO_BRIGHT = "too_bright"


LIGHT_LEVEL_NAMES = {
    LightLevel.UNKNOWN: "未知",
    LightLevel.TOO_DARK: "太暗",
    LightLevel.DIM: "偏暗",
    LightLevel.NORMAL: "正常",
    LightLevel.BRIGHT: "偏亮",
    LightLevel.TOO_BRIGHT: "太亮",
}


@dataclass
class LightConfig:
    too_dark_threshold: float = 40.0
    dim_threshold: float = 65.0
    bright_threshold: float = 200.0
    too_bright_threshold: float = 240.0
    
    smooth_window_size: int = 30
    alert_cooldown: float = 60.0
    auto_adjust_enabled: bool = True


@dataclass
class LightReading:
    brightness: float
    timestamp: float
    light_level: LightLevel


@dataclass
class UIStylePreset:
    name: str
    background_color: str
    text_color: str
    accent_color: str
    contrast_ratio: float


DARK_MODE_STYLE = UIStylePreset(
    name="dark",
    background_color="#1a1a2e",
    text_color="#e8e8e8",
    accent_color="#00d9ff",
    contrast_ratio=12.0
)

NORMAL_MODE_STYLE = UIStylePreset(
    name="normal",
    background_color="#f0f2f5",
    text_color="#333333",
    accent_color="#667eea",
    contrast_ratio=4.5
)

BRIGHT_MODE_STYLE = UIStylePreset(
    name="bright",
    background_color="#ffffff",
    text_color="#000000",
    accent_color="#0066cc",
    contrast_ratio=8.0
)


class AmbientLightService:
    def __init__(self, config: Optional[LightConfig] = None):
        self.config = config or LightConfig()
        
        self._brightness_history: Any = deque(maxlen=self.config.smooth_window_size)
        self._readings: List[LightReading] = []
        self._current_level: LightLevel = LightLevel.UNKNOWN
        self._smoothed_brightness: float = 128.0
        
        self._last_alert_time: float = 0.0
        self._last_level_change_time: float = 0.0
        
        self._on_brightness_change: Optional[Callable[[float, LightLevel], None]] = None
        self._on_light_level_change: Optional[Callable[[LightLevel, LightLevel], None]] = None
        self._on_alert_needed: Optional[Callable[[str, LightLevel], None]] = None
        
        self._consecutive_good_readings: int = 0
        self._lock = threading.Lock()
    
    def analyze_frame_brightness(self, frame: Any) -> float:
        if frame is None:
            return self._smoothed_brightness
        
        try:
            np = self._get_numpy()
            cv2 = self._get_cv2()
            
            if len(frame.shape) == 3:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            else:
                gray = frame
            
            brightness = float(np.mean(gray))
            
            with self._lock:
                self._brightness_history.append(brightness)
                
                if len(self._brightness_history) >= 5:
                    recent = list(self._brightness_history)[-5:]
                    self._smoothed_brightness = sum(recent) / len(recent)
                else:
                    self._smoothed_brightness = brightness
                
                new_level = self._determine_light_level(self._smoothed_brightness)
                
                old_level = self._current_level
                if new_level != old_level:
                    self._current_level = new_level
                    self._last_level_change_time = time.time()
                    
                    if self._on_light_level_change:
                        self._on_light_level_change(old_level, new_level)
                
                reading = LightReading(
                    brightness=self._smoothed_brightness,
                    timestamp=time.time(),
                    light_level=self._current_level
                )
                self._readings.append(reading)
                
                if len(self._readings) > 1000:
                    self._readings = self._readings[-500:]
                
                if self._on_brightness_change:
                    self._on_brightness_change(self._smoothed_brightness, self._current_level)
                
                self._check_and_alert()
            
            return self._smoothed_brightness
            
        except Exception as e:
            print(f"亮度分析错误: {e}")
            return self._smoothed_brightness
    
    def _get_numpy(self) -> Any:
        import numpy as np
        return np
    
    def _get_cv2(self) -> Any:
        import cv2
        return cv2
    
    def _determine_light_level(self, brightness: float) -> LightLevel:
        if brightness < self.config.too_dark_threshold:
            return LightLevel.TOO_DARK
        elif brightness < self.config.dim_threshold:
            return LightLevel.DIM
        elif brightness > self.config.too_bright_threshold:
            return LightLevel.TOO_BRIGHT
        elif brightness > self.config.bright_threshold:
            return LightLevel.BRIGHT
        else:
            return LightLevel.NORMAL
    
    def _check_and_alert(self):
        current_time = time.time()
        
        if current_time - self._last_alert_time < self.config.alert_cooldown:
            return
        
        if self._current_level in [LightLevel.TOO_DARK, LightLevel.TOO_BRIGHT]:
            self._last_alert_time = current_time
            
            if self._on_alert_needed:
                alert_type = "too_dark" if self._current_level == LightLevel.TOO_DARK else "too_bright"
                self._on_alert_needed(alert_type, self._current_level)
    
    def get_current_brightness(self) -> float:
        return self._smoothed_brightness
    
    def get_current_light_level(self) -> LightLevel:
        return self._current_level
    
    def get_light_level_name(self) -> str:
        return LIGHT_LEVEL_NAMES.get(self._current_level, "未知")
    
    def get_suggested_ui_style(self) -> UIStylePreset:
        if self._current_level in [LightLevel.TOO_DARK, LightLevel.DIM]:
            return DARK_MODE_STYLE
        elif self._current_level in [LightLevel.BRIGHT, LightLevel.TOO_BRIGHT]:
            return BRIGHT_MODE_STYLE
        else:
            return NORMAL_MODE_STYLE
    
    def get_brightness_statistics(self) -> Dict[str, Any]:
        if not self._readings:
            return {
                "current_brightness": self._smoothed_brightness,
                "current_level": self._current_level.value,
                "min_brightness": 0.0,
                "max_brightness": 0.0,
                "avg_brightness": 0.0,
                "reading_count": 0
            }
        
        brightness_values = [r.brightness for r in self._readings]
        
        return {
            "current_brightness": self._smoothed_brightness,
            "current_level": self._current_level.value,
            "min_brightness": min(brightness_values),
            "max_brightness": max(brightness_values),
            "avg_brightness": sum(brightness_values) / len(brightness_values),
            "reading_count": len(self._readings)
        }
    
    def set_on_brightness_change(self, callback: Callable[[float, LightLevel], None]):
        self._on_brightness_change = callback
    
    def set_on_light_level_change(self, callback: Callable[[LightLevel, LightLevel], None]):
        self._on_light_level_change = callback
    
    def set_on_alert_needed(self, callback: Callable[[str, LightLevel], None]):
        self._on_alert_needed = callback
    
    def reset(self):
        with self._lock:
            self._brightness_history.clear()
            self._readings.clear()
            self._current_level = LightLevel.UNKNOWN
            self._smoothed_brightness = 128.0
            self._last_alert_time = 0.0
            self._last_level_change_time = 0.0
            self._consecutive_good_readings = 0
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        
        if 'smooth_window_size' in kwargs:
            self._brightness_history = deque(maxlen=self.config.smooth_window_size)
