import time
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from collections import deque
from datetime import datetime
from enum import Enum
from abc import ABC, abstractmethod

from .changchun_weather_service import (
    ChangchunWeatherService,
    WeatherData,
    WeatherCondition,
    LightRecommendation,
    CHANGCHUN_SPRING_LIGHT_DATA,
)


class AdaptationMode(Enum):
    AUTO = "auto"
    SPRING = "spring"
    SUMMER = "summer"
    AUTUMN = "autumn"
    WINTER = "winter"
    CUSTOM = "custom"


@dataclass
class DynamicThresholds:
    ear_threshold: float = 0.25
    mar_threshold: float = 0.6
    head_tilt_threshold: float = 15.0
    head_yaw_threshold: float = 20.0
    head_pitch_threshold: float = 25.0
    
    alert_cooldown: float = 5.0
    praise_cooldown: float = 30.0
    
    critical_eyes_closed_seconds: float = 5.0


@dataclass
class DisplayAdjustment:
    screen_brightness_multiplier: float = 1.0
    color_temperature_kelvin: float = 5000.0
    contrast_multiplier: float = 1.0
    saturation_multiplier: float = 1.0
    
    eye_care_mode_enabled: bool = False
    blue_light_filter_level: float = 0.0
    
    is_rainy_mode: bool = False
    is_night_mode: bool = False


@dataclass
class AdaptationState:
    adaptation_mode: AdaptationMode = AdaptationMode.AUTO
    
    current_weather_condition: str = "unknown"
    current_alert_multiplier: float = 1.0
    
    indoor_illuminance_estimate: float = 5000.0
    is_low_light_environment: bool = False
    
    last_adaptation_time: float = 0.0
    adaptation_count: int = 0
    
    consecutive_low_light_hours: float = 0.0


class IAdaptationObserver(ABC):
    @abstractmethod
    def on_thresholds_changed(self, thresholds: DynamicThresholds):
        pass
    
    @abstractmethod
    def on_display_adjusted(self, adjustment: DisplayAdjustment):
        pass
    
    @abstractmethod
    def on_weather_alert(self, message: str, is_important: bool):
        pass


class FullSceneAdaptationService:
    def __init__(self,
                 weather_service: Optional[ChangchunWeatherService] = None,
                 mode: AdaptationMode = AdaptationMode.AUTO):
        
        self._weather_service = weather_service or ChangchunWeatherService()
        self._mode = mode
        
        self._base_thresholds = DynamicThresholds()
        self._current_thresholds = DynamicThresholds()
        self._current_adjustment = DisplayAdjustment()
        self._state = AdaptationState()
        
        self._observers: List[IAdaptationObserver] = []
        
        self._indoor_light_history: Any = deque(maxlen=60)
        self._weather_history: Any = deque(maxlen=24)
        
        self._last_weather_fetch: float = 0.0
        self._weather_fetch_interval: float = 1800.0
        
        self._spring_adaptation_factors = {
            "sunny": {"alert_mult": 1.0, "ear_offset": 0.0, "cooldown_mult": 1.0},
            "partly_cloudy": {"alert_mult": 0.9, "ear_offset": -0.02, "cooldown_mult": 1.1},
            "cloudy": {"alert_mult": 0.7, "ear_offset": -0.03, "cooldown_mult": 1.3},
            "overcast": {"alert_mult": 0.5, "ear_offset": -0.04, "cooldown_mult": 1.5},
            "light_rain": {"alert_mult": 0.6, "ear_offset": -0.035, "cooldown_mult": 1.4},
            "heavy_rain": {"alert_mult": 0.4, "ear_offset": -0.05, "cooldown_mult": 1.8},
            "fog": {"alert_mult": 0.3, "ear_offset": -0.06, "cooldown_mult": 2.0},
        }
        
        self._seasonal_color_temperatures = {
            AdaptationMode.SPRING: {
                "sunny": 5000,
                "cloudy": 4200,
                "rainy": 3500,
                "night": 2700,
            },
            AdaptationMode.SUMMER: {
                "sunny": 5500,
                "cloudy": 4500,
                "rainy": 3800,
                "night": 3000,
            },
            AdaptationMode.AUTUMN: {
                "sunny": 4800,
                "cloudy": 4000,
                "rainy": 3300,
                "night": 2500,
            },
            AdaptationMode.WINTER: {
                "sunny": 5200,
                "cloudy": 4300,
                "rainy": 3600,
                "night": 2700,
            },
        }
    
    def register_observer(self, observer: IAdaptationObserver):
        if observer not in self._observers:
            self._observers.append(observer)
    
    def unregister_observer(self, observer: IAdaptationObserver):
        if observer in self._observers:
            self._observers.remove(observer)
    
    def set_mode(self, mode: AdaptationMode):
        old_mode = self._mode
        self._mode = mode
        
        if old_mode != mode:
            self._notify_weather_alert(
                f"已切换到{self._get_mode_name(mode)}模式",
                False
            )
            self._perform_adaptation()
    
    def _get_mode_name(self, mode: AdaptationMode) -> str:
        names = {
            AdaptationMode.AUTO: "自动",
            AdaptationMode.SPRING: "春季",
            AdaptationMode.SUMMER: "夏季",
            AdaptationMode.AUTUMN: "秋季",
            AdaptationMode.WINTER: "冬季",
            AdaptationMode.CUSTOM: "自定义",
        }
        return names.get(mode, "未知")
    
    def update_indoor_light(self, brightness: float):
        self._indoor_light_history.append(brightness)
        
        if len(self._indoor_light_history) >= 10:
            recent = list(self._indoor_light_history)[-10:]
            avg = sum(recent) / len(recent)
            
            old_is_low = self._state.is_low_light_environment
            self._state.is_low_light_environment = avg < 60.0
            
            if old_is_low != self._state.is_low_light_environment:
                self._perform_adaptation()
    
    def fetch_and_adapt(self) -> bool:
        current_time = time.time()
        
        if current_time - self._last_weather_fetch < self._weather_fetch_interval:
            return True
        
        weather = self._weather_service.fetch_weather()
        
        if weather is None:
            return False
        
        self._last_weather_fetch = current_time
        self._weather_history.append(weather)
        
        old_condition = self._state.current_weather_condition
        new_condition = weather.weather_condition.value
        
        self._state.current_weather_condition = new_condition
        
        if old_condition != new_condition:
            self._notify_weather_alert(
                self._get_weather_change_message(weather),
                self._is_important_weather_change(weather)
            )
        
        self._perform_adaptation()
        
        return True
    
    def _get_weather_change_message(self, weather: WeatherData) -> str:
        messages = {
            "sunny": "天气转晴，长春春日暖阳高照",
            "partly_cloudy": "天气多云，长春春日多云",
            "cloudy": "天气转阴，长春春日阴天",
            "overcast": "阴云密布，长春春日阴云",
            "light_rain": "开始下小雨，长春春雨绵绵",
            "heavy_rain": "雨势加大，长春大雨",
            "fog": "起雾了，长春春雾",
        }
        
        base_msg = messages.get(weather.weather_condition.value, 
                                 f"天气变化: {weather.weather_text}")
        
        return f"{base_msg}，当前温度 {weather.temperature:.1f}°C"
    
    def _is_important_weather_change(self, weather: WeatherData) -> bool:
        important_conditions = [
            "heavy_rain",
            "fog",
            "snow",
        ]
        return weather.weather_condition.value in important_conditions
    
    def _perform_adaptation(self):
        weather = self._weather_service.get_current_weather()
        light_rec = self._weather_service.get_light_recommendation()
        
        if weather is None or light_rec is None:
            return
        
        current_time = time.time()
        hour = datetime.now().hour
        month = datetime.now().month
        
        effective_mode = self._determine_effective_mode(month)
        
        condition_key = weather.weather_condition.value
        
        adaptation_factor = self._spring_adaptation_factors.get(
            condition_key,
            self._spring_adaptation_factors["partly_cloudy"]
        )
        
        self._adapt_thresholds(adaptation_factor, weather, hour)
        self._adapt_display(effective_mode, weather, light_rec, hour)
        
        self._state.current_alert_multiplier = light_rec.alert_frequency_multiplier
        self._state.indoor_illuminance_estimate = light_rec.estimated_indoor_illuminance
        self._state.last_adaptation_time = current_time
        self._state.adaptation_count += 1
    
    def _determine_effective_mode(self, month: int) -> AdaptationMode:
        if self._mode != AdaptationMode.AUTO:
            return self._mode
        
        if 3 <= month <= 5:
            return AdaptationMode.SPRING
        elif 6 <= month <= 8:
            return AdaptationMode.SUMMER
        elif 9 <= month <= 11:
            return AdaptationMode.AUTUMN
        else:
            return AdaptationMode.WINTER
    
    def _adapt_thresholds(self,
                          factor: Dict,
                          weather: WeatherData,
                          hour: int):
        
        self._current_thresholds.ear_threshold = max(
            0.18,
            self._base_thresholds.ear_threshold + factor.get("ear_offset", 0.0)
        )
        
        cooldown_mult = factor.get("cooldown_mult", 1.0)
        
        if self._state.is_low_light_environment:
            cooldown_mult *= 1.3
        
        self._current_thresholds.alert_cooldown = (
            self._base_thresholds.alert_cooldown * cooldown_mult
        )
        self._current_thresholds.praise_cooldown = (
            self._base_thresholds.praise_cooldown * cooldown_mult
        )
        
        self._notify_thresholds_changed()
    
    def _adapt_display(self,
                       mode: AdaptationMode,
                       weather: WeatherData,
                       light_rec: LightRecommendation,
                       hour: int):
        
        season_temps = self._seasonal_color_temperatures.get(
            mode,
            self._seasonal_color_temperatures[AdaptationMode.SPRING]
        )
        
        is_night = hour >= 19 or hour < 6
        is_rainy = weather.is_rainy or weather.is_foggy
        is_cloudy = weather.weather_condition in [
            WeatherCondition.CLOUDY,
            WeatherCondition.OVERCAST,
            WeatherCondition.FOG,
        ]
        
        if is_night:
            color_temp = season_temps["night"]
        elif is_rainy:
            color_temp = season_temps["rainy"]
        elif is_cloudy:
            color_temp = season_temps["cloudy"]
        else:
            color_temp = season_temps["sunny"]
        
        brightness = light_rec.recommended_screen_brightness
        
        if is_night:
            brightness *= 0.8
            color_temp = min(color_temp, 3000)
        
        if is_rainy:
            brightness *= 0.9
        
        eye_care = light_rec.should_enable_eye_care or is_night
        
        blue_light_level = 0.0
        if eye_care:
            if is_night:
                blue_light_level = 0.6
            elif is_cloudy or is_rainy:
                blue_light_level = 0.3
        
        self._current_adjustment = DisplayAdjustment(
            screen_brightness_multiplier=brightness,
            color_temperature_kelvin=color_temp,
            contrast_multiplier=0.95 if is_cloudy else 1.0,
            saturation_multiplier=0.9 if is_rainy else 1.0,
            eye_care_mode_enabled=eye_care,
            blue_light_filter_level=blue_light_level,
            is_rainy_mode=is_rainy,
            is_night_mode=is_night,
        )
        
        self._notify_display_adjusted()
    
    def _notify_thresholds_changed(self):
        for observer in self._observers:
            try:
                observer.on_thresholds_changed(self._current_thresholds)
            except Exception as e:
                print(f"Observer error (thresholds): {e}")
    
    def _notify_display_adjusted(self):
        for observer in self._observers:
            try:
                observer.on_display_adjusted(self._current_adjustment)
            except Exception as e:
                print(f"Observer error (display): {e}")
    
    def _notify_weather_alert(self, message: str, is_important: bool):
        for observer in self._observers:
            try:
                observer.on_weather_alert(message, is_important)
            except Exception as e:
                print(f"Observer error (alert): {e}")
    
    def get_current_thresholds(self) -> DynamicThresholds:
        return self._current_thresholds
    
    def get_current_display_adjustment(self) -> DisplayAdjustment:
        return self._current_adjustment
    
    def get_state(self) -> AdaptationState:
        return self._state
    
    def get_alert_multiplier(self) -> float:
        return self._state.current_alert_multiplier
    
    def should_reduce_alerts(self) -> bool:
        return self._state.current_alert_multiplier < 0.8
    
    def get_changchun_specific_info(self) -> Dict[str, Any]:
        weather = self._weather_service.get_current_weather()
        light_rec = self._weather_service.get_light_recommendation()
        
        info = {
            "city": "长春",
            "province": "吉林省",
            "current_mode": self._mode.value,
        }
        
        if weather:
            info.update({
                "weather_text": weather.weather_text,
                "temperature": weather.temperature,
                "feels_like": weather.feels_like,
                "humidity": weather.humidity,
                "wind_speed": weather.wind_speed,
                "is_rainy": weather.is_rainy,
                "is_foggy": weather.is_foggy,
                "sunrise": weather.sunrise_time,
                "sunset": weather.sunset_time,
            })
        
        if light_rec:
            info.update({
                "recommended_brightness": light_rec.recommended_screen_brightness,
                "recommended_color_temp": light_rec.recommended_color_temperature,
                "alert_multiplier": light_rec.alert_frequency_multiplier,
                "weather_description": light_rec.weather_description,
                "changchun_note": light_rec.changchun_specific_note,
            })
        
        return info
    
    def get_changchun_spring_tips(self) -> List[str]:
        tips = [
            "长春春日早晚温差大，注意适时增减衣物",
            "春季多风，注意眼部保湿",
            "春雨绵绵时，建议开启护眼模式",
            "午后阳光充足，注意防紫外线",
            "长春春季昼夜长短变化快，注意调整作息",
            "风沙天气时，建议减少户外活动",
            "清明前后气温多变，注意保暖",
            "五一前后是长春最佳赏花时节",
        ]
        
        import random
        return random.sample(tips, 3)
    
    def force_adaptation(self):
        self._last_weather_fetch = 0.0
        self.fetch_and_adapt()
