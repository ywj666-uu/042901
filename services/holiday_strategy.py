import json
import os
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Callable, Type
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from enum import Enum
from collections import defaultdict


class HolidayTag(Enum):
    RELAX = "relax"
    CELEBRATE = "celebrate"
    FAMILY = "family"
    TRAVEL = "travel"
    REST = "rest"
    WORK = "work"
    STUDY = "study"


HOLIDAY_TAG_NAMES = {
    HolidayTag.RELAX: "放松",
    HolidayTag.CELEBRATE: "庆祝",
    HolidayTag.FAMILY: "家庭",
    HolidayTag.TRAVEL: "旅行",
    HolidayTag.REST: "休息",
    HolidayTag.WORK: "工作",
    HolidayTag.STUDY: "学习",
}


@dataclass
class ThresholdOverride:
    ear_threshold_multiplier: Optional[float] = None
    head_tilt_threshold_multiplier: Optional[float] = None
    head_pitch_threshold_multiplier: Optional[float] = None
    shoulder_symmetry_threshold_multiplier: Optional[float] = None
    forward_head_threshold_multiplier: Optional[float] = None
    alert_frequency_multiplier: Optional[float] = None
    praise_frequency_multiplier: Optional[float] = None
    cooldown_multiplier: Optional[float] = None
    
    enable_posture_warnings: Optional[bool] = None
    enable_fatigue_warnings: Optional[bool] = None
    enable_praises: Optional[bool] = None
    
    allow_lying_posture: Optional[bool] = None
    allow_slouching: Optional[bool] = None


@dataclass
class CoachAppearanceConfig:
    body_color: Optional[List[int]] = None
    head_color: Optional[List[int]] = None
    accent_color: Optional[List[int]] = None
    transparency: Optional[float] = None
    scale_factor: Optional[float] = None
    
    has_hat: Optional[bool] = None
    hat_style: Optional[str] = None
    has_glasses: Optional[bool] = None
    has_smile: Optional[bool] = None
    expression_intensity: Optional[float] = None
    
    scene_icon: Optional[str] = None
    scene_label: Optional[str] = None
    scene_label_color: Optional[List[int]] = None


@dataclass
class DialogueSet:
    welcome: Optional[str] = None
    welcome_dialect: Optional[str] = None
    
    good_posture: Optional[str] = None
    good_posture_dialect: Optional[str] = None
    
    posture_warning: Optional[str] = None
    posture_warning_dialect: Optional[str] = None
    
    fatigue_warning: Optional[str] = None
    fatigue_warning_dialect: Optional[str] = None
    
    critical_fatigue: Optional[str] = None
    critical_fatigue_dialect: Optional[str] = None
    
    relax_advice: Optional[str] = None
    relax_advice_dialect: Optional[str] = None
    
    gentle_reminder: Optional[str] = None
    gentle_reminder_dialect: Optional[str] = None
    
    late_night_reminder: Optional[str] = None
    late_night_reminder_dialect: Optional[str] = None
    
    eye_care_reminder: Optional[str] = None
    eye_care_reminder_dialect: Optional[str] = None
    
    holiday_greeting: Optional[str] = None
    holiday_greeting_dialect: Optional[str] = None


@dataclass
class HolidayDefinition:
    holiday_id: str = ""
    holiday_name: str = ""
    holiday_name_cn: str = ""
    
    month: int = 1
    day: int = 1
    duration_days: int = 1
    is_lunar: bool = False
    is_recurring: bool = True
    
    tags: List[str] = field(default_factory=list)
    priority: int = 0
    
    base_scene_type: str = "leisure"
    strictness_level: str = "very_relaxed"
    
    thresholds: Optional[ThresholdOverride] = None
    appearance: Optional[CoachAppearanceConfig] = None
    dialogues: Optional[DialogueSet] = None
    
    parent_strategy: Optional[str] = None
    extends_from: Optional[str] = None
    
    description: str = ""
    region: str = "china"
    city_specific: Optional[List[str]] = None


@dataclass
class SceneStrategy:
    strategy_id: str = ""
    strategy_name: str = ""
    strategy_name_cn: str = ""
    
    base_scene_type: str = "leisure"
    strictness_level: str = "normal"
    
    thresholds: ThresholdOverride = field(default_factory=ThresholdOverride)
    appearance: CoachAppearanceConfig = field(default_factory=CoachAppearanceConfig)
    dialogues: DialogueSet = field(default_factory=DialogueSet)
    
    time_ranges: List[Dict[str, Any]] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    
    priority: int = 0
    extends_from: Optional[str] = None


class IHolidayStrategy(ABC):
    @property
    @abstractmethod
    def holiday_id(self) -> str:
        pass
    
    @property
    @abstractmethod
    def holiday_name(self) -> str:
        pass
    
    @abstractmethod
    def is_active(self, dt: datetime) -> bool:
        pass
    
    @abstractmethod
    def get_thresholds(self) -> ThresholdOverride:
        pass
    
    @abstractmethod
    def get_appearance(self) -> CoachAppearanceConfig:
        pass
    
    @abstractmethod
    def get_dialogues(self) -> DialogueSet:
        pass
    
    @abstractmethod
    def get_tags(self) -> List[str]:
        pass
    
    @abstractmethod
    def get_priority(self) -> int:
        pass


class ConfigBasedHolidayStrategy(IHolidayStrategy):
    def __init__(self, definition: HolidayDefinition):
        self._definition = definition
        self._thresholds = definition.thresholds or ThresholdOverride()
        self._appearance = definition.appearance or CoachAppearanceConfig()
        self._dialogues = definition.dialogues or DialogueSet()
    
    @property
    def holiday_id(self) -> str:
        return self._definition.holiday_id
    
    @property
    def holiday_name(self) -> str:
        return self._definition.holiday_name
    
    @property
    def holiday_name_cn(self) -> str:
        return self._definition.holiday_name_cn
    
    def is_active(self, dt: datetime) -> bool:
        if self._definition.is_lunar:
            return self._check_lunar_date(dt)
        
        if dt.month != self._definition.month:
            return False
        
        start_day = self._definition.day
        end_day = start_day + self._definition.duration_days - 1
        
        return start_day <= dt.day <= end_day
    
    def _check_lunar_date(self, dt: datetime) -> bool:
        return False
    
    def get_thresholds(self) -> ThresholdOverride:
        return self._thresholds
    
    def get_appearance(self) -> CoachAppearanceConfig:
        return self._appearance
    
    def get_dialogues(self) -> DialogueSet:
        return self._dialogues
    
    def get_tags(self) -> List[str]:
        return self._definition.tags
    
    def get_priority(self) -> int:
        return self._definition.priority
    
    def get_definition(self) -> HolidayDefinition:
        return self._definition


class HolidayStrategyRegistry:
    def __init__(self):
        self._strategies: Dict[str, IHolidayStrategy] = {}
        self._strategy_by_date: Dict[tuple, List[str]] = defaultdict(list)
        self._tags_index: Dict[str, List[str]] = defaultdict(list)
        
        self._scene_strategies: Dict[str, SceneStrategy] = {}
        self._base_scene_configs: Dict[str, SceneStrategy] = {}
        
        self._loaded_config_paths: List[str] = []
    
    def register_strategy(self, strategy: IHolidayStrategy):
        holiday_id = strategy.holiday_id
        self._strategies[holiday_id] = strategy
        
        for tag in strategy.get_tags():
            if holiday_id not in self._tags_index[tag]:
                self._tags_index[tag].append(holiday_id)
        
        print(f"Registered holiday strategy: {holiday_id}")
    
    def register_scene_strategy(self, strategy: SceneStrategy):
        self._scene_strategies[strategy.strategy_id] = strategy
        print(f"Registered scene strategy: {strategy.strategy_id}")
    
    def get_active_strategies(self, dt: datetime) -> List[IHolidayStrategy]:
        active = []
        for strategy in self._strategies.values():
            if strategy.is_active(dt):
                active.append(strategy)
        
        active.sort(key=lambda s: s.get_priority(), reverse=True)
        return active
    
    def get_highest_priority_strategy(self, dt: datetime) -> Optional[IHolidayStrategy]:
        active = self.get_active_strategies(dt)
        if active:
            return active[0]
        return None
    
    def get_strategy(self, holiday_id: str) -> Optional[IHolidayStrategy]:
        return self._strategies.get(holiday_id)
    
    def get_strategies_by_tag(self, tag: str) -> List[IHolidayStrategy]:
        holiday_ids = self._tags_index.get(tag, [])
        return [self._strategies[hid] for hid in holiday_ids if hid in self._strategies]
    
    def get_scene_strategy(self, strategy_id: str) -> Optional[SceneStrategy]:
        return self._scene_strategies.get(strategy_id)
    
    def get_all_holidays(self) -> Dict[str, IHolidayStrategy]:
        return self._strategies.copy()
    
    def load_from_json(self, json_path: str) -> int:
        if not os.path.exists(json_path):
            print(f"Config file not found: {json_path}")
            return 0
        
        with open(json_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        
        loaded_count = 0
        
        if "holidays" in config_data:
            for holiday_data in config_data["holidays"]:
                try:
                    definition = self._parse_holiday_definition(holiday_data)
                    strategy = ConfigBasedHolidayStrategy(definition)
                    self.register_strategy(strategy)
                    loaded_count += 1
                except Exception as e:
                    print(f"Error loading holiday: {e}")
        
        if "scene_strategies" in config_data:
            for scene_data in config_data["scene_strategies"]:
                try:
                    strategy = self._parse_scene_strategy(scene_data)
                    self.register_scene_strategy(strategy)
                except Exception as e:
                    print(f"Error loading scene strategy: {e}")
        
        self._loaded_config_paths.append(json_path)
        print(f"Loaded {loaded_count} holiday strategies from {json_path}")
        return loaded_count
    
    def _parse_holiday_definition(self, data: Dict) -> HolidayDefinition:
        thresholds_data = data.get("thresholds", {})
        appearance_data = data.get("appearance", {})
        dialogues_data = data.get("dialogues", {})
        
        thresholds = ThresholdOverride(
            ear_threshold_multiplier=thresholds_data.get("ear_threshold_multiplier"),
            head_tilt_threshold_multiplier=thresholds_data.get("head_tilt_threshold_multiplier"),
            head_pitch_threshold_multiplier=thresholds_data.get("head_pitch_threshold_multiplier"),
            shoulder_symmetry_threshold_multiplier=thresholds_data.get("shoulder_symmetry_threshold_multiplier"),
            forward_head_threshold_multiplier=thresholds_data.get("forward_head_threshold_multiplier"),
            alert_frequency_multiplier=thresholds_data.get("alert_frequency_multiplier"),
            praise_frequency_multiplier=thresholds_data.get("praise_frequency_multiplier"),
            cooldown_multiplier=thresholds_data.get("cooldown_multiplier"),
            enable_posture_warnings=thresholds_data.get("enable_posture_warnings"),
            enable_fatigue_warnings=thresholds_data.get("enable_fatigue_warnings"),
            enable_praises=thresholds_data.get("enable_praises"),
            allow_lying_posture=thresholds_data.get("allow_lying_posture"),
            allow_slouching=thresholds_data.get("allow_slouching"),
        )
        
        appearance = CoachAppearanceConfig(
            body_color=appearance_data.get("body_color"),
            head_color=appearance_data.get("head_color"),
            accent_color=appearance_data.get("accent_color"),
            transparency=appearance_data.get("transparency"),
            scale_factor=appearance_data.get("scale_factor"),
            has_hat=appearance_data.get("has_hat"),
            hat_style=appearance_data.get("hat_style"),
            has_glasses=appearance_data.get("has_glasses"),
            has_smile=appearance_data.get("has_smile"),
            expression_intensity=appearance_data.get("expression_intensity"),
            scene_icon=appearance_data.get("scene_icon"),
            scene_label=appearance_data.get("scene_label"),
            scene_label_color=appearance_data.get("scene_label_color"),
        )
        
        dialogues = DialogueSet(
            welcome=dialogues_data.get("welcome"),
            welcome_dialect=dialogues_data.get("welcome_dialect"),
            good_posture=dialogues_data.get("good_posture"),
            good_posture_dialect=dialogues_data.get("good_posture_dialect"),
            posture_warning=dialogues_data.get("posture_warning"),
            posture_warning_dialect=dialogues_data.get("posture_warning_dialect"),
            fatigue_warning=dialogues_data.get("fatigue_warning"),
            fatigue_warning_dialect=dialogues_data.get("fatigue_warning_dialect"),
            critical_fatigue=dialogues_data.get("critical_fatigue"),
            critical_fatigue_dialect=dialogues_data.get("critical_fatigue_dialect"),
            relax_advice=dialogues_data.get("relax_advice"),
            relax_advice_dialect=dialogues_data.get("relax_advice_dialect"),
            gentle_reminder=dialogues_data.get("gentle_reminder"),
            gentle_reminder_dialect=dialogues_data.get("gentle_reminder_dialect"),
            late_night_reminder=dialogues_data.get("late_night_reminder"),
            late_night_reminder_dialect=dialogues_data.get("late_night_reminder_dialect"),
            eye_care_reminder=dialogues_data.get("eye_care_reminder"),
            eye_care_reminder_dialect=dialogues_data.get("eye_care_reminder_dialect"),
            holiday_greeting=dialogues_data.get("holiday_greeting"),
            holiday_greeting_dialect=dialogues_data.get("holiday_greeting_dialect"),
        )
        
        return HolidayDefinition(
            holiday_id=data.get("holiday_id", ""),
            holiday_name=data.get("holiday_name", ""),
            holiday_name_cn=data.get("holiday_name_cn", ""),
            month=data.get("month", 1),
            day=data.get("day", 1),
            duration_days=data.get("duration_days", 1),
            is_lunar=data.get("is_lunar", False),
            is_recurring=data.get("is_recurring", True),
            tags=data.get("tags", []),
            priority=data.get("priority", 0),
            base_scene_type=data.get("base_scene_type", "leisure"),
            strictness_level=data.get("strictness_level", "normal"),
            thresholds=thresholds,
            appearance=appearance,
            dialogues=dialogues,
            parent_strategy=data.get("parent_strategy"),
            extends_from=data.get("extends_from"),
            description=data.get("description", ""),
            region=data.get("region", "china"),
            city_specific=data.get("city_specific"),
        )
    
    def _parse_scene_strategy(self, data: Dict) -> SceneStrategy:
        thresholds_data = data.get("thresholds", {})
        appearance_data = data.get("appearance", {})
        dialogues_data = data.get("dialogues", {})
        
        thresholds = ThresholdOverride(
            ear_threshold_multiplier=thresholds_data.get("ear_threshold_multiplier"),
            head_tilt_threshold_multiplier=thresholds_data.get("head_tilt_threshold_multiplier"),
            head_pitch_threshold_multiplier=thresholds_data.get("head_pitch_threshold_multiplier"),
            shoulder_symmetry_threshold_multiplier=thresholds_data.get("shoulder_symmetry_threshold_multiplier"),
            forward_head_threshold_multiplier=thresholds_data.get("forward_head_threshold_multiplier"),
            alert_frequency_multiplier=thresholds_data.get("alert_frequency_multiplier"),
            praise_frequency_multiplier=thresholds_data.get("praise_frequency_multiplier"),
            cooldown_multiplier=thresholds_data.get("cooldown_multiplier"),
            enable_posture_warnings=thresholds_data.get("enable_posture_warnings"),
            enable_fatigue_warnings=thresholds_data.get("enable_fatigue_warnings"),
            enable_praises=thresholds_data.get("enable_praises"),
            allow_lying_posture=thresholds_data.get("allow_lying_posture"),
            allow_slouching=thresholds_data.get("allow_slouching"),
        )
        
        appearance = CoachAppearanceConfig(
            body_color=appearance_data.get("body_color"),
            head_color=appearance_data.get("head_color"),
            accent_color=appearance_data.get("accent_color"),
            transparency=appearance_data.get("transparency"),
            scale_factor=appearance_data.get("scale_factor"),
            has_hat=appearance_data.get("has_hat"),
            hat_style=appearance_data.get("hat_style"),
            has_glasses=appearance_data.get("has_glasses"),
            has_smile=appearance_data.get("has_smile"),
            expression_intensity=appearance_data.get("expression_intensity"),
            scene_icon=appearance_data.get("scene_icon"),
            scene_label=appearance_data.get("scene_label"),
            scene_label_color=appearance_data.get("scene_label_color"),
        )
        
        dialogues = DialogueSet(
            welcome=dialogues_data.get("welcome"),
            welcome_dialect=dialogues_data.get("welcome_dialect"),
            good_posture=dialogues_data.get("good_posture"),
            good_posture_dialect=dialogues_data.get("good_posture_dialect"),
            posture_warning=dialogues_data.get("posture_warning"),
            posture_warning_dialect=dialogues_data.get("posture_warning_dialect"),
            fatigue_warning=dialogues_data.get("fatigue_warning"),
            fatigue_warning_dialect=dialogues_data.get("fatigue_warning_dialect"),
            critical_fatigue=dialogues_data.get("critical_fatigue"),
            critical_fatigue_dialect=dialogues_data.get("critical_fatigue_dialect"),
            relax_advice=dialogues_data.get("relax_advice"),
            relax_advice_dialect=dialogues_data.get("relax_advice_dialect"),
            gentle_reminder=dialogues_data.get("gentle_reminder"),
            gentle_reminder_dialect=dialogues_data.get("gentle_reminder_dialect"),
            late_night_reminder=dialogues_data.get("late_night_reminder"),
            late_night_reminder_dialect=dialogues_data.get("late_night_reminder_dialect"),
            eye_care_reminder=dialogues_data.get("eye_care_reminder"),
            eye_care_reminder_dialect=dialogues_data.get("eye_care_reminder_dialect"),
            holiday_greeting=dialogues_data.get("holiday_greeting"),
            holiday_greeting_dialect=dialogues_data.get("holiday_greeting_dialect"),
        )
        
        return SceneStrategy(
            strategy_id=data.get("strategy_id", ""),
            strategy_name=data.get("strategy_name", ""),
            strategy_name_cn=data.get("strategy_name_cn", ""),
            base_scene_type=data.get("base_scene_type", "leisure"),
            strictness_level=data.get("strictness_level", "normal"),
            thresholds=thresholds,
            appearance=appearance,
            dialogues=dialogues,
            time_ranges=data.get("time_ranges", []),
            tags=data.get("tags", []),
            priority=data.get("priority", 0),
            extends_from=data.get("extends_from"),
        )
    
    def export_to_json(self, json_path: str):
        export_data = {
            "holidays": [],
            "scene_strategies": [],
            "meta": {
                "export_time": datetime.now().isoformat(),
                "version": "1.0",
                "loaded_configs": self._loaded_config_paths,
            }
        }
        
        for holiday_id, strategy in self._strategies.items():
            if isinstance(strategy, ConfigBasedHolidayStrategy):
                definition = strategy.get_definition()
                export_data["holidays"].append({
                    "holiday_id": definition.holiday_id,
                    "holiday_name": definition.holiday_name,
                    "holiday_name_cn": definition.holiday_name_cn,
                    "month": definition.month,
                    "day": definition.day,
                    "duration_days": definition.duration_days,
                    "is_lunar": definition.is_lunar,
                    "tags": definition.tags,
                    "priority": definition.priority,
                    "thresholds": asdict(definition.thresholds) if definition.thresholds else {},
                    "appearance": asdict(definition.appearance) if definition.appearance else {},
                    "dialogues": asdict(definition.dialogues) if definition.dialogues else {},
                    "description": definition.description,
                })
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)
        
        print(f"Exported config to: {json_path}")


global_registry = HolidayStrategyRegistry()


def get_global_registry() -> HolidayStrategyRegistry:
    return global_registry


def merge_thresholds(base: ThresholdOverride, override: ThresholdOverride) -> ThresholdOverride:
    return ThresholdOverride(
        ear_threshold_multiplier=override.ear_threshold_multiplier 
        if override.ear_threshold_multiplier is not None 
        else base.ear_threshold_multiplier,
        
        head_tilt_threshold_multiplier=override.head_tilt_threshold_multiplier
        if override.head_tilt_threshold_multiplier is not None
        else base.head_tilt_threshold_multiplier,
        
        head_pitch_threshold_multiplier=override.head_pitch_threshold_multiplier
        if override.head_pitch_threshold_multiplier is not None
        else base.head_pitch_threshold_multiplier,
        
        shoulder_symmetry_threshold_multiplier=override.shoulder_symmetry_threshold_multiplier
        if override.shoulder_symmetry_threshold_multiplier is not None
        else base.shoulder_symmetry_threshold_multiplier,
        
        forward_head_threshold_multiplier=override.forward_head_threshold_multiplier
        if override.forward_head_threshold_multiplier is not None
        else base.forward_head_threshold_multiplier,
        
        alert_frequency_multiplier=override.alert_frequency_multiplier
        if override.alert_frequency_multiplier is not None
        else base.alert_frequency_multiplier,
        
        praise_frequency_multiplier=override.praise_frequency_multiplier
        if override.praise_frequency_multiplier is not None
        else base.praise_frequency_multiplier,
        
        cooldown_multiplier=override.cooldown_multiplier
        if override.cooldown_multiplier is not None
        else base.cooldown_multiplier,
        
        enable_posture_warnings=override.enable_posture_warnings
        if override.enable_posture_warnings is not None
        else base.enable_posture_warnings,
        
        enable_fatigue_warnings=override.enable_fatigue_warnings
        if override.enable_fatigue_warnings is not None
        else base.enable_fatigue_warnings,
        
        enable_praises=override.enable_praises
        if override.enable_praises is not None
        else base.enable_praises,
        
        allow_lying_posture=override.allow_lying_posture
        if override.allow_lying_posture is not None
        else base.allow_lying_posture,
        
        allow_slouching=override.allow_slouching
        if override.allow_slouching is not None
        else base.allow_slouching,
    )


def merge_appearance(base: CoachAppearanceConfig, 
                      override: CoachAppearanceConfig) -> CoachAppearanceConfig:
    return CoachAppearanceConfig(
        body_color=override.body_color if override.body_color is not None else base.body_color,
        head_color=override.head_color if override.head_color is not None else base.head_color,
        accent_color=override.accent_color if override.accent_color is not None else base.accent_color,
        transparency=override.transparency if override.transparency is not None else base.transparency,
        scale_factor=override.scale_factor if override.scale_factor is not None else base.scale_factor,
        has_hat=override.has_hat if override.has_hat is not None else base.has_hat,
        hat_style=override.hat_style if override.hat_style is not None else base.hat_style,
        has_glasses=override.has_glasses if override.has_glasses is not None else base.has_glasses,
        has_smile=override.has_smile if override.has_smile is not None else base.has_smile,
        expression_intensity=override.expression_intensity 
        if override.expression_intensity is not None else base.expression_intensity,
        scene_icon=override.scene_icon if override.scene_icon is not None else base.scene_icon,
        scene_label=override.scene_label if override.scene_label is not None else base.scene_label,
        scene_label_color=override.scene_label_color 
        if override.scene_label_color is not None else base.scene_label_color,
    )


def merge_dialogues(base: DialogueSet, override: DialogueSet) -> DialogueSet:
    return DialogueSet(
        welcome=override.welcome if override.welcome is not None else base.welcome,
        welcome_dialect=override.welcome_dialect 
        if override.welcome_dialect is not None else base.welcome_dialect,
        
        good_posture=override.good_posture 
        if override.good_posture is not None else base.good_posture,
        good_posture_dialect=override.good_posture_dialect 
        if override.good_posture_dialect is not None else base.good_posture_dialect,
        
        posture_warning=override.posture_warning 
        if override.posture_warning is not None else base.posture_warning,
        posture_warning_dialect=override.posture_warning_dialect 
        if override.posture_warning_dialect is not None else base.posture_warning_dialect,
        
        fatigue_warning=override.fatigue_warning 
        if override.fatigue_warning is not None else base.fatigue_warning,
        fatigue_warning_dialect=override.fatigue_warning_dialect 
        if override.fatigue_warning_dialect is not None else base.fatigue_warning_dialect,
        
        critical_fatigue=override.critical_fatigue 
        if override.critical_fatigue is not None else base.critical_fatigue,
        critical_fatigue_dialect=override.critical_fatigue_dialect 
        if override.critical_fatigue_dialect is not None else base.critical_fatigue_dialect,
        
        relax_advice=override.relax_advice 
        if override.relax_advice is not None else base.relax_advice,
        relax_advice_dialect=override.relax_advice_dialect 
        if override.relax_advice_dialect is not None else base.relax_advice_dialect,
        
        gentle_reminder=override.gentle_reminder 
        if override.gentle_reminder is not None else base.gentle_reminder,
        gentle_reminder_dialect=override.gentle_reminder_dialect 
        if override.gentle_reminder_dialect is not None else base.gentle_reminder_dialect,
        
        late_night_reminder=override.late_night_reminder 
        if override.late_night_reminder is not None else base.late_night_reminder,
        late_night_reminder_dialect=override.late_night_reminder_dialect 
        if override.late_night_reminder_dialect is not None else base.late_night_reminder_dialect,
        
        eye_care_reminder=override.eye_care_reminder 
        if override.eye_care_reminder is not None else base.eye_care_reminder,
        eye_care_reminder_dialect=override.eye_care_reminder_dialect 
        if override.eye_care_reminder_dialect is not None else base.eye_care_reminder_dialect,
        
        holiday_greeting=override.holiday_greeting 
        if override.holiday_greeting is not None else base.holiday_greeting,
        holiday_greeting_dialect=override.holiday_greeting_dialect 
        if override.holiday_greeting_dialect is not None else base.holiday_greeting_dialect,
    )
