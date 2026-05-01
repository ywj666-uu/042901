import time
import json
import urllib.request
import urllib.error
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from collections import deque


class WeatherCondition(Enum):
    SUNNY = "sunny"
    PARTLY_CLOUDY = "partly_cloudy"
    CLOUDY = "cloudy"
    OVERCAST = "overcast"
    LIGHT_RAIN = "light_rain"
    HEAVY_RAIN = "heavy_rain"
    SNOW = "snow"
    FOG = "fog"
    UNKNOWN = "unknown"


WEATHER_CONDITION_NAMES = {
    WeatherCondition.SUNNY: "晴天",
    WeatherCondition.PARTLY_CLOUDY: "多云",
    WeatherCondition.CLOUDY: "阴天",
    WeatherCondition.OVERCAST: "阴",
    WeatherCondition.LIGHT_RAIN: "小雨",
    WeatherCondition.HEAVY_RAIN: "大雨",
    WeatherCondition.SNOW: "雪",
    WeatherCondition.FOG: "雾",
    WeatherCondition.UNKNOWN: "未知",
}


CHANGCHUN_SPRING_LIGHT_DATA = {
    "sunny": {
        "outdoor_illuminance": 100000,
        "indoor_factor": 0.15,
        "recommended_brightness": 0.8,
        "recommended_color_temp": 5000,
        "alert_frequency_multiplier": 1.0,
        "description": "长春春日暖阳高照",
    },
    "partly_cloudy": {
        "outdoor_illuminance": 50000,
        "indoor_factor": 0.12,
        "recommended_brightness": 0.6,
        "recommended_color_temp": 4500,
        "alert_frequency_multiplier": 0.9,
        "description": "长春春日多云",
    },
    "cloudy": {
        "outdoor_illuminance": 10000,
        "indoor_factor": 0.1,
        "recommended_brightness": 0.5,
        "recommended_color_temp": 4000,
        "alert_frequency_multiplier": 0.7,
        "description": "长春春日阴天",
    },
    "overcast": {
        "outdoor_illuminance": 5000,
        "indoor_factor": 0.08,
        "recommended_brightness": 0.4,
        "recommended_color_temp": 3500,
        "alert_frequency_multiplier": 0.5,
        "description": "长春春日阴云密布",
    },
    "light_rain": {
        "outdoor_illuminance": 8000,
        "indoor_factor": 0.08,
        "recommended_brightness": 0.45,
        "recommended_color_temp": 3800,
        "alert_frequency_multiplier": 0.6,
        "description": "长春春雨绵绵",
    },
    "heavy_rain": {
        "outdoor_illuminance": 3000,
        "indoor_factor": 0.06,
        "recommended_brightness": 0.35,
        "recommended_color_temp": 3200,
        "alert_frequency_multiplier": 0.4,
        "description": "长春大雨",
    },
    "snow": {
        "outdoor_illuminance": 6000,
        "indoor_factor": 0.09,
        "recommended_brightness": 0.5,
        "recommended_color_temp": 4200,
        "alert_frequency_multiplier": 0.6,
        "description": "长春春雪",
    },
    "fog": {
        "outdoor_illuminance": 2000,
        "indoor_factor": 0.05,
        "recommended_brightness": 0.3,
        "recommended_color_temp": 3000,
        "alert_frequency_multiplier": 0.3,
        "description": "长春春雾",
    },
}


CHANGCHUN_LOCATION = {
    "city": "长春",
    "city_cn": "长春市",
    "province": "吉林省",
    "latitude": 43.88,
    "longitude": 125.35,
    "timezone": "Asia/Shanghai",
}


@dataclass
class WeatherData:
    timestamp: float = field(default_factory=time.time)
    
    city: str = "长春"
    weather_condition: WeatherCondition = WeatherCondition.UNKNOWN
    weather_text: str = "未知"
    
    temperature: float = 15.0
    feels_like: float = 14.0
    humidity: float = 50.0
    wind_speed: float = 5.0
    wind_direction: str = "西南风"
    
    visibility: float = 10.0
    uv_index: float = 3.0
    pressure: float = 1013.0
    
    sunrise_time: str = "05:30"
    sunset_time: str = "18:30"
    day_length_hours: float = 13.0
    
    is_rainy: bool = False
    is_snowy: bool = False
    is_foggy: bool = False


@dataclass
class LightRecommendation:
    outdoor_illuminance: float = 50000.0
    estimated_indoor_illuminance: float = 5000.0
    
    recommended_screen_brightness: float = 0.6
    recommended_color_temperature: float = 4500.0
    
    alert_frequency_multiplier: float = 1.0
    should_dim_screen: bool = False
    should_enable_eye_care: bool = False
    
    weather_description: str = ""
    changchun_specific_note: str = ""


class ChangchunWeatherService:
    def __init__(self, use_mock_data: bool = True):
        self._use_mock_data = use_mock_data
        self._current_weather: Optional[WeatherData] = None
        self._last_fetch_time: float = 0.0
        self._fetch_interval_seconds: float = 1800.0
        
        self._weather_history: Any = deque(maxlen=24)
        
        self._on_weather_change: Optional[Callable[[WeatherData], None]] = None
        self._on_light_recommendation: Optional[Callable[[LightRecommendation], None]] = None
        
        self._mock_weather_index: int = 0
        self._mock_conditions = [
            WeatherCondition.SUNNY,
            WeatherCondition.PARTLY_CLOUDY,
            WeatherCondition.CLOUDY,
            WeatherCondition.LIGHT_RAIN,
            WeatherCondition.OVERCAST,
        ]
    
    def set_on_weather_change(self, callback: Callable[[WeatherData], None]):
        self._on_weather_change = callback
    
    def set_on_light_recommendation(self, callback: Callable[[LightRecommendation], None]):
        self._on_light_recommendation = callback
    
    def fetch_weather(self) -> Optional[WeatherData]:
        current_time = time.time()
        
        if (current_time - self._last_fetch_time < self._fetch_interval_seconds and
            self._current_weather is not None):
            return self._current_weather
        
        if self._use_mock_data:
            weather = self._generate_mock_weather()
        else:
            weather = self._fetch_from_api()
        
        old_weather = self._current_weather
        self._current_weather = weather
        self._last_fetch_time = current_time
        self._weather_history.append(weather)
        
        if old_weather is None or old_weather.weather_condition != weather.weather_condition:
            if self._on_weather_change:
                self._on_weather_change(weather)
        
        recommendation = self._generate_light_recommendation(weather)
        if self._on_light_recommendation:
            self._on_light_recommendation(recommendation)
        
        return weather
    
    def _generate_mock_weather(self) -> WeatherData:
        self._mock_weather_index = (self._mock_weather_index + 1) % len(self._mock_conditions)
        condition = self._mock_conditions[self._mock_weather_index]
        
        now = datetime.now()
        month = now.month
        
        base_temp = 15.0
        if 3 <= month <= 5:
            base_temp = 10.0 + (month - 3) * 8.0
        elif 6 <= month <= 8:
            base_temp = 25.0
        elif 9 <= month <= 11:
            base_temp = 20.0 - (month - 9) * 8.0
        else:
            base_temp = -5.0
        
        temp_variation = (time.time() % 3600) / 3600 * 10.0 - 5.0
        temperature = base_temp + temp_variation
        
        weather_text = WEATHER_CONDITION_NAMES.get(condition, "未知")
        
        is_rainy = condition in [WeatherCondition.LIGHT_RAIN, WeatherCondition.HEAVY_RAIN]
        is_snowy = condition == WeatherCondition.SNOW
        is_foggy = condition == WeatherCondition.FOG
        
        humidity = 50.0
        if is_rainy:
            humidity = 80.0
        elif is_snowy:
            humidity = 70.0
        elif is_foggy:
            humidity = 95.0
        
        return WeatherData(
            timestamp=time.time(),
            city="长春",
            weather_condition=condition,
            weather_text=weather_text,
            temperature=temperature,
            feels_like=temperature - 2.0,
            humidity=humidity,
            wind_speed=3.0 + (time.time() % 10),
            wind_direction="西南风",
            visibility=10.0 if not is_foggy else 0.5,
            uv_index=self._calculate_uv_index(condition, now.hour),
            pressure=1013.0 + (time.time() % 20) - 10,
            sunrise_time=self._get_sunrise_time(month),
            sunset_time=self._get_sunset_time(month),
            day_length_hours=self._get_day_length(month),
            is_rainy=is_rainy,
            is_snowy=is_snowy,
            is_foggy=is_foggy,
        )
    
    def _fetch_from_api(self) -> Optional[WeatherData]:
        try:
            api_urls = [
                f"https://wttr.in/changchun?format=j1",
            ]
            
            for url in api_urls:
                try:
                    req = urllib.request.Request(
                        url,
                        headers={'User-Agent': 'Mozilla/5.0'}
                    )
                    with urllib.request.urlopen(req, timeout=10) as response:
                        data = json.loads(response.read().decode('utf-8'))
                        return self._parse_weather_api(data)
                except:
                    continue
            
            return None
            
        except Exception as e:
            print(f"天气API获取失败: {e}，使用模拟数据")
            return self._generate_mock_weather()
    
    def _parse_weather_api(self, data: Dict) -> Optional[WeatherData]:
        try:
            current = data.get('current_condition', [{}])[0]
            
            temp_c = float(current.get('temp_C', 15))
            feels_like = float(current.get('FeelsLikeC', 15))
            humidity = float(current.get('humidity', 50))
            wind_speed = float(current.get('windspeedKmph', 0))
            wind_direction = current.get('winddir16Point', 'N')
            visibility = float(current.get('visibility', 10))
            uv_index = float(current.get('uvIndex', 3))
            pressure = float(current.get('pressure', 1013))
            
            weather_code = current.get('weatherCode', '113')
            condition = self._map_weather_code(weather_code)
            
            weather_text = current.get('weatherDesc', [{}])[0].get('value', '未知')
            
            astronomy = data.get('weather', [{}])[0].get('astronomy', [{}])[0]
            sunrise = astronomy.get('sunrise', '05:30')
            sunset = astronomy.get('sunset', '18:30')
            
            is_rainy = condition in [WeatherCondition.LIGHT_RAIN, WeatherCondition.HEAVY_RAIN]
            is_snowy = condition == WeatherCondition.SNOW
            is_foggy = condition == WeatherCondition.FOG
            
            return WeatherData(
                timestamp=time.time(),
                city="长春",
                weather_condition=condition,
                weather_text=weather_text,
                temperature=temp_c,
                feels_like=feels_like,
                humidity=humidity,
                wind_speed=wind_speed,
                wind_direction=wind_direction,
                visibility=visibility,
                uv_index=uv_index,
                pressure=pressure,
                sunrise_time=sunrise,
                sunset_time=sunset,
                day_length_hours=self._calculate_day_length(sunrise, sunset),
                is_rainy=is_rainy,
                is_snowy=is_snowy,
                is_foggy=is_foggy,
            )
        except Exception as e:
            print(f"天气数据解析失败: {e}")
            return None
    
    def _map_weather_code(self, code: str) -> WeatherCondition:
        code_map = {
            '113': WeatherCondition.SUNNY,
            '116': WeatherCondition.PARTLY_CLOUDY,
            '119': WeatherCondition.CLOUDY,
            '122': WeatherCondition.OVERCAST,
            '143': WeatherCondition.FOG,
            '176': WeatherCondition.LIGHT_RAIN,
            '179': WeatherCondition.SNOW,
            '182': WeatherCondition.LIGHT_RAIN,
            '185': WeatherCondition.LIGHT_RAIN,
            '200': WeatherCondition.LIGHT_RAIN,
            '227': WeatherCondition.SNOW,
            '230': WeatherCondition.SNOW,
            '248': WeatherCondition.FOG,
            '260': WeatherCondition.FOG,
            '263': WeatherCondition.LIGHT_RAIN,
            '266': WeatherCondition.LIGHT_RAIN,
            '281': WeatherCondition.LIGHT_RAIN,
            '284': WeatherCondition.LIGHT_RAIN,
            '293': WeatherCondition.LIGHT_RAIN,
            '296': WeatherCondition.LIGHT_RAIN,
            '299': WeatherCondition.HEAVY_RAIN,
            '302': WeatherCondition.HEAVY_RAIN,
            '305': WeatherCondition.HEAVY_RAIN,
            '308': WeatherCondition.HEAVY_RAIN,
            '311': WeatherCondition.LIGHT_RAIN,
            '314': WeatherCondition.LIGHT_RAIN,
            '317': WeatherCondition.SNOW,
            '320': WeatherCondition.SNOW,
            '323': WeatherCondition.SNOW,
            '326': WeatherCondition.SNOW,
            '329': WeatherCondition.SNOW,
            '332': WeatherCondition.SNOW,
            '335': WeatherCondition.SNOW,
            '338': WeatherCondition.SNOW,
            '350': WeatherCondition.SNOW,
            '353': WeatherCondition.LIGHT_RAIN,
            '356': WeatherCondition.HEAVY_RAIN,
            '359': WeatherCondition.HEAVY_RAIN,
            '362': WeatherCondition.LIGHT_RAIN,
            '365': WeatherCondition.LIGHT_RAIN,
            '368': WeatherCondition.SNOW,
            '371': WeatherCondition.SNOW,
            '374': WeatherCondition.LIGHT_RAIN,
            '377': WeatherCondition.SNOW,
            '386': WeatherCondition.LIGHT_RAIN,
            '389': WeatherCondition.HEAVY_RAIN,
            '392': WeatherCondition.SNOW,
            '395': WeatherCondition.SNOW,
        }
        return code_map.get(str(code), WeatherCondition.UNKNOWN)
    
    def _calculate_uv_index(self, condition: WeatherCondition, hour: int) -> float:
        if condition in [WeatherCondition.SUNNY, WeatherCondition.PARTLY_CLOUDY]:
            if 10 <= hour <= 14:
                return 7.0
            elif 9 <= hour <= 15:
                return 5.0
            else:
                return 2.0
        else:
            return 2.0
    
    def _get_sunrise_time(self, month: int) -> str:
        if 3 <= month <= 5:
            return f"{5 + (5 - month) // 2:02d}:{30:02d}"
        elif 6 <= month <= 8:
            return "04:30"
        elif 9 <= month <= 11:
            return f"{5 + (month - 8) // 2:02d}:{30:02d}"
        else:
            return "06:30"
    
    def _get_sunset_time(self, month: int) -> str:
        if 3 <= month <= 5:
            return f"{17 + (month - 2) // 2:02d}:{30:02d}"
        elif 6 <= month <= 8:
            return "19:30"
        elif 9 <= month <= 11:
            return f"{18 - (month - 9) // 2:02d}:{30:02d}"
        else:
            return "16:30"
    
    def _get_day_length(self, month: int) -> float:
        if 3 <= month <= 5:
            return 12.0 + (month - 2)
        elif 6 <= month <= 8:
            return 15.0
        elif 9 <= month <= 11:
            return 14.0 - (month - 9)
        else:
            return 9.0
    
    def _calculate_day_length(self, sunrise: str, sunset: str) -> float:
        try:
            sunrise_parts = sunrise.replace('AM', '').replace('PM', '').strip().split(':')
            sunset_parts = sunset.replace('AM', '').replace('PM', '').strip().split(':')
            
            sunrise_hour = int(sunrise_parts[0])
            sunset_hour = int(sunset_parts[0])
            
            if 'PM' in sunset and sunset_hour < 12:
                sunset_hour += 12
            
            return sunset_hour - sunrise_hour
        except:
            return 13.0
    
    def _generate_light_recommendation(self, weather: WeatherData) -> LightRecommendation:
        condition_key = weather.weather_condition.value
        weather_data = CHANGCHUN_SPRING_LIGHT_DATA.get(
            condition_key,
            CHANGCHUN_SPRING_LIGHT_DATA["partly_cloudy"]
        )
        
        outdoor_illum = weather_data["outdoor_illuminance"]
        indoor_factor = weather_data["indoor_factor"]
        estimated_indoor = outdoor_illum * indoor_factor
        
        now = datetime.now()
        hour = now.hour
        month = now.month
        
        is_spring = 3 <= month <= 5
        is_evening = 17 <= hour <= 20
        is_night = hour >= 20 or hour < 6
        
        brightness = weather_data["recommended_brightness"]
        color_temp = weather_data["recommended_color_temp"]
        
        if is_evening:
            brightness *= 0.9
            color_temp = max(2700, color_temp - 500)
        
        if is_night:
            brightness *= 0.7
            color_temp = 2700
        
        alert_multiplier = weather_data["alert_frequency_multiplier"]
        
        if weather.is_rainy:
            alert_multiplier *= 0.8
            color_temp = max(3000, color_temp - 300)
        
        if weather.is_foggy:
            alert_multiplier *= 0.5
            brightness *= 0.8
        
        changchun_note = self._get_changchun_specific_note(weather, is_spring, hour)
        
        should_dim = brightness < 0.5
        should_eye_care = (
            weather.is_rainy or
            weather.is_foggy or
            is_evening or
            weather.weather_condition in [WeatherCondition.OVERCAST, WeatherCondition.CLOUDY]
        )
        
        return LightRecommendation(
            outdoor_illuminance=outdoor_illum,
            estimated_indoor_illuminance=estimated_indoor,
            recommended_screen_brightness=brightness,
            recommended_color_temperature=color_temp,
            alert_frequency_multiplier=max(0.3, min(1.2, alert_multiplier)),
            should_dim_screen=should_dim,
            should_enable_eye_care=should_eye_care,
            weather_description=weather_data["description"],
            changchun_specific_note=changchun_note,
        )
    
    def _get_changchun_specific_note(self, weather: WeatherData, 
                                       is_spring: bool, hour: int) -> str:
        notes = []
        
        if is_spring:
            notes.append("长春春日")
        
        if weather.is_rainy:
            notes.append("春雨绵绵，注意护眼")
        
        if weather.temperature < 10:
            notes.append("气温较低，注意保暖")
        
        if 11 <= hour <= 13:
            notes.append("午餐时间，建议适当休息")
        
        if 14 <= hour <= 16:
            if weather.weather_condition in [WeatherCondition.SUNNY, WeatherCondition.PARTLY_CLOUDY]:
                notes.append("午后阳光充足，注意防紫外线")
        
        if not notes:
            notes.append("舒适环境")
        
        return "，".join(notes)
    
    def get_current_weather(self) -> Optional[WeatherData]:
        return self._current_weather
    
    def get_light_recommendation(self) -> Optional[LightRecommendation]:
        if self._current_weather is None:
            return None
        return self._generate_light_recommendation(self._current_weather)
    
    def get_weather_history(self) -> List[WeatherData]:
        return list(self._weather_history)
    
    def is_weather_good_for_outdoor(self) -> bool:
        if self._current_weather is None:
            return True
        
        good_conditions = [
            WeatherCondition.SUNNY,
            WeatherCondition.PARTLY_CLOUDY,
        ]
        
        return self._current_weather.weather_condition in good_conditions
    
    def force_refresh(self):
        self._last_fetch_time = 0.0
        return self.fetch_weather()
