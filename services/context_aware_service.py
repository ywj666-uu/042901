import time
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from collections import deque
from enum import Enum
from datetime import datetime


class ArousalLevel(Enum):
    ALERT = "alert"
    SLIGHTLY_TIRED = "slightly_tired"
    TIRED = "tired"
    VERY_TIRED = "very_tired"
    EXTREMELY_TIRED = "extremely_tired"
    CRITICAL = "critical"


AROUSAL_LEVEL_NAMES = {
    ArousalLevel.ALERT: "清醒",
    ArousalLevel.SLIGHTLY_TIRED: "轻微困倦",
    ArousalLevel.TIRED: "困倦",
    ArousalLevel.VERY_TIRED: "非常困倦",
    ArousalLevel.EXTREMELY_TIRED: "极度困倦",
    ArousalLevel.CRITICAL: "危险！即将入睡",
}


class ContextType(Enum):
    BRIGHT_DAY = "bright_day"
    NORMAL_DAY = "normal_day"
    DIM_DAY = "dim_day"
    BRIGHT_NIGHT = "bright_night"
    DARK_NIGHT = "dark_night"
    VERY_DARK_NIGHT = "very_dark_night"


@dataclass
class ArousalMetrics:
    arousal_level: ArousalLevel = ArousalLevel.ALERT
    arousal_score: float = 1.0
    
    consecutive_eyes_closed_seconds: float = 0.0
    consecutive_low_ear_seconds: float = 0.0
    yawn_frequency_last_minute: float = 0.0
    
    head_drop_detection_count: int = 0
    head_roll_excessive_count: int = 0
    
    is_critical_state: bool = False
    critical_start_time: float = 0.0
    
    recent_blink_rate: float = 0.0
    blink_duration_ms: float = 0.0


@dataclass
class SessionMetrics:
    session_start_time: float = 0.0
    total_active_seconds: float = 0.0
    consecutive_focus_minutes: float = 0.0
    
    praise_count: int = 0
    warning_count: int = 0
    critical_warning_count: int = 0
    
    current_engagement_score: float = 1.0
    fatigue_accumulation_score: float = 0.0


@dataclass
class EnvironmentContext:
    light_level: float = 128.0
    light_category: str = "normal"
    
    hour_of_day: int = 12
    is_night_time: bool = False
    
    is_low_light_and_night: bool = False
    is_very_dark: bool = False


@dataclass
class PraiseDecayConfig:
    initial_cooldown: float = 30.0
    max_cooldown: float = 120.0
    decay_rate: float = 0.1
    
    engagement_threshold_high: float = 0.8
    engagement_threshold_low: float = 0.4
    
    praise_variation_min_count: int = 3
    enable_praise_decay: bool = True
    enable_content_variation: bool = True


@dataclass
class EmergencyConfig:
    critical_eyes_closed_threshold: float = 5.0
    critical_low_ear_threshold: float = 0.15
    critical_consecutive_low_ear_seconds: float = 8.0
    
    emergency_voice_rate_multiplier: float = 1.3
    emergency_volume_multiplier: float = 1.2
    
    enable_emergency_break: bool = True
    repeat_emergency_warning_count: int = 2
    emergency_repeat_interval_seconds: float = 1.0


@dataclass
class ContextConfig:
    praise_decay: PraiseDecayConfig = field(default_factory=PraiseDecayConfig)
    emergency: EmergencyConfig = field(default_factory=EmergencyConfig)
    
    night_start_hour: int = 19
    night_end_hour: int = 7
    
    low_light_threshold: float = 50.0
    very_dark_threshold: float = 25.0
    bright_light_threshold: float = 200.0
    
    enable_context_aware: bool = True
    enable_light_reminder: bool = True


STANDARD_EMERGENCY_MESSAGES = [
    "警告！检测到极度疲劳！请立即停止工作！",
    "危险！即将入睡！请站起来活动一下！",
    "紧急！请立即停止，休息一下！",
]

NORTHEAST_EMERGENCY_MESSAGES = [
    "哎呀妈呀，要栽了！赶紧醒醒！",
    "我说老铁，这眼睛都快闭上了！赶紧站起来溜达溜达！",
    "整啥呢？都要睡着了！赶紧去洗把脸！",
    "危险危险！再这样下去要睡着了！",
]

SICHUAN_EMERGENCY_MESSAGES = [
    "遭不住了哇？赶紧起来活动一哈！",
    "眼睛都闭起了！赶紧切洗个脸！",
    "要遭起！再这样要睡着了！",
]

GUANGDONG_EMERGENCY_MESSAGES = [
    "危险啦！就快瞓着咗！",
    "快啲起身活动下啦！",
    "眼瞓啦！快啲洗个面清醒下！",
]

HENAN_EMERGENCY_MESSAGES = [
    "不中不中！眼都闭上了！",
    "赶紧醒醒！再这样要睡着了！",
    "起来活动活动中不中？",
]


EMERGENCY_MESSAGES_BY_DIALECT = {
    "standard": STANDARD_EMERGENCY_MESSAGES,
    "northeast": NORTHEAST_EMERGENCY_MESSAGES,
    "sichuan": SICHUAN_EMERGENCY_MESSAGES,
    "guangdong": GUANGDONG_EMERGENCY_MESSAGES,
    "henan": HENAN_EMERGENCY_MESSAGES,
}


class ContextAwareService:
    def __init__(self, config: Optional[ContextConfig] = None):
        self.config = config or ContextConfig()
        
        self._session_metrics = SessionMetrics()
        self._arousal_metrics = ArousalMetrics()
        self._environment_context = EnvironmentContext()
        
        self._ear_history: Any = deque(maxlen=300)
        self._mar_history: Any = deque(maxlen=300)
        self._eyes_closed_timestamps: Any = deque(maxlen=100)
        self._yawn_timestamps: Any = deque(maxlen=50)
        self._praise_timestamps: Any = deque(maxlen=50)
        
        self._consecutive_eyes_closed_start: Optional[float] = None
        self._last_update_time: float = time.time()
        
        self._on_critical_state: Optional[Callable[[ArousalMetrics, str], None]] = None
        self._on_arousal_change: Optional[Callable[[ArousalLevel, ArousalLevel], None]] = None
        self._on_eye_safety_reminder: Optional[Callable[[str], None]] = None
        self._on_context_change: Optional[Callable[[ContextType, EnvironmentContext], None]] = None
        
        self._current_context_type: ContextType = ContextType.NORMAL_DAY
        
        self._praise_decay_counter: int = 0
        self._current_praise_variation_index: int = 0
        self._last_praise_type: str = ""
        self._consecutive_same_praise_count: int = 0
        
        self._critical_state_active: bool = False
        self._last_emergency_alert_time: float = 0.0
        self._emergency_repeat_count: int = 0
        
        self._light_reminder_shown: bool = False
        self._last_light_reminder_time: float = 0.0
    
    def _get_current_hour(self) -> int:
        return datetime.now().hour
    
    def _is_night_time(self) -> bool:
        hour = self._get_current_hour()
        return hour >= self.config.night_start_hour or hour < self.config.night_end_hour
    
    def set_on_critical_state(self, callback: Callable[[ArousalMetrics, str], None]):
        self._on_critical_state = callback
    
    def set_on_arousal_change(self, callback: Callable[[ArousalLevel, ArousalLevel], None]):
        self._on_arousal_change = callback
    
    def set_on_eye_safety_reminder(self, callback: Callable[[str], None]):
        self._on_eye_safety_reminder = callback
    
    def set_on_context_change(self, callback: Callable[[ContextType, EnvironmentContext], None]):
        self._on_context_change = callback
    
    def start_session(self):
        self._session_metrics = SessionMetrics(session_start_time=time.time())
        self._arousal_metrics = ArousalMetrics()
        self._ear_history.clear()
        self._mar_history.clear()
        self._eyes_closed_timestamps.clear()
        self._yawn_timestamps.clear()
        self._praise_timestamps.clear()
        self._consecutive_eyes_closed_start = None
        self._praise_decay_counter = 0
        self._current_praise_variation_index = 0
        self._critical_state_active = False
        self._light_reminder_shown = False
        self._update_environment_context()
    
    def update_environment_context(self, light_level: float):
        self._environment_context.light_level = light_level
        self._environment_context.hour_of_day = self._get_current_hour()
        self._environment_context.is_night_time = self._is_night_time()
        
        if light_level < self.config.very_dark_threshold:
            self._environment_context.light_category = "very_dark"
            self._environment_context.is_very_dark = True
        elif light_level < self.config.low_light_threshold:
            self._environment_context.light_category = "dim"
            self._environment_context.is_very_dark = False
        elif light_level > self.config.bright_light_threshold:
            self._environment_context.light_category = "bright"
            self._environment_context.is_very_dark = False
        else:
            self._environment_context.light_category = "normal"
            self._environment_context.is_very_dark = False
        
        self._environment_context.is_low_light_and_night = (
            self._environment_context.is_night_time and
            self._environment_context.light_category in ["dim", "very_dark"]
        )
        
        old_context = self._current_context_type
        new_context = self._determine_context_type()
        
        if old_context != new_context:
            self._current_context_type = new_context
            if self._on_context_change:
                self._on_context_change(new_context, self._environment_context)
        
        self._check_and_issue_light_reminder()
    
    def _determine_context_type(self) -> ContextType:
        is_night = self._environment_context.is_night_time
        light_cat = self._environment_context.light_category
        
        if not is_night:
            if light_cat == "bright":
                return ContextType.BRIGHT_DAY
            elif light_cat in ["dim", "very_dark"]:
                return ContextType.DIM_DAY
            else:
                return ContextType.NORMAL_DAY
        else:
            if light_cat == "very_dark":
                return ContextType.VERY_DARK_NIGHT
            elif light_cat == "dim":
                return ContextType.DARK_NIGHT
            else:
                return ContextType.BRIGHT_NIGHT
    
    def _check_and_issue_light_reminder(self):
        if not self.config.enable_light_reminder:
            return
        
        current_time = time.time()
        
        if self._environment_context.is_low_light_and_night:
            if not self._light_reminder_shown:
                if current_time - self._last_light_reminder_time > 300.0:
                    self._light_reminder_shown = True
                    self._last_light_reminder_time = current_time
                    
                    if self._on_eye_safety_reminder:
                        if self._environment_context.light_category == "very_dark":
                            self._on_eye_safety_reminder(
                                "环境光线极暗且为夜间，建议开启护眼模式或适当增加光线"
                            )
                        else:
                            self._on_eye_safety_reminder(
                                "环境光线较暗且为夜间，是否需要开启护眼模式？"
                            )
        else:
            self._light_reminder_shown = False
    
    def update_arousal_metrics(self,
                                 ear: float,
                                 mar: float,
                                 is_eyes_closed: bool,
                                 is_yawning: bool,
                                 head_pitch: float = 0.0,
                                 head_roll: float = 0.0):
        current_time = time.time()
        time_delta = current_time - self._last_update_time
        self._last_update_time = current_time
        
        self._ear_history.append(ear)
        self._mar_history.append(mar)
        
        old_arousal = self._arousal_metrics.arousal_level
        
        if is_eyes_closed:
            if self._consecutive_eyes_closed_start is None:
                self._consecutive_eyes_closed_start = current_time
            
            consecutive_duration = current_time - self._consecutive_eyes_closed_start
            self._arousal_metrics.consecutive_eyes_closed_seconds = consecutive_duration
            
            if consecutive_duration >= 0.5:
                self._eyes_closed_timestamps.append(current_time)
            
            if consecutive_duration >= self.config.emergency.critical_eyes_closed_threshold:
                self._arousal_metrics.is_critical_state = True
                self._arousal_metrics.critical_start_time = current_time
                self._handle_critical_state()
        else:
            if self._consecutive_eyes_closed_start is not None:
                closed_duration = current_time - self._consecutive_eyes_closed_start
                if closed_duration >= 0.1:
                    self._arousal_metrics.blink_duration_ms = closed_duration * 1000
            
            self._consecutive_eyes_closed_start = None
            self._arousal_metrics.consecutive_eyes_closed_seconds = 0.0
            
            if self._critical_state_active:
                self._critical_state_active = False
                self._emergency_repeat_count = 0
        
        if is_yawning:
            self._yawn_timestamps.append(current_time)
        
        one_minute_ago = current_time - 60.0
        recent_yawns = [t for t in self._yawn_timestamps if t > one_minute_ago]
        self._arousal_metrics.yawn_frequency_last_minute = len(recent_yawns)
        
        if abs(head_pitch) > 30.0:
            self._arousal_metrics.head_drop_detection_count += 1
        
        if abs(head_roll) > 20.0:
            self._arousal_metrics.head_roll_excessive_count += 1
        
        self._calculate_arousal_score()
        
        new_arousal = self._arousal_metrics.arousal_level
        if old_arousal != new_arousal and self._on_arousal_change:
            self._on_arousal_change(old_arousal, new_arousal)
        
        if current_time - self._session_metrics.session_start_time > 0:
            self._session_metrics.total_active_seconds = current_time - self._session_metrics.session_start_time
        
        return self._arousal_metrics
    
    def _calculate_arousal_score(self):
        score: float = 1.0
        
        if len(self._ear_history) >= 30:
            recent_ear = list(self._ear_history)[-30:]
            avg_ear = sum(recent_ear) / len(recent_ear)
            if avg_ear < 0.2:
                score *= 0.5
            elif avg_ear < 0.25:
                score *= 0.7
        
        if self._arousal_metrics.consecutive_eyes_closed_seconds > 0:
            closed_seconds = self._arousal_metrics.consecutive_eyes_closed_seconds
            if closed_seconds >= 5.0:
                score *= 0.1
            elif closed_seconds >= 3.0:
                score *= 0.3
            elif closed_seconds >= 1.0:
                score *= 0.6
        
        if self._arousal_metrics.yawn_frequency_last_minute > 0:
            yawn_factor = min(0.7, 1.0 - self._arousal_metrics.yawn_frequency_last_minute * 0.15)
            score *= yawn_factor
        
        self._arousal_metrics.arousal_score = max(0.0, score)
        
        if score >= 0.8:
            self._arousal_metrics.arousal_level = ArousalLevel.ALERT
        elif score >= 0.6:
            self._arousal_metrics.arousal_level = ArousalLevel.SLIGHTLY_TIRED
        elif score >= 0.4:
            self._arousal_metrics.arousal_level = ArousalLevel.TIRED
        elif score >= 0.2:
            self._arousal_metrics.arousal_level = ArousalLevel.VERY_TIRED
        elif score >= 0.1:
            self._arousal_metrics.arousal_level = ArousalLevel.EXTREMELY_TIRED
        else:
            self._arousal_metrics.arousal_level = ArousalLevel.CRITICAL
    
    def _handle_critical_state(self):
        if not self.config.emergency.enable_emergency_break:
            return
        
        if self._critical_state_active:
            current_time = time.time()
            if (current_time - self._last_emergency_alert_time < 
                self.config.emergency.emergency_repeat_interval_seconds):
                return
            
            if self._emergency_repeat_count >= self.config.emergency.repeat_emergency_warning_count:
                return
        
        self._critical_state_active = True
        self._last_emergency_alert_time = time.time()
        self._emergency_repeat_count += 1
        
        if self._on_critical_state:
            emergency_msg = self._get_emergency_message("northeast")
            self._on_critical_state(self._arousal_metrics, emergency_msg)
    
    def should_issue_praise(self, 
                             consecutive_good_posture_count: int,
                             focus_score: float,
                             dialect: str = "standard") -> Tuple[bool, str, Dict[str, Any]]:
        if not self.config.praise_decay.enable_praise_decay:
            return True, "", {}
        
        current_time = time.time()
        
        effective_cooldown = self._calculate_effective_praise_cooldown(focus_score)
        
        if self._praise_timestamps:
            last_praise = self._praise_timestamps[-1]
            if current_time - last_praise < effective_cooldown:
                return False, "", {"cooldown_remaining": effective_cooldown - (current_time - last_praise)}
        
        if consecutive_good_posture_count < 5:
            return False, "", {"need_more_count": 5 - consecutive_good_posture_count}
        
        praise_message = self._get_varied_praise_message(dialect, focus_score)
        
        self._praise_timestamps.append(current_time)
        self._session_metrics.praise_count += 1
        self._praise_decay_counter += 1
        
        modify_params: Dict[str, Any] = {}
        
        if self._should_modify_praise_for_context():
            modify_params = self._get_context_modified_praise_params()
        
        return True, praise_message, modify_params
    
    def _calculate_effective_praise_cooldown(self, focus_score: float) -> float:
        base_cooldown = self.config.praise_decay.initial_cooldown
        max_cooldown = self.config.praise_decay.max_cooldown
        decay_rate = self.config.praise_decay.decay_rate
        
        session_minutes = self._session_metrics.total_active_seconds / 60.0
        
        time_decay = min(1.0, session_minutes * decay_rate / 30.0)
        
        if focus_score >= self.config.praise_decay.engagement_threshold_high:
            focus_factor = 0.0
        elif focus_score <= self.config.praise_decay.engagement_threshold_low:
            focus_factor = 0.5
        else:
            focus_factor = 0.25
        
        total_decay = time_decay + focus_factor
        
        effective_cooldown = base_cooldown + (max_cooldown - base_cooldown) * total_decay
        
        return min(max_cooldown, effective_cooldown)
    
    def _get_varied_praise_message(self, dialect: str, focus_score: float) -> str:
        if not self.config.praise_decay.enable_content_variation:
            return ""
        
        praise_by_dialect = {
            "standard": [
                "太棒了！你的坐姿非常标准！",
                "完美！继续保持这个姿势！",
                "优秀！这是正确的坐姿！",
                "很好！你的坐姿很标准！",
                "正确！请继续保持这个姿势！",
            ],
            "northeast": [
                "老铁，这姿势老帅了！整得挺标准啊！",
                "哎呀妈呀，这坐姿太板正了！继续保持啊！",
                "杠杠的！老铁你这坐姿绝了，太标准了！",
                "必须给你点个赞！这姿势整得贼拉标准！",
                "老铁666！这坐姿整得明白儿的！",
                "小样儿，整得还挺像样儿！继续保持啊！",
                "敞亮！这坐姿整得太敞亮了！",
            ],
            "sichuan": [
                "巴适得板！这坐姿简直太巴适了！",
                "雄起！你这坐姿整得相当标准哈！",
                "安逸得很！这姿势坐到舒服惨了！",
                "要得要得！这坐姿整得太要得了！",
            ],
            "guangdong": [
                "靓仔！呢个姿势真系正啊！",
                "掂过碌蔗！呢个坐姿真系掂！",
                "犀利！呢个姿势真系犀利啊！",
            ],
            "henan": [
                "中！这坐姿整得真中！",
                "可得劲！这姿势坐着可得劲！",
                "中中中！这坐姿整得太中了！",
            ],
        }
        
        messages = praise_by_dialect.get(dialect, praise_by_dialect["standard"])
        
        total_count = len(self._praise_timestamps)
        self._current_praise_variation_index = total_count % len(messages)
        
        return messages[self._current_praise_variation_index]
    
    def _should_modify_praise_for_context(self) -> bool:
        if self._environment_context.is_low_light_and_night:
            return True
        if self._arousal_metrics.arousal_level in [ArousalLevel.TIRED, ArousalLevel.VERY_TIRED]:
            return True
        return False
    
    def _get_context_modified_praise_params(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        
        if self._environment_context.is_low_light_and_night:
            params["volume_multiplier"] = 0.7
            params["rate_multiplier"] = 0.9
            params["add_safety_reminder"] = True
        
        if self._arousal_metrics.arousal_level in [ArousalLevel.TIRED, ArousalLevel.VERY_TIRED]:
            params["add_encouragement"] = True
        
        return params
    
    def should_issue_warning(self, 
                              warning_type: str,
                              is_critical: bool = False,
                              dialect: str = "standard") -> Tuple[bool, str, Dict[str, Any]]:
        if is_critical and self.config.emergency.enable_emergency_break:
            emergency_msg = self._get_emergency_message(dialect)
            return True, emergency_msg, {
                "bypass_cooldown": True,
                "volume_multiplier": self.config.emergency.emergency_volume_multiplier,
                "rate_multiplier": self.config.emergency.emergency_voice_rate_multiplier,
                "is_critical": True
            }
        
        if self._should_suppress_warning_for_context(warning_type):
            return False, "", {"suppressed": True, "reason": "context_based_suppression"}
        
        warning_msg = self._get_warning_message(warning_type, dialect)
        
        modify_params = self._get_warning_modification_params(warning_type)
        
        return True, warning_msg, modify_params
    
    def _should_suppress_warning_for_context(self, warning_type: str) -> bool:
        if warning_type == "light" and self._environment_context.is_low_light_and_night:
            if self._light_reminder_shown:
                return True
        
        if self._environment_context.is_low_light_and_night:
            if self._arousal_metrics.arousal_level == ArousalLevel.ALERT:
                pass
        
        return False
    
    def _get_warning_message(self, warning_type: str, dialect: str) -> str:
        warning_messages_by_dialect = {
            "fatigue": {
                "standard": [
                    "检测到您可能疲劳，请休息一下",
                    "您看起来有些困倦，建议站起来活动一下",
                ],
                "northeast": [
                    "老铁，瞅你这状态有点懵啊，歇会儿呗？",
                    "哎呀妈呀，这眼睛都快闭上了，起来溜达溜达！",
                ],
                "sichuan": [
                    "遭不住了哇？歇一哈嘛！",
                    "眼睛都要闭上了，起来活动一哈撒！",
                ],
                "guangdong": [
                    "攰啦？唞唞先啦！",
                    "眼瞓咗？起身活动下啦！",
                ],
                "henan": [
                    "累了吧？歇会儿再弄！",
                    "瞅你困类，起来活动活动！",
                ],
            },
            "posture": {
                "standard": [
                    "您的坐姿不正确，请调整坐姿",
                    "请保持正确的坐姿，抬头挺胸",
                ],
                "northeast": [
                    "我说老铁，你这姿势咋整的？给我坐直溜儿的！",
                    "别窝着啊！坐直溜儿的，抬头挺胸！",
                ],
                "sichuan": [
                    "坐端正嘛！莫歪起歪起的！",
                    "抬头挺胸撒！莫驼起背背！",
                ],
                "guangdong": [
                    "坐端正啲啦！唔好佗背！",
                    "抬头挺胸啦！唔好缩埋一旧！",
                ],
                "henan": [
                    "坐端正！别佝偻着！",
                    "抬头挺胸中不中？坐直溜儿类！",
                ],
            },
        }
        
        type_messages = warning_messages_by_dialect.get(warning_type, warning_messages_by_dialect["fatigue"])
        dialect_messages = type_messages.get(dialect, type_messages["standard"])
        
        import random
        return random.choice(dialect_messages)
    
    def _get_emergency_message(self, dialect: str) -> str:
        messages = EMERGENCY_MESSAGES_BY_DIALECT.get(dialect, NORTHEAST_EMERGENCY_MESSAGES)
        
        import random
        return random.choice(messages)
    
    def _get_warning_modification_params(self, warning_type: str) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        
        if self._environment_context.is_low_light_and_night:
            params["volume_multiplier"] = 1.1
            params["rate_multiplier"] = 0.95
        
        if self._arousal_metrics.arousal_level in [ArousalLevel.VERY_TIRED, ArousalLevel.EXTREMELY_TIRED]:
            params["volume_multiplier"] = params.get("volume_multiplier", 1.0) * 1.15
            params["rate_multiplier"] = params.get("rate_multiplier", 1.0) * 0.9
            params["add_urgency"] = True
        
        return params
    
    def get_arousal_level(self) -> ArousalLevel:
        return self._arousal_metrics.arousal_level
    
    def get_arousal_level_name(self) -> str:
        return AROUSAL_LEVEL_NAMES.get(self._arousal_metrics.arousal_level, "未知")
    
    def is_critical_state(self) -> bool:
        return self._arousal_metrics.is_critical_state or self._critical_state_active
    
    def get_environment_context(self) -> EnvironmentContext:
        return self._environment_context
    
    def get_session_metrics(self) -> SessionMetrics:
        return self._session_metrics
    
    def get_arousal_metrics(self) -> ArousalMetrics:
        return self._arousal_metrics
    
    def get_context_type(self) -> ContextType:
        return self._current_context_type
    
    def get_suggested_voice_params(self, is_praise: bool = False, is_emergency: bool = False) -> Dict[str, float]:
        params = {
            "volume_multiplier": 1.0,
            "rate_multiplier": 1.0,
        }
        
        if is_emergency:
            params["volume_multiplier"] = self.config.emergency.emergency_volume_multiplier
            params["rate_multiplier"] = self.config.emergency.emergency_voice_rate_multiplier
            return params
        
        if self._environment_context.is_low_light_and_night:
            if is_praise:
                params["volume_multiplier"] = 0.7
            else:
                params["volume_multiplier"] = 1.1
            
            params["rate_multiplier"] = 0.95
        
        if self._arousal_metrics.arousal_level in [ArousalLevel.VERY_TIRED, ArousalLevel.EXTREMELY_TIRED]:
            if not is_praise:
                params["volume_multiplier"] = params.get("volume_multiplier", 1.0) * 1.1
        
        return params
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
            elif hasattr(self.config.praise_decay, key):
                setattr(self.config.praise_decay, key, value)
            elif hasattr(self.config.emergency, key):
                setattr(self.config.emergency, key, value)
    
    def reset(self):
        self.start_session()
