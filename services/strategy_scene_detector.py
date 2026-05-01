import os
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from collections import deque
from enum import Enum

from .holiday_strategy import (
    IHolidayStrategy,
    HolidayStrategyRegistry,
    ConfigBasedHolidayStrategy,
    HolidayDefinition,
    ThresholdOverride,
    CoachAppearanceConfig,
    DialogueSet,
    SceneStrategy,
    merge_thresholds,
    merge_appearance,
    merge_dialogues,
    global_registry,
)


class SceneTypeV2(Enum):
    UNKNOWN = "unknown"
    WORK = "work"
    STUDY = "study"
    LEISURE = "leisure"
    HOLIDAY = "holiday"
    SLEEP = "sleep"


SCENE_TYPE_V2_NAMES = {
    SceneTypeV2.UNKNOWN: "未知",
    SceneTypeV2.WORK: "工作",
    SceneTypeV2.STUDY: "学习",
    SceneTypeV2.LEISURE: "休闲",
    SceneTypeV2.HOLIDAY: "假期",
    SceneTypeV2.SLEEP: "睡眠",
}


@dataclass
class ActiveStrategyContext:
    holiday_strategy: Optional[IHolidayStrategy] = None
    scene_strategy: Optional[SceneStrategy] = None
    
    effective_thresholds: ThresholdOverride = field(default_factory=ThresholdOverride)
    effective_appearance: CoachAppearanceConfig = field(default_factory=CoachAppearanceConfig)
    effective_dialogues: DialogueSet = field(default_factory=DialogueSet)
    
    is_holiday: bool = False
    holiday_names: List[str] = field(default_factory=list)
    
    scene_type: SceneTypeV2 = SceneTypeV2.LEISURE
    strictness_level: str = "normal"
    
    strategy_name: str = ""
    strategy_name_cn: str = ""
    
    source_type: str = ""


class StrategyBasedSceneDetector:
    def __init__(self, config_path: Optional[str] = None, auto_load: bool = True):
        self._registry = HolidayStrategyRegistry()
        self._active_context = ActiveStrategyContext()
        
        self._last_detection_time: float = 0.0
        self._min_detection_interval: float = 60.0
        
        self._scene_history: Any = deque(maxlen=60)
        
        self._on_strategy_change: Optional[Callable[[ActiveStrategyContext], None]] = None
        self._on_holiday_start: Optional[Callable[[str], None]] = None
        
        self._user_override: Optional[str] = None
        self._config_loaded: bool = False
        
        if auto_load:
            self._load_default_config(config_path)
    
    def _load_default_config(self, config_path: Optional[str]):
        if config_path is None:
            current_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(current_dir, "holiday_config.json")
        
        if os.path.exists(config_path):
            loaded = self._registry.load_from_json(config_path)
            self._config_loaded = loaded > 0
            print(f"Loaded {loaded} strategies from {config_path}")
        else:
            print(f"Config file not found: {config_path}")
            self._config_loaded = False
        
        self.detect_and_update()
    
    def set_on_strategy_change(self, callback: Callable[[ActiveStrategyContext], None]):
        self._on_strategy_change = callback
    
    def set_on_holiday_start(self, callback: Callable[[str], None]):
        self._on_holiday_start = callback
    
    def set_user_override(self, strategy_id: Optional[str]):
        old_override = self._user_override
        self._user_override = strategy_id
        
        if old_override != strategy_id:
            self.detect_and_update(force=True)
    
    def load_config(self, config_path: str) -> int:
        loaded = self._registry.load_from_json(config_path)
        self._config_loaded = loaded > 0
        self.detect_and_update(force=True)
        return loaded
    
    def register_strategy(self, strategy: IHolidayStrategy):
        self._registry.register_strategy(strategy)
    
    def register_scene_strategy(self, strategy: SceneStrategy):
        self._registry.register_scene_strategy(strategy)
    
    def detect_and_update(self, force: bool = False) -> ActiveStrategyContext:
        current_time = time.time()
        
        if (not force and 
            current_time - self._last_detection_time < self._min_detection_interval and
            self._user_override is None):
            return self._active_context
        
        now = datetime.now()
        
        old_context = self._active_context
        new_context = ActiveStrategyContext()
        
        if self._user_override:
            new_context = self._get_context_for_user_override(self._user_override, now)
        else:
            new_context = self._detect_active_context(now)
        
        self._last_detection_time = current_time
        
        old_strategy = old_context.holiday_strategy
        new_strategy = new_context.holiday_strategy
        
        strategy_changed = False
        if old_strategy is None and new_strategy is not None:
            strategy_changed = True
        elif old_strategy is not None and new_strategy is None:
            strategy_changed = True
        elif (old_strategy is not None and new_strategy is not None and
              old_strategy.holiday_id != new_strategy.holiday_id):
            strategy_changed = True
        
        scene_changed = old_context.scene_type != new_context.scene_type
        
        if strategy_changed or scene_changed:
            self._active_context = new_context
            self._scene_history.append(new_context)
            
            if self._on_strategy_change:
                self._on_strategy_change(new_context)
            
            if strategy_changed and new_strategy is not None:
                if self._on_holiday_start:
                    self._on_holiday_start(new_strategy.holiday_name_cn)
        
        return self._active_context
    
    def _detect_active_context(self, now: datetime) -> ActiveStrategyContext:
        context = ActiveStrategyContext()
        
        holiday_strategy = self._registry.get_highest_priority_strategy(now)
        
        if holiday_strategy:
            context.holiday_strategy = holiday_strategy
            context.is_holiday = True
            context.holiday_names = [holiday_strategy.holiday_name_cn]
            context.scene_type = SceneTypeV2.HOLIDAY
            context.strategy_name = holiday_strategy.holiday_name
            context.strategy_name_cn = holiday_strategy.holiday_name_cn
            context.strictness_level = "very_relaxed"
            context.source_type = "holiday"
            
            holiday_def = self._get_definition_from_strategy(holiday_strategy)
            if holiday_def:
                context.effective_thresholds = holiday_def.thresholds or ThresholdOverride()
                context.effective_appearance = holiday_def.appearance or CoachAppearanceConfig()
                context.effective_dialogues = holiday_def.dialogues or DialogueSet()
        
        else:
            scene_strategy = self._detect_scene_strategy(now)
            
            if scene_strategy:
                context.scene_strategy = scene_strategy
                context.scene_type = self._map_scene_type(scene_strategy.base_scene_type)
                context.strategy_name = scene_strategy.strategy_name
                context.strategy_name_cn = scene_strategy.strategy_name_cn
                context.strictness_level = scene_strategy.strictness_level
                context.source_type = "scene"
                
                context.effective_thresholds = scene_strategy.thresholds
                context.effective_appearance = scene_strategy.appearance
                context.effective_dialogues = scene_strategy.dialogues
            else:
                context.scene_type = SceneTypeV2.LEISURE
                context.strategy_name = "Default"
                context.strategy_name_cn = "默认"
                context.strictness_level = "normal"
                context.source_type = "default"
                
                context.effective_thresholds = ThresholdOverride()
                context.effective_appearance = CoachAppearanceConfig()
                context.effective_dialogues = DialogueSet()
        
        context.is_weekend = now.weekday() >= 5
        
        return context
    
    def _detect_scene_strategy(self, now: datetime) -> Optional[SceneStrategy]:
        hour = now.hour
        
        scene_strategies = self._registry._scene_strategies
        
        if not scene_strategies:
            return None
        
        for strategy_id, strategy in scene_strategies.items():
            if not strategy.time_ranges:
                continue
            
            for time_range in strategy.time_ranges:
                start_hour = time_range.get("start_hour", 0)
                end_hour = time_range.get("end_hour", 24)
                
                if start_hour <= hour < end_hour:
                    return strategy
        
        if 9 <= hour < 12 or 14 <= hour < 18:
            if "work_mode" in scene_strategies:
                return scene_strategies["work_mode"]
        
        if 23 <= hour or hour < 6:
            if "sleep_mode" in scene_strategies:
                return scene_strategies["sleep_mode"]
        
        if "leisure_mode" in scene_strategies:
            return scene_strategies["leisure_mode"]
        
        return None
    
    def _get_context_for_user_override(self, strategy_id: str, now: datetime) -> ActiveStrategyContext:
        context = ActiveStrategyContext()
        
        holiday_strategy = self._registry.get_strategy(strategy_id)
        if holiday_strategy:
            context.holiday_strategy = holiday_strategy
            context.is_holiday = True
            context.holiday_names = [holiday_strategy.holiday_name_cn]
            context.scene_type = SceneTypeV2.HOLIDAY
            context.strategy_name = holiday_strategy.holiday_name
            context.strategy_name_cn = holiday_strategy.holiday_name_cn
            context.strictness_level = "very_relaxed"
            context.source_type = "user_override_holiday"
            
            holiday_def = self._get_definition_from_strategy(holiday_strategy)
            if holiday_def:
                context.effective_thresholds = holiday_def.thresholds or ThresholdOverride()
                context.effective_appearance = holiday_def.appearance or CoachAppearanceConfig()
                context.effective_dialogues = holiday_def.dialogues or DialogueSet()
            
            return context
        
        scene_strategy = self._registry.get_scene_strategy(strategy_id)
        if scene_strategy:
            context.scene_strategy = scene_strategy
            context.scene_type = self._map_scene_type(scene_strategy.base_scene_type)
            context.strategy_name = scene_strategy.strategy_name
            context.strategy_name_cn = scene_strategy.strategy_name_cn
            context.strictness_level = scene_strategy.strictness_level
            context.source_type = "user_override_scene"
            
            context.effective_thresholds = scene_strategy.thresholds
            context.effective_appearance = scene_strategy.appearance
            context.effective_dialogues = scene_strategy.dialogues
            
            return context
        
        context.scene_type = SceneTypeV2.LEISURE
        context.strategy_name = "Default"
        context.strategy_name_cn = "默认"
        context.strictness_level = "normal"
        context.source_type = "default_override"
        
        return context
    
    def _map_scene_type(self, scene_str: str) -> SceneTypeV2:
        mapping = {
            "work": SceneTypeV2.WORK,
            "study": SceneTypeV2.STUDY,
            "leisure": SceneTypeV2.LEISURE,
            "holiday": SceneTypeV2.HOLIDAY,
            "sleep": SceneTypeV2.SLEEP,
        }
        return mapping.get(scene_str, SceneTypeV2.LEISURE)
    
    def _get_definition_from_strategy(self, strategy: IHolidayStrategy) -> Optional[HolidayDefinition]:
        if isinstance(strategy, ConfigBasedHolidayStrategy):
            return strategy.get_definition()
        return None
    
    def get_active_context(self) -> ActiveStrategyContext:
        if self._last_detection_time == 0:
            self.detect_and_update()
        return self._active_context
    
    def is_holiday(self) -> bool:
        return self._active_context.is_holiday
    
    def is_weekend(self) -> bool:
        return self._active_context.is_weekend
    
    def get_scene_type(self) -> SceneTypeV2:
        return self._active_context.scene_type
    
    def get_scene_name(self) -> str:
        return SCENE_TYPE_V2_NAMES.get(self._active_context.scene_type, "未知")
    
    def get_thresholds(self) -> ThresholdOverride:
        return self._active_context.effective_thresholds
    
    def get_appearance(self) -> CoachAppearanceConfig:
        return self._active_context.effective_appearance
    
    def get_dialogues(self) -> DialogueSet:
        return self._active_context.effective_dialogues
    
    def get_threshold_multiplier(self, threshold_type: str) -> float:
        thresholds = self._active_context.effective_thresholds
        
        mapping = {
            "ear": thresholds.ear_threshold_multiplier,
            "head_tilt": thresholds.head_tilt_threshold_multiplier,
            "head_pitch": thresholds.head_pitch_threshold_multiplier,
            "shoulder": thresholds.shoulder_symmetry_threshold_multiplier,
            "forward_head": thresholds.forward_head_threshold_multiplier,
        }
        
        value = mapping.get(threshold_type)
        if value is not None:
            return value
        return 1.0
    
    def get_alert_frequency_multiplier(self) -> float:
        thresholds = self._active_context.effective_thresholds
        if thresholds.alert_frequency_multiplier is not None:
            return thresholds.alert_frequency_multiplier
        return 1.0
    
    def get_cooldown_multiplier(self) -> float:
        thresholds = self._active_context.effective_thresholds
        if thresholds.cooldown_multiplier is not None:
            return thresholds.cooldown_multiplier
        return 1.0
    
    def should_issue_posture_warning(self) -> bool:
        thresholds = self._active_context.effective_thresholds
        if thresholds.enable_posture_warnings is not None:
            return thresholds.enable_posture_warnings
        return True
    
    def should_issue_fatigue_warning(self) -> bool:
        thresholds = self._active_context.effective_thresholds
        if thresholds.enable_fatigue_warnings is not None:
            return thresholds.enable_fatigue_warnings
        return True
    
    def should_issue_praise(self) -> bool:
        thresholds = self._active_context.effective_thresholds
        if thresholds.enable_praises is not None:
            return thresholds.enable_praises
        return True
    
    def allow_lying_posture(self) -> bool:
        thresholds = self._active_context.effective_thresholds
        if thresholds.allow_lying_posture is not None:
            return thresholds.allow_lying_posture
        return False
    
    def allow_slouching(self) -> bool:
        thresholds = self._active_context.effective_thresholds
        if thresholds.allow_slouching is not None:
            return thresholds.allow_slouching
        return False
    
    def get_dialogue(self, dialogue_type: str) -> Tuple[Optional[str], Optional[str]]:
        dialogues = self._active_context.effective_dialogues
        
        mapping = {
            "welcome": (dialogues.welcome, dialogues.welcome_dialect),
            "good_posture": (dialogues.good_posture, dialogues.good_posture_dialect),
            "posture_warning": (dialogues.posture_warning, dialogues.posture_warning_dialect),
            "fatigue_warning": (dialogues.fatigue_warning, dialogues.fatigue_warning_dialect),
            "critical_fatigue": (dialogues.critical_fatigue, dialogues.critical_fatigue_dialect),
            "relax_advice": (dialogues.relax_advice, dialogues.relax_advice_dialect),
            "gentle_reminder": (dialogues.gentle_reminder, dialogues.gentle_reminder_dialect),
            "late_night_reminder": (dialogues.late_night_reminder, dialogues.late_night_reminder_dialect),
            "eye_care_reminder": (dialogues.eye_care_reminder, dialogues.eye_care_reminder_dialect),
            "holiday_greeting": (dialogues.holiday_greeting, dialogues.holiday_greeting_dialect),
        }
        
        return mapping.get(dialogue_type, (None, None))
    
    def get_all_holidays(self) -> List[Tuple[str, str]]:
        holidays = []
        for holiday_id, strategy in self._registry.get_all_holidays().items():
            if isinstance(strategy, ConfigBasedHolidayStrategy):
                definition = strategy.get_definition()
                holidays.append((definition.holiday_id, definition.holiday_name_cn))
        return holidays
    
    def get_all_scene_strategies(self) -> List[Tuple[str, str]]:
        strategies = []
        for strategy_id, strategy in self._registry._scene_strategies.items():
            strategies.append((strategy_id, strategy.strategy_name_cn))
        return strategies
    
    def force_refresh(self):
        self._last_detection_time = 0.0
        return self.detect_and_update(force=True)
    
    def export_config(self, export_path: str):
        self._registry.export_to_json(export_path)
