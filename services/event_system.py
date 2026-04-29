import time
import uuid
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum, auto
from abc import ABC, abstractmethod


class EventPriority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class EventCategory(Enum):
    PRAISE = auto()
    WARNING = auto()
    CRITICAL = auto()
    ENVIRONMENT = auto()
    CONTEXT = auto()
    UI = auto()


class EventChannel(Enum):
    VOICE = auto()
    VISUAL = auto()
    BOTH = auto()


class VisualEffectType(Enum):
    DIM_EDGES = "dim_edges"
    PULSE_WARNING = "pulse_warning"
    COLOR_OVERLAY = "color_overlay"
    FLASH_CRITICAL = "flash_critical"
    SUBTLE_HIGHLIGHT = "subtle_highlight"
    BORDER_GLOW = "border_glow"


@dataclass
class ContextEvent:
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = ""
    category: EventCategory = EventCategory.WARNING
    priority: EventPriority = EventPriority.NORMAL
    channel: EventChannel = EventChannel.BOTH
    
    timestamp: float = field(default_factory=time.time)
    
    message: str = ""
    dialect: str = "standard"
    is_positive: bool = False
    is_critical: bool = False
    
    modify_params: Dict[str, Any] = field(default_factory=dict)
    
    source_service: str = ""
    context_data: Dict[str, Any] = field(default_factory=dict)
    
    voice_params: Dict[str, float] = field(default_factory=lambda: {
        "volume_multiplier": 1.0,
        "rate_multiplier": 1.0,
    })
    
    visual_effect: Optional[str] = None
    visual_duration: float = 3.0
    visual_intensity: float = 1.0
    
    bypass_cooldown: bool = False
    requires_acknowledgment: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "category": self.category.value,
            "priority": self.priority.value,
            "timestamp": self.timestamp,
            "message": self.message,
            "is_positive": self.is_positive,
            "is_critical": self.is_critical,
        }


class IEventHandler(ABC):
    @abstractmethod
    def handle_event(self, event: ContextEvent) -> bool:
        pass
    
    @abstractmethod
    def can_handle(self, event: ContextEvent) -> bool:
        pass


class VoiceEventHandler(IEventHandler):
    def __init__(self, voice_service: Any = None):
        self._voice_service = voice_service
        self._enabled: bool = True
    
    def can_handle(self, event: ContextEvent) -> bool:
        if not self._enabled:
            return False
        return event.channel in [EventChannel.VOICE, EventChannel.BOTH]
    
    def handle_event(self, event: ContextEvent) -> bool:
        if not self.can_handle(event):
            return False
        
        if self._voice_service is None:
            return False
        
        try:
            if hasattr(self._voice_service, 'alert_custom'):
                return self._voice_service.alert_custom(event.message, event.event_type)
            elif hasattr(self._voice_service, '_speak_message'):
                self._voice_service._speak_message(event.message)
                return True
            return False
        except Exception as e:
            print(f"VoiceEventHandler error: {e}")
            return False
    
    def set_enabled(self, enabled: bool):
        self._enabled = enabled
    
    def set_voice_service(self, voice_service: Any):
        self._voice_service = voice_service


class VisualEventHandler(IEventHandler):
    def __init__(self, ui_callback: Callable = None):
        self._ui_callback = ui_callback
        self._enabled: bool = True
    
    def can_handle(self, event: ContextEvent) -> bool:
        if not self._enabled:
            return False
        return event.channel in [EventChannel.VISUAL, EventChannel.BOTH]
    
    def handle_event(self, event: ContextEvent) -> bool:
        if not self.can_handle(event):
            return False
        
        if self._ui_callback is None:
            return False
        
        try:
            effect_data = {
                "effect_type": event.visual_effect,
                "duration": event.visual_duration,
                "intensity": event.visual_intensity,
                "event": event,
            }
            self._ui_callback(effect_data)
            return True
        except Exception as e:
            print(f"VisualEventHandler error: {e}")
            return False
    
    def set_enabled(self, enabled: bool):
        self._enabled = enabled
    
    def set_ui_callback(self, callback: Callable):
        self._ui_callback = callback


class EventDispatcher:
    def __init__(self):
        self._handlers: List[IEventHandler] = []
        self._event_history: List[ContextEvent] = []
        self._max_history_size: int = 100
    
    def register_handler(self, handler: IEventHandler):
        if handler not in self._handlers:
            self._handlers.append(handler)
    
    def unregister_handler(self, handler: IEventHandler):
        if handler in self._handlers:
            self._handlers.remove(handler)
    
    def dispatch(self, event: ContextEvent) -> int:
        handlers_called = 0
        
        priority_groups = {
            EventPriority.LOW: [],
            EventPriority.NORMAL: [],
            EventPriority.HIGH: [],
            EventPriority.CRITICAL: [],
        }
        
        for handler in self._handlers:
            if handler.can_handle(event):
                priority_groups[event.priority].append(handler)
        
        for priority in [EventPriority.CRITICAL, EventPriority.HIGH, 
                         EventPriority.NORMAL, EventPriority.LOW]:
            for handler in priority_groups[priority]:
                try:
                    handler.handle_event(event)
                    handlers_called += 1
                except Exception as e:
                    print(f"Handler error during dispatch: {e}")
        
        self._event_history.append(event)
        if len(self._event_history) > self._max_history_size:
            self._event_history = self._event_history[-self._max_history_size:]
        
        return handlers_called
    
    def get_recent_events(self, count: int = 10) -> List[ContextEvent]:
        return self._event_history[-count:]
    
    def clear_history(self):
        self._event_history.clear()


class EventFactory:
    @staticmethod
    def create_praise_event(message: str,
                             dialect: str = "standard",
                             context_data: Dict[str, Any] = None,
                             visual_effect: str = None,
                             channel: EventChannel = EventChannel.BOTH) -> ContextEvent:
        return ContextEvent(
            event_type="praise",
            category=EventCategory.PRAISE,
            priority=EventPriority.LOW,
            channel=channel,
            message=message,
            dialect=dialect,
            is_positive=True,
            is_critical=False,
            source_service="ContextAwareService",
            context_data=context_data or {},
            visual_effect=visual_effect or VisualEffectType.SUBTLE_HIGHLIGHT.value,
            visual_duration=2.0,
            visual_intensity=0.5,
        )
    
    @staticmethod
    def create_warning_event(message: str,
                               warning_type: str,
                               dialect: str = "standard",
                               priority: EventPriority = EventPriority.NORMAL,
                               channel: EventChannel = EventChannel.BOTH,
                               context_data: Dict[str, Any] = None,
                               visual_effect: str = None) -> ContextEvent:
        return ContextEvent(
            event_type=warning_type,
            category=EventCategory.WARNING,
            priority=priority,
            channel=channel,
            message=message,
            dialect=dialect,
            is_positive=False,
            is_critical=False,
            source_service="ContextAwareService",
            context_data=context_data or {},
            visual_effect=visual_effect or VisualEffectType.PULSE_WARNING.value,
            visual_duration=3.0,
            visual_intensity=0.7,
        )
    
    @staticmethod
    def create_critical_event(message: str,
                                dialect: str = "northeast",
                                context_data: Dict[str, Any] = None) -> ContextEvent:
        return ContextEvent(
            event_type="critical",
            category=EventCategory.CRITICAL,
            priority=EventPriority.CRITICAL,
            channel=EventChannel.BOTH,
            message=message,
            dialect=dialect,
            is_positive=False,
            is_critical=True,
            source_service="ContextAwareService",
            context_data=context_data or {},
            visual_effect=VisualEffectType.FLASH_CRITICAL.value,
            visual_duration=5.0,
            visual_intensity=1.0,
            bypass_cooldown=True,
            requires_acknowledgment=True,
            voice_params={
                "volume_multiplier": 1.2,
                "rate_multiplier": 1.3,
            }
        )
    
    @staticmethod
    def create_environment_event(message: str,
                                env_type: str,
                                channel: EventChannel = EventChannel.VISUAL,
                                context_data: Dict[str, Any] = None,
                                visual_effect: str = None) -> ContextEvent:
        return ContextEvent(
            event_type=f"environment_{env_type}",
            category=EventCategory.ENVIRONMENT,
            priority=EventPriority.LOW,
            channel=channel,
            message=message,
            dialect="standard",
            is_positive=False,
            is_critical=False,
            source_service="ContextAwareService",
            context_data=context_data or {},
            visual_effect=visual_effect or VisualEffectType.DIM_EDGES.value,
            visual_duration=4.0,
            visual_intensity=0.4,
        )
