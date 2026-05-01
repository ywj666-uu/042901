import time
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from collections import deque
from datetime import datetime

from .scene_detector import (
    SceneDetector, SceneType, SceneConfig,
    WORK_SCENE_CONFIG, LEISURE_SCENE_CONFIG, 
    HOLIDAY_SCENE_CONFIG, SLEEP_SCENE_CONFIG,
    HOLIDAY_DIALECT_GUIDES,
    ChangchunHolidayCalendar,
)
from .ar_virtual_coach_service import (
    CoachMood, CoachAction,
    VirtualCoachAppearance, CoachInteraction,
    NORTHEAST_DIALECT_GUIDES,
    ARCoachAnimation,
)


HOLIDAY_SCENE_DIALOGUES = {
    "labor_day_welcome": {
        "cn": "五一劳动节快乐！终于放假了，好好休息一下吧",
        "dialect": "五一快乐老铁！终于熬到放假了，可劲儿造！该躺躺该吃吃，啥姿势都行！",
        "mood": "friendly",
    },
    "weekend_welcome": {
        "cn": "周末愉快！放松一下吧",
        "dialect": "周末到了老铁！终于歇着了，不用整那么板正儿的！",
        "mood": "friendly",
    },
    "evening_welcome": {
        "cn": "晚上好，放松一下吧",
        "dialect": "我说老铁，都晚上了，别整那么板正儿的了，该歇歇了！",
        "mood": "friendly",
    },
    "relaxed_posture_advice": {
        "cn": "现在是放松时间，怎么舒服怎么来",
        "dialect": "我说老铁，这都啥时候了？假期/周末/晚上，整那么板正干啥？躺着歇会儿呗！",
        "mood": "friendly",
    },
    "gentle_posture_reminder": {
        "cn": "虽然是放松时间，也别保持一个姿势太久",
        "dialect": "不是说不让你躺，就是别总一个姿势，起来溜达溜达，喝点水啥的！",
        "mood": "friendly",
    },
    "eye_care_reminder": {
        "cn": "看了很久了，休息一下眼睛吧",
        "dialect": "我说老铁，这手机/电脑看老半天了吧？歇会儿眼睛呗？往窗外瞅瞅！",
        "mood": "friendly",
    },
    "late_night_reminder": {
        "cn": "夜深了，该准备休息了",
        "dialect": "我说老铁，都啥时辰了还不睡？赶紧躺下歇着吧！明天再整！",
        "mood": "friendly",
    },
    "holiday_greeting": {
        "cn": "假期快乐，尽情放松吧",
        "dialect": "假期快乐老铁！该吃吃该喝喝，啥事儿别往心里搁！",
        "mood": "friendly",
    },
}


WORK_SCENE_DIALOGUES = {
    "welcome": {
        "cn": "开始工作了，保持良好坐姿",
        "dialect": "开工了老铁！给我整得板正儿的！抬头挺胸！",
        "mood": "professional",
    },
    "good_posture": {
        "cn": "坐姿非常标准，继续保持",
        "dialect": "老铁，这姿势老帅了！整得挺标准啊！继续保持！",
        "mood": "encouraging",
    },
    "posture_warning": {
        "cn": "请调整坐姿",
        "dialect": "我说老铁，你这姿势咋整的？给我坐直溜儿的！",
        "mood": "serious",
    },
    "fatigue_warning": {
        "cn": "检测到疲劳，请休息一下",
        "dialect": "瞅你这状态有点懵啊，歇会儿呗？",
        "mood": "serious",
    },
}


@dataclass
class SceneAwareCoachState:
    current_scene: SceneType = SceneType.UNKNOWN
    current_config: Optional[SceneConfig] = None
    
    is_holiday: bool = False
    is_weekend: bool = False
    is_evening: bool = False
    
    holiday_names: List[str] = field(default_factory=list)
    
    scene_enter_time: float = 0.0
    consecutive_good_posture_in_scene: int = 0
    consecutive_bad_posture_in_scene: int = 0
    
    has_welcomed: bool = False
    has_issued_holiday_advice: bool = False
    
    last_advice_time: float = 0.0
    advice_cooldown_seconds: float = 600.0


class SceneAwareVirtualCoach:
    def __init__(self, scene_detector: Optional[SceneDetector] = None):
        self._scene_detector = scene_detector or SceneDetector()
        self._state = SceneAwareCoachState()
        self._animation = ARCoachAnimation()
        
        self._current_mood: CoachMood = CoachMood.FRIENDLY
        self._current_action: CoachAction = CoachAction.IDLE
        self._appearance = VirtualCoachAppearance()
        
        self._last_interaction_time: float = 0.0
        self._interaction_history: Any = deque(maxlen=50)
        
        self._on_interaction: Optional[Callable[[CoachInteraction], None]] = None
        self._on_scene_change: Optional[Callable[[SceneType, SceneType], None]] = None
        self._on_advice: Optional[Callable[[str, str], None]] = None
        
        self._consecutive_good_posture_frames: int = 0
        self._consecutive_bad_posture_frames: int = 0
        
        self._is_initialized: bool = False
        
        self._setup_scene_callback()
    
    def _setup_scene_callback(self):
        def on_scene_change(old: SceneType, new: SceneType, config: SceneConfig):
            self._handle_scene_transition(old, new, config)
        
        self._scene_detector.set_on_scene_change(on_scene_change)
    
    def set_on_interaction(self, callback: Callable[[CoachInteraction], None]):
        self._on_interaction = callback
    
    def set_on_scene_change(self, callback: Callable[[SceneType, SceneType], None]):
        self._on_scene_change = callback
    
    def set_on_advice(self, callback: Callable[[str, str], None]):
        self._on_advice = callback
    
    def initialize(self):
        if self._is_initialized:
            return
        
        self._is_initialized = True
        
        current_scene = self._scene_detector.get_current_scene()
        current_config = self._scene_detector.get_current_config()
        holiday_info = self._scene_detector.get_holiday_info()
        
        self._state.current_scene = current_scene
        self._state.current_config = current_config
        self._state.is_holiday = holiday_info.get("is_holiday", False)
        self._state.is_weekend = holiday_info.get("is_weekend", False)
        self._state.holiday_names = holiday_info.get("holiday_names", [])
        self._state.scene_enter_time = time.time()
        
        self._update_coach_state_by_scene()
        
        self._trigger_welcome_message()
    
    def _handle_scene_transition(self, old_scene: SceneType, new_scene: SceneType, config: SceneConfig):
        old_state = self._state.current_scene
        
        self._state.current_scene = new_scene
        self._state.current_config = config
        self._state.scene_enter_time = time.time()
        self._state.has_welcomed = False
        self._state.has_issued_holiday_advice = False
        self._state.consecutive_good_posture_in_scene = 0
        self._state.consecutive_bad_posture_in_scene = 0
        
        holiday_info = self._scene_detector.get_holiday_info()
        self._state.is_holiday = holiday_info.get("is_holiday", False)
        self._state.is_weekend = holiday_info.get("is_weekend", False)
        self._state.holiday_names = holiday_info.get("holiday_names", [])
        
        self._update_coach_state_by_scene()
        
        if self._on_scene_change:
            self._on_scene_change(old_state, new_scene)
        
        self._trigger_welcome_message()
    
    def _update_coach_state_by_scene(self):
        config = self._state.current_config
        if config is None:
            config = LEISURE_SCENE_CONFIG
        
        friendliness = config.coach_friendliness_level
        
        if self._state.is_holiday:
            self._current_mood = CoachMood.FRIENDLY
            self._current_action = CoachAction.IDLE
            self._appearance.expression_intensity = 0.8
        elif self._state.is_weekend:
            self._current_mood = CoachMood.FRIENDLY
            self._current_action = CoachAction.FOLLOWING
            self._appearance.expression_intensity = 0.6
        elif config.scene_type == SceneType.WORK:
            self._current_mood = CoachMood.SERIOUS
            self._current_action = CoachAction.FOLLOWING
            self._appearance.expression_intensity = 0.4
        elif config.scene_type == SceneType.LEISURE:
            self._current_mood = CoachMood.FRIENDLY
            self._current_action = CoachAction.IDLE
            self._appearance.expression_intensity = 0.7
        elif config.scene_type == SceneType.SLEEP:
            self._current_mood = CoachMood.FRIENDLY
            self._current_action = CoachAction.IDLE
            self._appearance.expression_intensity = 0.3
        else:
            self._current_mood = CoachMood.FRIENDLY
            self._current_action = CoachAction.IDLE
    
    def _trigger_welcome_message(self):
        if self._state.has_welcomed:
            return
        
        current_time = time.time()
        hour = datetime.now().hour
        
        dialogue_key = None
        is_labor_day = False
        
        if self._state.is_holiday:
            for name in self._state.holiday_names:
                if "五一" in name or "劳动" in name:
                    dialogue_key = "labor_day_welcome"
                    is_labor_day = True
                    break
            
            if dialogue_key is None:
                dialogue_key = "holiday_greeting"
        
        elif self._state.is_weekend:
            dialogue_key = "weekend_welcome"
        
        elif hour >= 19:
            dialogue_key = "evening_welcome"
        
        elif self._state.current_scene == SceneType.WORK:
            dialogue_key = "welcome"
        
        if dialogue_key is None:
            return
        
        self._state.has_welcomed = True
        
        if self._state.is_holiday or self._state.is_weekend:
            dialogue_data = HOLIDAY_SCENE_DIALOGUES.get(dialogue_key)
        else:
            dialogue_data = WORK_SCENE_DIALOGUES.get(dialogue_key)
        
        if dialogue_data is None:
            return
        
        self._trigger_interaction(
            interaction_type="scene_welcome",
            action=CoachAction.FOLLOWING,
            mood=CoachMood.FRIENDLY,
            message_cn=dialogue_data["cn"],
            message_dialect=dialogue_data["dialect"],
            is_positive=True
        )
    
    def update_posture_state(self,
                             head_angles: Dict[str, float],
                             shoulder_symmetry: float,
                             forward_head_distance: float,
                             is_good_posture: bool,
                             ear_score: float = 0.3,
                             is_fatigued: bool = False,
                             user_landmarks: Any = None):
        
        if not self._is_initialized:
            self.initialize()
        
        self._scene_detector._detect_and_set_scene()
        
        current_time = time.time()
        hour = datetime.now().hour
        self._state.is_evening = hour >= 19
        
        if is_good_posture:
            self._consecutive_good_posture_frames += 1
            self._consecutive_bad_posture_frames = 0
            self._state.consecutive_good_posture_in_scene += 1
            self._state.consecutive_bad_posture_in_scene = 0
        else:
            self._consecutive_bad_posture_frames += 1
            self._consecutive_good_posture_frames = 0
            self._state.consecutive_bad_posture_in_scene += 1
            self._state.consecutive_good_posture_in_scene = 0
        
        self._handle_interaction_logic(
            is_good_posture, is_fatigued, ear_score,
            head_angles, shoulder_symmetry, forward_head_distance
        )
        
        self._animation.update(0.033)
    
    def _handle_interaction_logic(self,
                                   is_good_posture: bool,
                                   is_fatigued: bool,
                                   ear_score: float,
                                   head_angles: Dict,
                                   shoulder_symmetry: float,
                                   forward_head_distance: float):
        
        config = self._state.current_config
        if config is None:
            config = LEISURE_SCENE_CONFIG
        
        is_holiday = self._state.is_holiday
        is_relaxed = self._scene_detector.is_relaxed_mode()
        
        if is_relaxed:
            self._handle_relaxed_scene_interaction(
                is_good_posture, is_fatigued,
                head_angles, shoulder_symmetry, forward_head_distance,
                config
            )
        else:
            self._handle_work_scene_interaction(
                is_good_posture, is_fatigued,
                head_angles, shoulder_symmetry, forward_head_distance,
                config
            )
    
    def _handle_relaxed_scene_interaction(self,
                                           is_good_posture: bool,
                                           is_fatigued: bool,
                                           head_angles: Dict,
                                           shoulder_symmetry: float,
                                           forward_head_distance: float,
                                           config: SceneConfig):
        
        current_time = time.time()
        alert_multiplier = config.alert_frequency_multiplier
        
        if not self._state.has_issued_holiday_advice and self._state.is_holiday:
            if current_time - self._state.scene_enter_time > 30:
                self._state.has_issued_holiday_advice = True
                
                dialogue_data = HOLIDAY_SCENE_DIALOGUES.get("relaxed_posture_advice")
                if dialogue_data:
                    self._trigger_interaction(
                        interaction_type="holiday_advice",
                        action=CoachAction.FOLLOWING,
                        mood=CoachMood.FRIENDLY,
                        message_cn=dialogue_data["cn"],
                        message_dialect=dialogue_data["dialect"],
                        is_positive=True
                    )
        
        if is_fatigued and config.enable_fatigue_warnings:
            if current_time - self._last_interaction_time > 300 * max(1.0, 1.0 / alert_multiplier):
                dialogue_data = HOLIDAY_SCENE_DIALOGUES.get("eye_care_reminder")
                if dialogue_data:
                    self._trigger_interaction(
                        interaction_type="fatigue_reminder",
                        action=CoachAction.GUIDING,
                        mood=CoachMood.FRIENDLY,
                        message_cn=dialogue_data["cn"],
                        message_dialect=dialogue_data["dialect"],
                        is_positive=True
                    )
        
        hour = datetime.now().hour
        if hour >= 23 and config.scene_type != SceneType.SLEEP:
            if current_time - self._last_interaction_time > 600:
                dialogue_data = HOLIDAY_SCENE_DIALOGUES.get("late_night_reminder")
                if dialogue_data:
                    self._trigger_interaction(
                        interaction_type="late_night",
                        action=CoachAction.GUIDING,
                        mood=CoachMood.FRIENDLY,
                        message_cn=dialogue_data["cn"],
                        message_dialect=dialogue_data["dialect"],
                        is_positive=True
                    )
        
        if self._consecutive_bad_posture_frames >= 300:
            if current_time - self._last_interaction_time > 600:
                dialogue_data = HOLIDAY_SCENE_DIALOGUES.get("gentle_posture_reminder")
                if dialogue_data:
                    self._trigger_interaction(
                        interaction_type="gentle_posture",
                        action=CoachAction.GUIDING,
                        mood=CoachMood.FRIENDLY,
                        message_cn=dialogue_data["cn"],
                        message_dialect=dialogue_data["dialect"],
                        is_positive=True
                    )
    
    def _handle_work_scene_interaction(self,
                                         is_good_posture: bool,
                                         is_fatigued: bool,
                                         head_angles: Dict,
                                         shoulder_symmetry: float,
                                         forward_head_distance: float,
                                         config: SceneConfig):
        
        current_time = time.time()
        alert_multiplier = config.alert_frequency_multiplier
        cooldown_multiplier = config.cooldown_multiplier
        
        if is_good_posture and config.enable_praises:
            if self._consecutive_good_posture_frames == 30:
                dialogue_data = WORK_SCENE_DIALOGUES.get("good_posture")
                if dialogue_data:
                    self._current_mood = CoachMood.ENCOURAGING
                    self._current_action = CoachAction.PRAISING
                    
                    self._trigger_interaction(
                        interaction_type="praise",
                        action=CoachAction.PRAISING,
                        mood=CoachMood.ENCOURAGING,
                        message_cn=dialogue_data["cn"],
                        message_dialect=dialogue_data["dialect"],
                        is_positive=True
                    )
        
        if not is_good_posture and config.enable_posture_warnings:
            if self._consecutive_bad_posture_frames >= 15:
                cooldown = 5.0 * cooldown_multiplier
                
                if current_time - self._last_interaction_time > cooldown:
                    head_roll = head_angles.get("roll", 0.0)
                    head_pitch = head_angles.get("pitch", 0.0)
                    
                    guide_key = None
                    
                    if abs(head_roll) > 15.0:
                        guide_key = "head_tilt_right" if head_roll > 0 else "head_tilt_left"
                    elif head_pitch > 25.0:
                        guide_key = "head_down"
                    elif forward_head_distance > 0.08:
                        guide_key = "head_forward"
                    elif shoulder_symmetry < 0.9:
                        guide_key = "shoulder_uneven"
                    
                    if guide_key:
                        dialogue_data = NORTHEAST_DIALECT_GUIDES.get(guide_key)
                        if dialogue_data:
                            self._current_mood = CoachMood.SERIOUS
                            self._current_action = CoachAction.GUIDING
                            
                            self._trigger_interaction(
                                interaction_type="posture_warning",
                                action=CoachAction.GUIDING,
                                mood=CoachMood.SERIOUS,
                                message_cn=dialogue_data["cn"],
                                message_dialect=dialogue_data["dialect"],
                                is_positive=False
                            )
        
        if is_fatigued and config.enable_fatigue_warnings:
            cooldown = 30.0 * cooldown_multiplier
            
            if current_time - self._last_interaction_time > cooldown:
                dialogue_data = WORK_SCENE_DIALOGUES.get("fatigue_warning")
                if dialogue_data:
                    self._current_mood = CoachMood.SERIOUS
                    
                    self._trigger_interaction(
                        interaction_type="fatigue_warning",
                        action=CoachAction.WARNING,
                        mood=CoachMood.SERIOUS,
                        message_cn=dialogue_data["cn"],
                        message_dialect=dialogue_data["dialect"],
                        is_positive=False
                    )
    
    def _trigger_interaction(self,
                             interaction_type: str,
                             action: CoachAction,
                             mood: CoachMood,
                             message_cn: str,
                             message_dialect: str,
                             is_positive: bool):
        
        current_time = time.time()
        
        interaction = CoachInteraction(
            timestamp=current_time,
            interaction_type=interaction_type,
            coach_action=action,
            coach_mood=mood,
            message_text=message_cn,
            dialect_message=message_dialect,
            is_positive=is_positive,
            requires_acknowledgment=False
        )
        
        self._interaction_history.append(interaction)
        self._last_interaction_time = current_time
        
        if self._on_interaction:
            self._on_interaction(interaction)
        
        self._current_mood = mood
        self._current_action = action
        
        if mood == CoachMood.ENCOURAGING:
            self._animation.set_animation("praising", 0.8)
        elif mood == CoachMood.SERIOUS:
            self._animation.set_animation("guiding", 0.6)
        elif mood == CoachMood.URGENCY:
            self._animation.set_animation("warning", 1.0)
        else:
            self._animation.set_animation("idle", 0.3)
        
        return interaction
    
    def warn_critical_fatigue(self):
        self._current_mood = CoachMood.URGENCY
        self._current_action = CoachAction.WARNING
        
        dialogue_data = NORTHEAST_DIALECT_GUIDES.get("critical_fatigue")
        if dialogue_data:
            self._trigger_interaction(
                interaction_type="critical_fatigue",
                action=CoachAction.WARNING,
                mood=CoachMood.URGENCY,
                message_cn=dialogue_data["cn"],
                message_dialect=dialogue_data["dialect"],
                is_positive=False
            )
    
    def get_current_scene(self) -> SceneType:
        return self._state.current_scene
    
    def get_current_config(self) -> Optional[SceneConfig]:
        return self._state.current_config
    
    def is_holiday_mode(self) -> bool:
        return self._state.is_holiday
    
    def is_relaxed_mode(self) -> bool:
        return self._scene_detector.is_relaxed_mode()
    
    def get_holiday_info(self) -> Dict[str, Any]:
        return self._scene_detector.get_holiday_info()
    
    def get_scene_name(self) -> str:
        return self._scene_detector.get_scene_name()
    
    def get_coach_render_params(self) -> Dict[str, Any]:
        bounce_offset = self._animation.get_bounce_offset()
        nod_angle = self._animation.get_nod_angle()
        wave_x, wave_y = self._animation.get_wave_offset()
        
        return {
            "appearance": self._appearance,
            "mood": self._current_mood,
            "action": self._current_action,
            "animation": {
                "bounce_offset": bounce_offset,
                "nod_angle": nod_angle,
                "wave_x": wave_x,
                "wave_y": wave_y,
            },
            "scene_state": {
                "current_scene": self._state.current_scene.value,
                "is_holiday": self._state.is_holiday,
                "is_weekend": self._state.is_weekend,
                "is_evening": self._state.is_evening,
                "holiday_names": self._state.holiday_names,
            },
            "posture_state": {
                "consecutive_good": self._consecutive_good_posture_frames,
                "consecutive_bad": self._consecutive_bad_posture_frames,
            },
        }
    
    def get_interaction_history(self, count: int = 10) -> List[CoachInteraction]:
        return list(self._interaction_history)[-count:]
    
    def reset(self):
        self._consecutive_good_posture_frames = 0
        self._consecutive_bad_posture_frames = 0
        self._last_interaction_time = 0.0
    
    def set_user_scene_override(self, scene_type: Optional[SceneType]):
        self._scene_detector.set_user_override(scene_type)
        
        if scene_type is None:
            self._state.has_welcomed = False
            self._state.has_issued_holiday_advice = False
    
    def force_scene_refresh(self):
        self._scene_detector.force_refresh()


class SceneAwareCoachRenderer:
    def __init__(self, coach: SceneAwareVirtualCoach):
        self._coach = coach
    
    def render_on_frame(self, frame: Any, user_landmarks: Any = None) -> Any:
        try:
            import cv2
            import numpy as np
            
            h, w = frame.shape[:2]
            overlay = frame.copy()
            
            params = self._coach.get_coach_render_params()
            appearance = params["appearance"]
            mood = params["mood"]
            action = params["action"]
            scene_state = params["scene_state"]
            
            coach_x = int(w * 0.85)
            coach_y = int(h * 0.7)
            bounce_offset = int(params["animation"]["bounce_offset"])
            coach_y += bounce_offset
            
            coach_size = int(min(w, h) * 0.2 * appearance.scale_factor)
            
            body_color = appearance.body_color
            head_color = appearance.head_color
            accent_color = appearance.accent_color
            body_alpha = appearance.transparency
            
            is_holiday = scene_state.get("is_holiday", False)
            is_weekend = scene_state.get("is_weekend", False)
            scene_type = scene_state.get("current_scene", "unknown")
            
            if mood == CoachMood.URGENCY:
                flash_intensity = abs(np.sin(time.time() * 5))
                accent_color = (
                    int(255 * flash_intensity),
                    0,
                    int(255 * (1 - flash_intensity))
                )
            
            head_radius = coach_size // 4
            cv2.circle(overlay, (coach_x, coach_y - coach_size // 2),
                      head_radius, head_color, -1)
            
            body_top = coach_y - coach_size // 4
            body_bottom = coach_y + coach_size // 2
            body_left = coach_x - coach_size // 4
            body_right = coach_x + coach_size // 4
            cv2.rectangle(overlay, (body_left, body_top), (body_right, body_bottom),
                         body_color, -1)
            
            if appearance.has_hat:
                hat_y = coach_y - coach_size // 2 - head_radius
                cv2.ellipse(overlay, (coach_x, hat_y + 10),
                           (head_radius + 5, 8), 0, 0, 360, accent_color, -1)
                cv2.rectangle(overlay,
                             (coach_x - head_radius, hat_y - 15),
                             (coach_x + head_radius, hat_y + 10),
                             accent_color, -1)
            
            eye_y = coach_y - coach_size // 2
            eye_offset = head_radius // 3
            
            if mood in [CoachMood.URGENCY, CoachMood.SERIOUS]:
                cv2.line(overlay,
                        (coach_x - eye_offset - 5, eye_y - 5),
                        (coach_x - eye_offset + 5, eye_y - 10),
                        (0, 0, 0), 2)
                cv2.line(overlay,
                        (coach_x + eye_offset - 5, eye_y - 10),
                        (coach_x + eye_offset + 5, eye_y - 5),
                        (0, 0, 0), 2)
            else:
                cv2.circle(overlay, (coach_x - eye_offset, eye_y - 3), 3, (0, 0, 0), -1)
                cv2.circle(overlay, (coach_x + eye_offset, eye_y - 3), 3, (0, 0, 0), -1)
            
            if appearance.has_smile:
                smile_radius = eye_offset
                
                if mood == CoachMood.FRIENDLY or mood == CoachMood.ENCOURAGING:
                    cv2.ellipse(overlay, (coach_x, eye_y + 8),
                               (smile_radius, smile_radius // 2), 0, 0, 180, (0, 0, 0), 2)
                elif mood == CoachMood.SERIOUS:
                    cv2.line(overlay,
                            (coach_x - eye_offset, eye_y + 10),
                            (coach_x + eye_offset, eye_y + 10),
                            (0, 0, 0), 2)
                elif mood == CoachMood.URGENCY:
                    cv2.ellipse(overlay, (coach_x, eye_y + 15),
                               (smile_radius, smile_radius // 2), 0, 180, 360, (0, 0, 0), 2)
            
            if action in [CoachAction.PRAISING, CoachAction.GUIDING]:
                wave_x, wave_y = params["animation"]["wave_x"], params["animation"]["wave_y"]
                hand_x = int(coach_x + coach_size // 3 + wave_x)
                hand_y = int(coach_y + wave_y)
                
                if action == CoachAction.PRAISING:
                    thumb_tip = (hand_x, hand_y - 30)
                    cv2.line(overlay, (hand_x, hand_y), thumb_tip, accent_color, 4)
                    cv2.circle(overlay, thumb_tip, 6, accent_color, -1)
                    
                    cv2.putText(overlay, "👍", (hand_x - 15, hand_y - 35),
                               cv2.FONT_HERSHEY_SIMPLEX, 1.5, accent_color, 3)
                else:
                    cv2.arrowedLine(overlay, (hand_x, hand_y),
                                   (hand_x - 40, hand_y - 40),
                                   accent_color, 3, tipLength=0.3)
            
            status_text = ""
            if is_holiday:
                holiday_names = scene_state.get("holiday_names", [])
                if holiday_names:
                    status_text = f"假期模式: {holiday_names[0]}"
                else:
                    status_text = "假期模式"
            elif is_weekend:
                status_text = "周末模式 - 放松中"
            elif scene_type == "work":
                if mood == CoachMood.SERIOUS:
                    status_text = "工作模式 - 注意坐姿"
                else:
                    status_text = "工作模式"
            elif scene_type == "leisure":
                status_text = "休闲模式 - 怎么舒服怎么来"
            elif scene_type == "holiday":
                status_text = "假期模式 - 尽情放松"
            else:
                status_text = "老铁说：整挺好！"
            
            text_y = coach_y + coach_size // 2 + 30
            cv2.putText(overlay, status_text, (coach_x - 140, text_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, accent_color, 2)
            
            scene_label = ""
            if is_holiday:
                scene_label = "🎉 假期"
            elif is_weekend:
                scene_label = "🌙 周末"
            elif scene_type == "work":
                scene_label = "💼 工作"
            elif scene_type == "leisure":
                scene_label = "🍿 休闲"
            elif scene_type == "sleep":
                scene_label = "😴 睡眠"
            
            if scene_label:
                cv2.putText(overlay, scene_label, (coach_x - 30, coach_y - coach_size - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, accent_color, 2)
            
            cv2.addWeighted(overlay, body_alpha, frame, 1 - body_alpha, 0, frame)
            
            return frame
            
        except Exception as e:
            print(f"SceneAwareCoachRenderer error: {e}")
            return frame
