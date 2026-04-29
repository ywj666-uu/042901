import threading
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import uuid


class EventType(Enum):
    FRAME_READY = "frame_ready"
    METRICS_READY = "metrics_ready"
    ALERT = "alert"
    STATE_CHANGED = "state_changed"
    ERROR = "error"
    SESSION_START = "session_start"
    SESSION_END = "session_end"


@dataclass
class Event:
    event_type: EventType
    source: str
    data: Any = None
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=lambda: __import__('time').time())


EventHandler = Callable[[Event], None]


class EventBus:
    _instance: Optional["EventBus"] = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._subscribers: Dict[EventType, List[EventHandler]] = {}
                    cls._instance._handler_lock = threading.RLock()
                    cls._instance._running = True
        return cls._instance
    
    def __init__(self):
        pass
    
    def subscribe(self, event_type: EventType, handler: EventHandler) -> str:
        with self._handler_lock:
            if event_type not in self._subscribers:
                self._subscribers[event_type] = []
            self._subscribers[event_type].append(handler)
            return f"{event_type.value}_{len(self._subscribers[event_type]) - 1}"
    
    def unsubscribe(self, event_type: EventType, handler: EventHandler) -> bool:
        with self._handler_lock:
            if event_type not in self._subscribers:
                return False
            try:
                self._subscribers[event_type].remove(handler)
                return True
            except ValueError:
                return False
    
    def publish(self, event: Event) -> int:
        if not self._running:
            return 0
        
        handlers_called = 0
        
        with self._handler_lock:
            handlers = self._subscribers.get(event.event_type, [])[:]
        
        for handler in handlers:
            try:
                handler(event)
                handlers_called += 1
            except Exception as e:
                import traceback
                print(f"Event handler error: {e}")
                traceback.print_exc()
        
        return handlers_called
    
    def publish_frame_ready(self, source: str, frame: Any):
        event = Event(
            event_type=EventType.FRAME_READY,
            source=source,
            data=frame
        )
        return self.publish(event)
    
    def publish_metrics_ready(self, source: str, metrics: Dict[str, Any]):
        event = Event(
            event_type=EventType.METRICS_READY,
            source=source,
            data=metrics
        )
        return self.publish(event)
    
    def publish_alert(self, source: str, message: str, alert_type: str = "warning"):
        event = Event(
            event_type=EventType.ALERT,
            source=source,
            data={"message": message, "type": alert_type}
        )
        return self.publish(event)
    
    def publish_state_changed(self, source: str, state: str, details: Dict[str, Any] = None):
        event = Event(
            event_type=EventType.STATE_CHANGED,
            source=source,
            data={"state": state, "details": details or {}}
        )
        return self.publish(event)
    
    def publish_error(self, source: str, error: str, details: Dict[str, Any] = None):
        event = Event(
            event_type=EventType.ERROR,
            source=source,
            data={"error": error, "details": details or {}}
        )
        return self.publish(event)
    
    def publish_session_start(self, source: str):
        event = Event(
            event_type=EventType.SESSION_START,
            source=source,
            data={"start_time": __import__('time').time()}
        )
        return self.publish(event)
    
    def publish_session_end(self, source: str, session_data: Dict[str, Any] = None):
        event = Event(
            event_type=EventType.SESSION_END,
            source=source,
            data=session_data or {}
        )
        return self.publish(event)
    
    def clear(self):
        with self._handler_lock:
            self._subscribers.clear()
    
    def stop(self):
        self._running = False


global_event_bus = EventBus()
