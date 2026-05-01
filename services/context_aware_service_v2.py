import time
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from collections import deque
from datetime import datetime

from .event_system import (
    ContextEvent, EventDispatcher, EventFactory,
    EventPriority, EventChannel, VisualEffectType,
    IEventHandler, VoiceEventHandler, VisualEventHandler
)


@dataclass
class DebounceConfig:
    min_good_posture_frames: int = 10
    min_bad_posture_frames: int = 8
    min_eyes_closed_frames: int = 15
    min_low_ear_frames: int = 10
    min_environment_change_frames: int = 5
    
    smooth_window_size: int = 5


@dataclass
class LightVisualPriorityConfig:
    use_visual_when_alert: bool = True
    use_visual_when_low_light: bool = True
    use_voice_when_tired: bool = True
    use_voice_when_critical: bool = True
    use_voice_when_bad_light_and_tired: bool = True
    
    low_light_threshold: float = 50.0
    very_low_light_threshold: float = 25.0
    
    tired_threshold_score: float = 0.4
    critical_threshold_score: float = 0.2


class StateBuffer:
    def __init__(self, window_size: int = 10):
        self._window_size = window_size
        self._buffer: Any = deque(maxlen=window_size)
    
    def add(self, value: Any) -> Tuple[bool, float]:
        self._buffer.append(value)
        return self._is_consistent()
    
    def _is_consistent(self) -> Tuple[bool, float]:
        if len(self._buffer) < self._window_size:
            return False, 0.0
        
        first = self._buffer[0]
        same_count = sum(1 for v in self._buffer if v == first)
        consistency = same_count / len(self._buffer)
        
        return same_count == len(self._buffer), consistency
    
    def get_majority(self) -> Any:
        if not self._buffer:
            return None
        
        counts: Dict[Any, int] = {}
        for v in self._buffer:
            counts[v] = counts.get(v, 0) + 1
        
        return max(counts.keys(), key=lambda k: counts[k])
    
    def get_ratio(self, value: Any) -> float:
        if not self._buffer:
            return 0.0
        return sum(1 for v in self._buffer if v == value) / len(self._buffer)
    
    def clear(self):
        self._buffer.clear()
    
    def is_full(self) -> bool:
        return len(self._buffer) == self._window_size


class ContextAwareServiceV2:
    def __init__(self, 
                 debounce_config: Optional[DebounceConfig] = None,
                 light_visual_config: Optional[LightVisualPriorityConfig] = None,
                 event_dispatcher: Optional[EventDispatcher] = None):
        
        self._debounce_config = debounce_config or DebounceConfig()
        self._light_visual_config = light_visual_config or LightVisualPriorityConfig()
        
        self._event_dispatcher = event_dispatcher or EventDispatcher()
        
        self._good_posture_buffer = StateBuffer(self._debounce_config.min_good_posture_frames)
        self._bad_posture_buffer = StateBuffer(self._debounce_config.min_bad_posture_frames)
        self._eyes_closed_buffer = StateBuffer(self._debounce_config.min_eyes_closed_frames)
        self._low_ear_buffer = StateBuffer(self._debounce_config.min_low_ear_frames)
        self._low_light_buffer = StateBuffer(self._debounce_config.min_environment_change_frames)
        
        self._current_state = {
            "is_good_posture": False,
            "is_bad_posture": False,
            "is_eyes_closed": False,
            "is_low_ear": False,
            "is_low_light": False,
            "arousal_level": "alert",
            "arousal_score": 1.0,
        }
        
        self._environment_context = {
            "light_level": 128.0,
            "is_night_time": False,
            "hour": 12,
        }
        
        self._session_start_time: float = 0.0
        self._consecutive_good_posture_frames: int = 0
        self._consecutive_bad_posture_frames: int = 0
        
        self._praise_cooldown_end_time: float = 0.0
        self._warning_cooldown_end_time: Dict[str, float] = {
            "fatigue": 0.0,
            "posture": 0.0,
            "environment": 0.0,
        }
        
        self._critical_state_active: bool = False
        self._last_critical_time: float = 0.0
        
        self._on_state_change: Optional[Callable] = None
        self._on_event_dispatched: Optional[Callable] = None
    
    def register_voice_handler(self, voice_service: Any):
        handler = VoiceEventHandler(voice_service)
        self._event_dispatcher.register_handler(handler)
    
    def register_visual_handler(self, ui_callback: Callable):
        handler = VisualEventHandler(ui_callback)
        self._event_dispatcher.register_handler(handler)
    
    def register_handler(self, handler: IEventHandler):
        self._event_dispatcher.register_handler(handler)
    
    def start_session(self):
        self._session_start_time = time.time()
        self._clear_buffers()
        self._reset_cooldowns()
        self._critical_state_active = False
    
    def _clear_buffers(self):
        self._good_posture_buffer.clear()
        self._bad_posture_buffer.clear()
        self._eyes_closed_buffer.clear()
        self._low_ear_buffer.clear()
        self._low_light_buffer.clear()
    
    def _reset_cooldowns(self):
        self._praise_cooldown_end_time = 0.0
        for key in self._warning_cooldown_end_time:
            self._warning_cooldown_end_time[key] = 0.0
    
    def update_environment_context(self, light_level: float):
        self._environment_context["light_level"] = light_level
        self._environment_context["hour"] = datetime.now().hour
        self._environment_context["is_night_time"] = (
            self._environment_context["hour"] >= 19 or 
            self._environment_context["hour"] < 7
        )
        
        is_low = light_level < self._light_visual_config.low_light_threshold
        is_consistent, _ = self._low_light_buffer.add(is_low)
        
        old_state = self._current_state["is_low_light"]
        new_state = self._low_light_buffer.get_majority()
        
        if old_state != new_state and new_state is not None:
            self._current_state["is_low_light"] = new_state
            self._handle_environment_change()
    
    def update_state(self,
                     is_good_posture: bool,
                     is_bad_posture: bool,
                     is_eyes_closed: bool,
                     ear_score: float,
                     arousal_score: float,
                     arousal_level: str = "alert") -> Dict[str, Any]:
        
        current_time = time.time()
        
        good_consistent, _ = self._good_posture_buffer.add(is_good_posture)
        bad_consistent, _ = self._bad_posture_buffer.add(is_bad_posture)
        eyes_closed_consistent, _ = self._eyes_closed_buffer.add(is_eyes_closed)
        low_ear_consistent, _ = self._low_ear_buffer.add(ear_score < 0.2)
        
        old_good = self._current_state["is_good_posture"]
        old_bad = self._current_state["is_bad_posture"]
        old_eyes = self._current_state["is_eyes_closed"]
        old_low_ear = self._current_state["is_low_ear"]
        
        if good_consistent:
            self._current_state["is_good_posture"] = True
            self._current_state["is_bad_posture"] = False
            self._consecutive_good_posture_frames += 1
            self._consecutive_bad_posture_frames = 0
        elif bad_consistent:
            self._current_state["is_good_posture"] = False
            self._current_state["is_bad_posture"] = True
            self._consecutive_bad_posture_frames += 1
            self._consecutive_good_posture_frames = 0
        
        if eyes_closed_consistent:
            self._current_state["is_eyes_closed"] = True
        elif not is_eyes_closed:
            self._current_state["is_eyes_closed"] = False
        
        if low_ear_consistent:
            self._current_state["is_low_ear"] = True
        elif ear_score >= 0.25:
            self._current_state["is_low_ear"] = False
        
        self._current_state["arousal_score"] = arousal_score
        self._current_state["arousal_level"] = arousal_level
        
        if arousal_score <= self._light_visual_config.critical_threshold_score:
            self._handle_critical_state()
        else:
            self._critical_state_active = False
        
        self._check_and_issue_praise()
        self._check_and_issue_warnings()
        
        return self._current_state.copy()
    
    def _handle_environment_change(self):
        if not self._current_state["is_low_light"]:
            return
        
        is_alert = self._current_state["arousal_level"] in ["alert", "slightly_tired"]
        is_tired = self._current_state["arousal_level"] in ["tired", "very_tired", "extremely_tired", "critical"]
        
        if is_alert and self._light_visual_config.use_visual_when_alert:
            event = EventFactory.create_environment_event(
                message="环境光线较暗，请注意保护视力",
                env_type="low_light",
                channel=EventChannel.VISUAL,
                visual_effect=VisualEffectType.DIM_EDGES.value,
                context_data={
                    "light_level": self._environment_context["light_level"],
                    "is_night": self._environment_context["is_night_time"],
                }
            )
            self._dispatch_event(event)
        
        elif is_tired and self._light_visual_config.use_voice_when_bad_light_and_tired:
            if self._check_warning_cooldown("environment"):
                pass
    
    def _check_and_issue_praise(self):
        if not self._current_state["is_good_posture"]:
            return
        
        if self._consecutive_good_posture_frames < self._debounce_config.min_good_posture_frames:
            return
        
        if not self._check_praise_cooldown():
            return
        
        dialect = self._determine_dialect()
        message = self._get_praise_message(dialect)
        
        channel = self._determine_channel_for_praise()
        
        event = EventFactory.create_praise_event(
            message=message,
            dialect=dialect,
            channel=channel,
            context_data={
                "consecutive_frames": self._consecutive_good_posture_frames,
                "arousal_level": self._current_state["arousal_level"],
                "is_low_light": self._current_state["is_low_light"],
            }
        )
        
        self._dispatch_event(event)
    
    def _check_and_issue_warnings(self):
        current_time = time.time()
        
        if self._current_state["is_eyes_closed"] or self._current_state["is_low_ear"]:
            if self._check_warning_cooldown("fatigue"):
                self._issue_fatigue_warning()
        
        if self._current_state["is_bad_posture"]:
            if self._check_warning_cooldown("posture"):
                self._issue_posture_warning()
    
    def _issue_fatigue_warning(self):
        dialect = self._determine_dialect()
        
        messages = {
            "standard": "您看起来有些困倦，请休息一下",
            "northeast": "老铁，瞅你这状态有点懵啊，歇会儿呗？",
            "sichuan": "遭不住了哇？歇一哈嘛！",
            "guangdong": "攰啦？唞唞先啦！",
            "henan": "累了吧？歇会儿再弄！",
        }
        
        message = messages.get(dialect, messages["standard"])
        
        is_tired = self._current_state["arousal_level"] in ["tired", "very_tired", "extremely_tired"]
        is_critical = self._current_state["arousal_level"] in ["critical", "extremely_tired"]
        
        channel = self._determine_channel_for_warning(is_tired, is_critical)
        
        event = EventFactory.create_warning_event(
            message=message,
            warning_type="fatigue",
            dialect=dialect,
            priority=EventPriority.HIGH if is_tired else EventPriority.NORMAL,
            channel=channel,
            context_data={
                "arousal_level": self._current_state["arousal_level"],
                "arousal_score": self._current_state["arousal_score"],
                "is_low_light": self._current_state["is_low_light"],
                "is_night": self._environment_context["is_night_time"],
            }
        )
        
        self._dispatch_event(event)
    
    def _issue_posture_warning(self):
        dialect = self._determine_dialect()
        
        messages = {
            "standard": "您的坐姿不正确，请调整坐姿",
            "northeast": "我说老铁，你这姿势咋整的？给我坐直溜儿的！",
            "sichuan": "坐端正嘛！莫歪起歪起的！",
            "guangdong": "坐端正啲啦！唔好佗背！",
            "henan": "坐端正！别佝偻着！",
        }
        
        message = messages.get(dialect, messages["standard"])
        
        is_tired = self._current_state["arousal_level"] in ["tired", "very_tired", "extremely_tired"]
        is_critical = self._current_state["arousal_level"] in ["critical", "extremely_tired"]
        
        channel = self._determine_channel_for_warning(is_tired, is_critical)
        
        event = EventFactory.create_warning_event(
            message=message,
            warning_type="posture",
            dialect=dialect,
            priority=EventPriority.NORMAL,
            channel=channel,
            context_data={
                "arousal_level": self._current_state["arousal_level"],
                "is_low_light": self._current_state["is_low_light"],
                "is_night": self._environment_context["is_night_time"],
            }
        )
        
        self._dispatch_event(event)
    
    def _handle_critical_state(self):
        current_time = time.time()
        
        if self._critical_state_active:
            return
        
        if current_time - self._last_critical_time < 30.0:
            return
        
        self._critical_state_active = True
        self._last_critical_time = current_time
        
        message = "哎呀妈呀，要栽了！赶紧醒醒！"
        
        event = EventFactory.create_critical_event(
            message=message,
            dialect="northeast",
            context_data={
                "arousal_score": self._current_state["arousal_score"],
                "arousal_level": self._current_state["arousal_level"],
                "eyes_closed_frames": len([v for v in self._eyes_closed_buffer._buffer if v]),
            }
        )
        
        self._dispatch_event(event)
    
    def _determine_dialect(self) -> str:
        return "northeast"
    
    def _determine_channel_for_praise(self) -> EventChannel:
        is_alert = self._current_state["arousal_level"] in ["alert", "slightly_tired"]
        is_low_light = self._current_state["is_low_light"]
        is_night = self._environment_context["is_night_time"]
        
        if is_low_light and is_night and is_alert:
            return EventChannel.VISUAL
        else:
            return EventChannel.BOTH
    
    def _determine_channel_for_warning(self, is_tired: bool, is_critical: bool) -> EventChannel:
        is_low_light = self._current_state["is_low_light"]
        is_night = self._environment_context["is_night_time"]
        is_alert = self._current_state["arousal_level"] in ["alert", "slightly_tired"]
        
        if is_critical:
            return EventChannel.BOTH
        
        if is_tired:
            return EventChannel.BOTH
        
        if is_low_light and is_night and is_alert:
            return EventChannel.VISUAL
        
        return EventChannel.BOTH
    
    def _get_praise_message(self, dialect: str) -> str:
        messages = {
            "standard": [
                "太棒了！你的坐姿非常标准！",
                "完美！继续保持这个姿势！",
                "优秀！这是正确的坐姿！",
            ],
            "northeast": [
                "老铁，这姿势老帅了！整得挺标准啊！",
                "哎呀妈呀，这坐姿太板正了！继续保持啊！",
                "杠杠的！老铁你这坐姿绝了，太标准了！",
                "必须给你点个赞！这姿势整得贼拉标准！",
                "老铁666！这坐姿整得明白儿的！",
            ],
            "sichuan": [
                "巴适得板！这坐姿简直太巴适了！",
                "雄起！你这坐姿整得相当标准哈！",
            ],
            "guangdong": [
                "靓仔！呢个姿势真系正啊！",
                "掂过碌蔗！呢个坐姿真系掂！",
            ],
            "henan": [
                "中！这坐姿整得真中！",
                "可得劲！这姿势坐着可得劲！",
            ],
        }
        
        import random
        dialect_messages = messages.get(dialect, messages["standard"])
        return random.choice(dialect_messages)
    
    def _check_praise_cooldown(self) -> bool:
        current_time = time.time()
        if current_time < self._praise_cooldown_end_time:
            return False
        
        base_cooldown = 30.0
        max_cooldown = 120.0
        
        session_minutes = (current_time - self._session_start_time) / 60.0
        time_decay = min(0.7, session_minutes * 0.05 / 30.0)
        
        arousal_decay = 0.0
        if self._current_state["arousal_level"] in ["tired", "very_tired"]:
            arousal_decay = 0.3
        elif self._current_state["arousal_level"] in ["extremely_tired", "critical"]:
            arousal_decay = 0.5
        
        total_decay = time_decay + arousal_decay
        effective_cooldown = base_cooldown + (max_cooldown - base_cooldown) * total_decay
        
        self._praise_cooldown_end_time = current_time + effective_cooldown
        return True
    
    def _check_warning_cooldown(self, warning_type: str) -> bool:
        current_time = time.time()
        if current_time < self._warning_cooldown_end_time.get(warning_type, 0.0):
            return False
        
        cooldown = 5.0
        
        if self._current_state["arousal_level"] in ["very_tired", "extremely_tired", "critical"]:
            cooldown = 3.0
        
        self._warning_cooldown_end_time[warning_type] = current_time + cooldown
        return True
    
    def _dispatch_event(self, event: ContextEvent):
        self._event_dispatcher.dispatch(event)
        
        if self._on_event_dispatched:
            self._on_event_dispatched(event)
    
    def get_current_state(self) -> Dict[str, Any]:
        return self._current_state.copy()
    
    def get_environment_context(self) -> Dict[str, Any]:
        return self._environment_context.copy()
    
    def get_debounce_status(self) -> Dict[str, Any]:
        return {
            "good_posture": {
                "buffer_size": len(self._good_posture_buffer._buffer),
                "is_full": self._good_posture_buffer.is_full(),
                "consecutive_frames": self._consecutive_good_posture_frames,
            },
            "bad_posture": {
                "buffer_size": len(self._bad_posture_buffer._buffer),
                "is_full": self._bad_posture_buffer.is_full(),
                "consecutive_frames": self._consecutive_bad_posture_frames,
            },
            "eyes_closed": {
                "buffer_size": len(self._eyes_closed_buffer._buffer),
                "is_full": self._eyes_closed_buffer.is_full(),
            },
        }
    
    def is_critical_state(self) -> bool:
        return self._critical_state_active
    
    def set_on_state_change(self, callback: Callable):
        self._on_state_change = callback
    
    def set_on_event_dispatched(self, callback: Callable):
        self._on_event_dispatched = callback
    
    def update_debounce_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self._debounce_config, key):
                setattr(self._debounce_config, key, value)
        
        if 'min_good_posture_frames' in kwargs:
            self._good_posture_buffer = StateBuffer(self._debounce_config.min_good_posture_frames)
        if 'min_bad_posture_frames' in kwargs:
            self._bad_posture_buffer = StateBuffer(self._debounce_config.min_bad_posture_frames)
        if 'min_eyes_closed_frames' in kwargs:
            self._eyes_closed_buffer = StateBuffer(self._debounce_config.min_eyes_closed_frames)
        if 'min_environment_change_frames' in kwargs:
            self._low_light_buffer = StateBuffer(self._debounce_config.min_environment_change_frames)
    
    def update_light_visual_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self._light_visual_config, key):
                setattr(self._light_visual_config, key, value)
