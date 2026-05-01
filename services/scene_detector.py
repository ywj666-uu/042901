import time
import calendar
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import deque


class SceneType(Enum):
    UNKNOWN = "unknown"
    WORK = "work"
    STUDY = "study"
    LEISURE = "leisure"
    HOLIDAY = "holiday"
    SLEEP = "sleep"


SCENE_TYPE_NAMES = {
    SceneType.UNKNOWN: "未知",
    SceneType.WORK: "工作",
    SceneType.STUDY: "学习",
    SceneType.LEISURE: "休闲",
    SceneType.HOLIDAY: "假期",
    SceneType.SLEEP: "睡眠",
}


class PostureStrictness(Enum):
    STRICT = "strict"
    NORMAL = "normal"
    RELAXED = "relaxed"
    VERY_RELAXED = "very_relaxed"


@dataclass
class ChinaHoliday:
    name: str
    name_cn: str
    month: int
    day: int
    duration_days: int = 1
    is_lunar: bool = False
    is_observed: bool = True


CHINA_HOLIDAYS_2026 = [
    ChinaHoliday("New Year", "元旦", 1, 1, 3),
    ChinaHoliday("Spring Festival", "春节", 1, 29, 7, is_lunar=True),
    ChinaHoliday("Qingming Festival", "清明节", 4, 4, 3),
    ChinaHoliday("Labor Day", "劳动节", 5, 1, 5),
    ChinaHoliday("Dragon Boat Festival", "端午节", 5, 31, 3, is_lunar=True),
    ChinaHoliday("Mid-Autumn Festival", "中秋节", 10, 6, 3, is_lunar=True),
    ChinaHoliday("National Day", "国庆节", 10, 1, 7),
]

CHANGCHUN_SPECIAL_DAYS = [
    {"name": "Changchun Film Festival", "name_cn": "长春电影节", 
     "month": 8, "day_range": (20, 30), "description": "中国长春电影节"},
    {"name": "Jilin Ice Festival", "name_cn": "吉林雾凇冰雪节",
     "month": 1, "day_range": (1, 31), "description": "雾凇冰雪节"},
]


@dataclass
class SceneConfig:
    scene_type: SceneType = SceneType.WORK
    strictness: PostureStrictness = PostureStrictness.NORMAL
    
    ear_threshold_multiplier: float = 1.0
    head_tilt_threshold_multiplier: float = 1.0
    head_pitch_threshold_multiplier: float = 1.0
    shoulder_symmetry_threshold_multiplier: float = 1.0
    forward_head_threshold_multiplier: float = 1.0
    
    alert_frequency_multiplier: float = 1.0
    praise_frequency_multiplier: float = 1.0
    cooldown_multiplier: float = 1.0
    
    enable_posture_warnings: bool = True
    enable_fatigue_warnings: bool = True
    enable_praises: bool = True
    
    allow_lying_posture: bool = False
    allow_slouching: bool = False
    
    coach_mood_bias: str = "neutral"
    coach_friendliness_level: float = 0.5
    
    scene_name: str = ""
    scene_description: str = ""
    holiday_name: Optional[str] = None


WORK_SCENE_CONFIG = SceneConfig(
    scene_type=SceneType.WORK,
    strictness=PostureStrictness.STRICT,
    ear_threshold_multiplier=1.0,
    head_tilt_threshold_multiplier=1.0,
    head_pitch_threshold_multiplier=1.0,
    shoulder_symmetry_threshold_multiplier=1.0,
    forward_head_threshold_multiplier=1.0,
    alert_frequency_multiplier=1.0,
    praise_frequency_multiplier=1.0,
    cooldown_multiplier=1.0,
    enable_posture_warnings=True,
    enable_fatigue_warnings=True,
    enable_praises=True,
    allow_lying_posture=False,
    allow_slouching=False,
    coach_mood_bias="professional",
    coach_friendliness_level=0.3,
    scene_name="工作模式",
    scene_description="工作时间，保持良好坐姿",
)

STUDY_SCENE_CONFIG = SceneConfig(
    scene_type=SceneType.STUDY,
    strictness=PostureStrictness.STRICT,
    ear_threshold_multiplier=1.0,
    head_tilt_threshold_multiplier=1.0,
    head_pitch_threshold_multiplier=1.0,
    shoulder_symmetry_threshold_multiplier=1.0,
    forward_head_threshold_multiplier=1.0,
    alert_frequency_multiplier=1.0,
    praise_frequency_multiplier=1.2,
    cooldown_multiplier=1.0,
    enable_posture_warnings=True,
    enable_fatigue_warnings=True,
    enable_praises=True,
    allow_lying_posture=False,
    allow_slouching=False,
    coach_mood_bias="encouraging",
    coach_friendliness_level=0.6,
    scene_name="学习模式",
    scene_description="学习时间，专注高效",
)

LEISURE_SCENE_CONFIG = SceneConfig(
    scene_type=SceneType.LEISURE,
    strictness=PostureStrictness.RELAXED,
    ear_threshold_multiplier=1.5,
    head_tilt_threshold_multiplier=1.8,
    head_pitch_threshold_multiplier=2.0,
    shoulder_symmetry_threshold_multiplier=2.0,
    forward_head_threshold_multiplier=1.8,
    alert_frequency_multiplier=0.3,
    praise_frequency_multiplier=0.5,
    cooldown_multiplier=3.0,
    enable_posture_warnings=True,
    enable_fatigue_warnings=True,
    enable_praises=False,
    allow_lying_posture=False,
    allow_slouching=True,
    coach_mood_bias="friendly",
    coach_friendliness_level=0.9,
    scene_name="休闲模式",
    scene_description="休闲时间，放松一下",
)

HOLIDAY_SCENE_CONFIG = SceneConfig(
    scene_type=SceneType.HOLIDAY,
    strictness=PostureStrictness.VERY_RELAXED,
    ear_threshold_multiplier=2.0,
    head_tilt_threshold_multiplier=2.5,
    head_pitch_threshold_multiplier=3.0,
    shoulder_symmetry_threshold_multiplier=3.0,
    forward_head_threshold_multiplier=2.5,
    alert_frequency_multiplier=0.1,
    praise_frequency_multiplier=0.0,
    cooldown_multiplier=10.0,
    enable_posture_warnings=False,
    enable_fatigue_warnings=True,
    enable_praises=False,
    allow_lying_posture=True,
    allow_slouching=True,
    coach_mood_bias="chill",
    coach_friendliness_level=1.0,
    scene_name="假期模式",
    scene_description="假期时间，尽情放松",
)

SLEEP_SCENE_CONFIG = SceneConfig(
    scene_type=SceneType.SLEEP,
    strictness=PostureStrictness.VERY_RELAXED,
    ear_threshold_multiplier=3.0,
    head_tilt_threshold_multiplier=5.0,
    head_pitch_threshold_multiplier=5.0,
    shoulder_symmetry_threshold_multiplier=5.0,
    forward_head_threshold_multiplier=5.0,
    alert_frequency_multiplier=0.0,
    praise_frequency_multiplier=0.0,
    cooldown_multiplier=100.0,
    enable_posture_warnings=False,
    enable_fatigue_warnings=False,
    enable_praises=False,
    allow_lying_posture=True,
    allow_slouching=True,
    coach_mood_bias="silent",
    coach_friendliness_level=1.0,
    scene_name="睡眠模式",
    scene_description="睡眠时间，好好休息",
)


HOLIDAY_DIALECT_GUIDES = {
    "welcome": {
        "cn": "五一假期快乐！好好放松一下吧",
        "dialect": "五一快乐老铁！终于放假了，可劲儿造！",
        "mood": "friendly",
    },
    "relax_reminder": {
        "cn": "假期时间，不用那么标准，放松就好",
        "dialect": "我说老铁，这都放假了，整那么板正干啥？躺着歇会儿呗！",
        "mood": "friendly",
    },
    "fatigue_reminder": {
        "cn": "看了很久了，休息一下眼睛",
        "dialect": "我说老铁，这手机/电脑看老半天了吧？歇会儿眼睛呗？",
        "mood": "friendly",
    },
    "late_night_reminder": {
        "cn": "夜深了，该休息了",
        "dialect": "我说老铁，都啥时候了还不睡？赶紧躺下歇着吧！",
        "mood": "friendly",
    },
    "posture_advice": {
        "cn": "虽然是假期，也要注意保护颈椎",
        "dialect": "我说老铁，不是不让你躺，就是别总一个姿势，起来溜达溜达呗？",
        "mood": "friendly",
    },
    "holiday_greeting": {
        "cn": "祝您假期愉快！",
        "dialect": "假期快乐老铁！该吃吃该喝喝，啥事儿别往心里搁！",
        "mood": "friendly",
    },
}


class ChangchunHolidayCalendar:
    def __init__(self):
        self._holidays_2026 = CHINA_HOLIDAYS_2026
        self._special_days = CHANGCHUN_SPECIAL_DAYS
    
    def is_weekend(self, dt: Optional[datetime] = None) -> bool:
        if dt is None:
            dt = datetime.now()
        return dt.weekday() >= 5
    
    def is_holiday(self, dt: Optional[datetime] = None) -> Tuple[bool, Optional[str]]:
        if dt is None:
            dt = datetime.now()
        
        month = dt.month
        day = dt.day
        
        for holiday in self._holidays_2026:
            if holiday.month == month:
                if holiday.day <= day <= holiday.day + holiday.duration_days - 1:
                    return True, holiday.name_cn
        
        return False, None
    
    def is_labor_day_holiday(self, dt: Optional[datetime] = None) -> Tuple[bool, str]:
        if dt is None:
            dt = datetime.now()
        
        if dt.month == 5 and 1 <= dt.day <= 5:
            return True, f"五一劳动节（5月{dt.day}日）"
        
        return False, ""
    
    def is_changchun_special_day(self, dt: Optional[datetime] = None) -> Tuple[bool, Optional[str]]:
        if dt is None:
            dt = datetime.now()
        
        month = dt.month
        day = dt.day
        
        for special in self._special_days:
            if special["month"] == month:
                start, end = special["day_range"]
                if start <= day <= end:
                    return True, special["name_cn"]
        
        return False, None
    
    def get_current_holiday_info(self) -> Dict[str, Any]:
        now = datetime.now()
        
        is_holiday, holiday_name = self.is_holiday(now)
        is_labor, labor_info = self.is_labor_day_holiday(now)
        is_special, special_name = self.is_changchun_special_day(now)
        is_weekend = self.is_weekend(now)
        
        is_any_holiday = is_holiday or is_labor or is_weekend
        
        holiday_names = []
        if holiday_name:
            holiday_names.append(holiday_name)
        if is_labor:
            holiday_names.append(labor_info)
        if is_weekend:
            holiday_names.append("周末")
        
        return {
            "is_holiday": is_any_holiday,
            "is_labor_day": is_labor,
            "is_weekend": is_weekend,
            "is_special_day": is_special,
            "holiday_names": holiday_names,
            "current_date": now.strftime("%Y-%m-%d"),
            "current_time": now.strftime("%H:%M:%S"),
            "day_of_week": now.weekday(),
        }
    
    def get_scene_based_on_time(self) -> SceneType:
        now = datetime.now()
        hour = now.hour
        
        if 23 <= hour or hour < 6:
            return SceneType.SLEEP
        
        holiday_info = self.get_current_holiday_info()
        
        if holiday_info["is_holiday"]:
            if 10 <= hour < 22:
                return SceneType.HOLIDAY
            else:
                return SceneType.LEISURE
        
        if holiday_info["is_weekend"]:
            if 9 <= hour < 23:
                return SceneType.LEISURE
            else:
                return SceneType.LEISURE
        
        if 9 <= hour < 12 or 14 <= hour < 18:
            return SceneType.WORK
        
        if 19 <= hour < 22:
            return SceneType.LEISURE
        
        if 12 <= hour < 14:
            return SceneType.LEISURE
        
        return SceneType.LEISURE


class SceneDetector:
    def __init__(self):
        self._calendar = ChangchunHolidayCalendar()
        self._current_scene: SceneType = SceneType.UNKNOWN
        self._current_config: Optional[SceneConfig] = None
        
        self._scene_history: Any = deque(maxlen=60)
        self._last_scene_change: float = 0.0
        self._min_scene_duration_seconds: float = 300.0
        
        self._on_scene_change: Optional[Callable[[SceneType, SceneType, SceneConfig], None]] = None
        
        self._user_override: Optional[SceneType] = None
        
        self._detect_and_set_scene()
    
    def set_on_scene_change(self, callback: Callable[[SceneType, SceneType, SceneConfig], None]):
        self._on_scene_change = callback
    
    def set_user_override(self, scene_type: Optional[SceneType]):
        old_scene = self._current_scene
        self._user_override = scene_type
        
        if scene_type is None:
            self._detect_and_set_scene()
        else:
            self._current_scene = scene_type
            self._current_config = self._get_config_for_scene(scene_type)
            self._last_scene_change = time.time()
            
            if self._on_scene_change:
                self._on_scene_change(old_scene, scene_type, self._current_config)
    
    def _get_config_for_scene(self, scene_type: SceneType) -> SceneConfig:
        config_map = {
            SceneType.WORK: WORK_SCENE_CONFIG,
            SceneType.STUDY: STUDY_SCENE_CONFIG,
            SceneType.LEISURE: LEISURE_SCENE_CONFIG,
            SceneType.HOLIDAY: HOLIDAY_SCENE_CONFIG,
            SceneType.SLEEP: SLEEP_SCENE_CONFIG,
            SceneType.UNKNOWN: LEISURE_SCENE_CONFIG,
        }
        return config_map.get(scene_type, LEISURE_SCENE_CONFIG)
    
    def _detect_and_set_scene(self) -> SceneType:
        if self._user_override is not None:
            return self._user_override
        
        detected_scene = self._calendar.get_scene_based_on_time()
        
        if self._current_scene != detected_scene:
            current_time = time.time()
            
            if (self._current_scene == SceneType.UNKNOWN or
                current_time - self._last_scene_change > self._min_scene_duration_seconds):
                
                old_scene = self._current_scene
                self._current_scene = detected_scene
                self._current_config = self._get_config_for_scene(detected_scene)
                self._last_scene_change = current_time
                
                if self._on_scene_change and old_scene != SceneType.UNKNOWN:
                    self._on_scene_change(old_scene, detected_scene, self._current_config)
        
        self._scene_history.append(detected_scene)
        return self._current_scene
    
    def get_current_scene(self) -> SceneType:
        self._detect_and_set_scene()
        return self._current_scene
    
    def get_current_config(self) -> SceneConfig:
        if self._current_config is None:
            self._detect_and_set_scene()
        return self._current_config or LEISURE_SCENE_CONFIG
    
    def get_holiday_info(self) -> Dict[str, Any]:
        return self._calendar.get_current_holiday_info()
    
    def get_scene_name(self) -> str:
        return SCENE_TYPE_NAMES.get(self._current_scene, "未知")
    
    def is_holiday_mode(self) -> bool:
        return self._current_scene == SceneType.HOLIDAY
    
    def is_relaxed_mode(self) -> bool:
        return self._current_scene in [SceneType.LEISURE, SceneType.HOLIDAY, SceneType.SLEEP]
    
    def should_issue_posture_warning(self) -> bool:
        config = self.get_current_config()
        return config.enable_posture_warnings
    
    def should_issue_fatigue_warning(self) -> bool:
        config = self.get_current_config()
        return config.enable_fatigue_warnings
    
    def should_issue_praise(self) -> bool:
        config = self.get_current_config()
        return config.enable_praises
    
    def get_alert_multiplier(self) -> float:
        config = self.get_current_config()
        return config.alert_frequency_multiplier
    
    def get_cooldown_multiplier(self) -> float:
        config = self.get_current_config()
        return config.cooldown_multiplier
    
    def get_threshold_multiplier(self, threshold_type: str) -> float:
        config = self.get_current_config()
        multipliers = {
            "ear": config.ear_threshold_multiplier,
            "head_tilt": config.head_tilt_threshold_multiplier,
            "head_pitch": config.head_pitch_threshold_multiplier,
            "shoulder": config.shoulder_symmetry_threshold_multiplier,
            "forward_head": config.forward_head_threshold_multiplier,
        }
        return multipliers.get(threshold_type, 1.0)
    
    def get_coach_friendliness(self) -> float:
        config = self.get_current_config()
        return config.coach_friendliness_level
    
    def allow_lying_posture(self) -> bool:
        config = self.get_current_config()
        return config.allow_lying_posture
    
    def force_refresh(self):
        old_scene = self._current_scene
        self._last_scene_change = 0.0
        self._detect_and_set_scene()
        
        if self._current_scene != old_scene and self._on_scene_change:
            self._on_scene_change(old_scene, self._current_scene, self._current_config)
    
    def get_holiday_message(self, message_type: str = "welcome") -> Dict[str, Any]:
        message_data = HOLIDAY_DIALECT_GUIDES.get(message_type, {
            "cn": "",
            "dialect": "",
            "mood": "friendly",
        })
        
        holiday_info = self.get_holiday_info()
        
        return {
            "cn": message_data.get("cn", ""),
            "dialect": message_data.get("dialect", ""),
            "mood": message_data.get("mood", "friendly"),
            "is_holiday": holiday_info.get("is_holiday", False),
            "holiday_names": holiday_info.get("holiday_names", []),
        }
