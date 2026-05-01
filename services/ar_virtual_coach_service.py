import time
import math
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from collections import deque
from enum import Enum
from abc import ABC, abstractmethod


class CoachMood(Enum):
    FRIENDLY = "friendly"
    ENCOURAGING = "encouraging"
    SERIOUS = "serious"
    URGENCY = "urgency"


class CoachAction(Enum):
    IDLE = "idle"
    FOLLOWING = "following"
    GUIDING = "guiding"
    PRAISING = "praising"
    WARNING = "warning"


@dataclass
class VirtualCoachAppearance:
    name: str = "老铁"
    full_name: str = "东北老铁"
    description: str = "来自长春的健康教练"
    
    body_color: Tuple[int, int, int] = (255, 165, 0)
    head_color: Tuple[int, int, int] = (255, 200, 150)
    accent_color: Tuple[int, int, int] = (255, 87, 34)
    
    transparency: float = 0.6
    scale_factor: float = 1.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    
    has_hat: bool = True
    hat_style: str = "baseball"
    has_glasses: bool = False
    has_smile: bool = True
    
    expression_intensity: float = 0.5


@dataclass
class PostureDeviationGuide:
    deviation_type: str = ""
    deviation_value: float = 0.0
    threshold: float = 0.0
    
    is_critical: bool = False
    
    guide_direction: str = ""
    guide_message_cn: str = ""
    guide_message_dialect: str = ""
    
    coach_action: str = "point"
    coach_expression: str = "serious"
    
    arrow_start: Tuple[float, float] = (0.0, 0.0)
    arrow_end: Tuple[float, float] = (0.0, 0.0)
    arrow_color: Tuple[int, int, int] = (0, 255, 0)


@dataclass
class CoachInteraction:
    timestamp: float = field(default_factory=time.time)
    
    interaction_type: str = ""
    coach_action: CoachAction = CoachAction.IDLE
    coach_mood: CoachMood = CoachMood.FRIENDLY
    
    message_text: str = ""
    dialect_message: str = ""
    
    is_positive: bool = True
    requires_acknowledgment: bool = False


NORTHEAST_DIALECT_GUIDES = {
    "head_tilt_right": {
        "cn": "请将头部摆正，不要向右倾斜",
        "dialect": "我说老铁，头往右边歪干啥呢？给我摆正喽！",
        "mood": CoachMood.SERIOUS,
    },
    "head_tilt_left": {
        "cn": "请将头部摆正，不要向左倾斜",
        "dialect": "往左边歪啥呢？给我坐直溜儿的！",
        "mood": CoachMood.SERIOUS,
    },
    "head_down": {
        "cn": "请抬头，不要低头",
        "dialect": "别低头看手机！抬头挺胸，整得板正儿的！",
        "mood": CoachMood.SERIOUS,
    },
    "head_forward": {
        "cn": "请将头部向后收，不要探颈",
        "dialect": "别往前伸脖子！给我收回来，像个小乌龟似的！",
        "mood": CoachMood.SERIOUS,
    },
    "shoulder_uneven": {
        "cn": "请保持双肩水平",
        "dialect": "肩膀一高一低干啥呢？给我放平喽！",
        "mood": CoachMood.SERIOUS,
    },
    "good_posture": {
        "cn": "坐姿非常标准，继续保持！",
        "dialect": "老铁，这姿势老帅了！整得挺标准啊！继续保持！",
        "mood": CoachMood.ENCOURAGING,
    },
    "excellent_posture": {
        "cn": "完美坐姿！太棒了！",
        "dialect": "哎呀妈呀，这坐姿太板正了！必须给你点个赞！",
        "mood": CoachMood.FRIENDLY,
    },
    "tired": {
        "cn": "您看起来有些疲劳，建议休息一下",
        "dialect": "瞅你这状态有点懵啊，歇会儿呗？别硬撑着！",
        "mood": CoachMood.FRIENDLY,
    },
    "critical_fatigue": {
        "cn": "检测到极度疲劳，请立即停止工作！",
        "dialect": "哎呀妈呀，要栽了！赶紧醒醒！再这样下去要睡着了！",
        "mood": CoachMood.URGENCY,
    },
    "break_reminder": {
        "cn": "工作时间结束，建议休息一下",
        "dialect": "干完了老铁！歇会儿去吧！起来溜达溜达！",
        "mood": CoachMood.FRIENDLY,
    },
    "welcome": {
        "cn": "欢迎使用智能坐姿矫正系统",
        "dialect": "老铁，整挺好！我是东北老铁，以后咱一块儿整坐姿！",
        "mood": CoachMood.FRIENDLY,
    },
    "eye_care_reminder": {
        "cn": "环境光线较暗，建议开启护眼模式",
        "dialect": "我说老铁，这屋儿有点暗啊，开点灯或者整个护眼模式呗？",
        "mood": CoachMood.FRIENDLY,
    },
}


class ARCoachAnimation:
    def __init__(self):
        self._animation_time: float = 0.0
        self._bounce_phase: float = 0.0
        self._nod_phase: float = 0.0
        self._wave_phase: float = 0.0
        self._point_phase: float = 0.0
        
        self._current_animation: str = "idle"
        self._animation_speed: float = 1.0
        self._animation_intensity: float = 0.5
    
    def update(self, delta_time: float):
        self._animation_time += delta_time
        
        self._bounce_phase = math.sin(self._animation_time * 2.0) * 0.3
        self._nod_phase = math.sin(self._animation_time * 1.5) * 0.5
        self._wave_phase = math.sin(self._animation_time * 3.0) * 0.8
        self._point_phase = math.sin(self._animation_time * 2.5) * 0.6
    
    def get_bounce_offset(self) -> float:
        return self._bounce_phase * self._animation_intensity * 5
    
    def get_nod_angle(self) -> float:
        return self._nod_phase * self._animation_intensity * 10
    
    def get_wave_offset(self) -> Tuple[float, float]:
        x = self._wave_phase * self._animation_intensity * 15
        y = math.cos(self._animation_time * 3.0) * self._animation_intensity * 5
        return x, y
    
    def get_point_animation(self) -> float:
        return self._point_phase * self._animation_intensity
    
    def set_animation(self, animation_type: str, intensity: float = 0.5):
        self._current_animation = animation_type
        self._animation_intensity = intensity
        
        if animation_type == "praising":
            self._animation_speed = 2.0
            self._animation_intensity = 0.8
        elif animation_type == "warning":
            self._animation_speed = 3.0
            self._animation_intensity = 1.0
        elif animation_type == "guiding":
            self._animation_speed = 1.5
            self._animation_intensity = 0.6
        else:
            self._animation_speed = 1.0
            self._animation_intensity = 0.3


class VirtualNortheastCoach:
    def __init__(self):
        self._appearance = VirtualCoachAppearance()
        self._animation = ARCoachAnimation()
        
        self._current_mood: CoachMood = CoachMood.FRIENDLY
        self._current_action: CoachAction = CoachAction.IDLE
        
        self._user_posture_state: Dict = {}
        self._reference_pose: Dict = {}
        
        self._last_interaction_time: float = 0.0
        self._interaction_cooldown: float = 3.0
        
        self._interaction_history: Any = deque(maxlen=50)
        
        self._on_interaction: Optional[Callable[[CoachInteraction], None]] = None
        self._on_appearance_change: Optional[Callable[[VirtualCoachAppearance], None]] = None
        
        self._consecutive_good_posture_frames: int = 0
        self._consecutive_bad_posture_frames: int = 0
        
        self._is_initialized: bool = False
        self._show_welcome: bool = True
    
    def set_on_interaction(self, callback: Callable[[CoachInteraction], None]):
        self._on_interaction = callback
    
    def set_on_appearance_change(self, callback: Callable[[VirtualCoachAppearance], None]):
        self._on_appearance_change = callback
    
    def initialize(self):
        if self._is_initialized:
            return
        
        self._is_initialized = True
        
        if self._show_welcome:
            self._trigger_interaction(
                interaction_type="welcome",
                action=CoachAction.FOLLOWING,
                mood=CoachMood.FRIENDLY,
                guide_key="welcome",
                is_positive=True
            )
            self._show_welcome = False
    
    def update_posture_state(self,
                             head_angles: Dict[str, float],
                             shoulder_symmetry: float,
                             forward_head_distance: float,
                             is_good_posture: bool,
                             user_landmarks: Any = None):
        
        self._user_posture_state = {
            "head_pitch": head_angles.get("pitch", 0.0),
            "head_yaw": head_angles.get("yaw", 0.0),
            "head_roll": head_angles.get("roll", 0.0),
            "shoulder_symmetry": shoulder_symmetry,
            "forward_head_distance": forward_head_distance,
            "is_good_posture": is_good_posture,
        }
        
        if is_good_posture:
            self._consecutive_good_posture_frames += 1
            self._consecutive_bad_posture_frames = 0
            
            if self._consecutive_good_posture_frames == 30:
                self._praise_user()
            elif self._consecutive_good_posture_frames == 100:
                self._praise_user_excellent()
        else:
            self._consecutive_bad_posture_frames += 1
            self._consecutive_good_posture_frames = 0
            
            if self._consecutive_bad_posture_frames >= 15:
                self._guide_user()
        
        self._update_coach_state()
        self._animation.update(0.033)
    
    def _update_coach_state(self):
        is_good = self._user_posture_state.get("is_good_posture", False)
        head_roll = abs(self._user_posture_state.get("head_roll", 0.0))
        head_pitch = self._user_posture_state.get("head_pitch", 0.0)
        
        if is_good:
            if self._consecutive_good_posture_frames > 50:
                self._current_mood = CoachMood.ENCOURAGING
                self._current_action = CoachAction.PRAISING
            else:
                self._current_mood = CoachMood.FRIENDLY
                self._current_action = CoachAction.FOLLOWING
        else:
            if self._consecutive_bad_posture_frames > 30:
                self._current_mood = CoachMood.SERIOUS
                self._current_action = CoachAction.GUIDING
            elif self._consecutive_bad_posture_frames > 15:
                self._current_mood = CoachMood.SERIOUS
                self._current_action = CoachAction.WARNING
        
        self._update_appearance_by_mood()
    
    def _update_appearance_by_mood(self):
        if self._current_mood == CoachMood.FRIENDLY:
            self._appearance.expression_intensity = 0.3
            self._appearance.accent_color = (255, 165, 0)
            self._animation.set_animation("idle", 0.3)
        elif self._current_mood == CoachMood.ENCOURAGING:
            self._appearance.expression_intensity = 0.6
            self._appearance.accent_color = (0, 255, 0)
            self._animation.set_animation("praising", 0.8)
        elif self._current_mood == CoachMood.SERIOUS:
            self._appearance.expression_intensity = 0.8
            self._appearance.accent_color = (255, 200, 0)
            self._animation.set_animation("guiding", 0.6)
        elif self._current_mood == CoachMood.URGENCY:
            self._appearance.expression_intensity = 1.0
            self._appearance.accent_color = (255, 0, 0)
            self._animation.set_animation("warning", 1.0)
        
        if self._on_appearance_change:
            self._on_appearance_change(self._appearance)
    
    def _praise_user(self):
        self._trigger_interaction(
            interaction_type="praise",
            action=CoachAction.PRAISING,
            mood=CoachMood.ENCOURAGING,
            guide_key="good_posture",
            is_positive=True
        )
    
    def _praise_user_excellent(self):
        self._trigger_interaction(
            interaction_type="excellent_praise",
            action=CoachAction.PRAISING,
            mood=CoachMood.FRIENDLY,
            guide_key="excellent_posture",
            is_positive=True
        )
    
    def _guide_user(self):
        head_roll = self._user_posture_state.get("head_roll", 0.0)
        head_pitch = self._user_posture_state.get("head_pitch", 0.0)
        shoulder_symmetry = self._user_posture_state.get("shoulder_symmetry", 1.0)
        forward_head = self._user_posture_state.get("forward_head_distance", 0.0)
        
        guide_key = "head_down"
        
        if head_roll > 15.0:
            guide_key = "head_tilt_right"
        elif head_roll < -15.0:
            guide_key = "head_tilt_left"
        elif head_pitch > 25.0:
            guide_key = "head_down"
        elif forward_head > 0.08:
            guide_key = "head_forward"
        elif shoulder_symmetry < 0.9:
            guide_key = "shoulder_uneven"
        
        self._trigger_interaction(
            interaction_type="guide",
            action=CoachAction.GUIDING,
            mood=CoachMood.SERIOUS,
            guide_key=guide_key,
            is_positive=False
        )
    
    def warn_critical_fatigue(self):
        self._current_mood = CoachMood.URGENCY
        self._current_action = CoachAction.WARNING
        self._update_appearance_by_mood()
        
        self._trigger_interaction(
            interaction_type="critical_fatigue",
            action=CoachAction.WARNING,
            mood=CoachMood.URGENCY,
            guide_key="critical_fatigue",
            is_positive=False,
            requires_acknowledgment=True
        )
    
    def remind_eye_care(self):
        self._trigger_interaction(
            interaction_type="eye_care",
            action=CoachAction.GUIDING,
            mood=CoachMood.FRIENDLY,
            guide_key="eye_care_reminder",
            is_positive=True
        )
    
    def remind_break(self):
        self._trigger_interaction(
            interaction_type="break_reminder",
            action=CoachAction.PRAISING,
            mood=CoachMood.FRIENDLY,
            guide_key="break_reminder",
            is_positive=True
        )
    
    def _trigger_interaction(self,
                            interaction_type: str,
                            action: CoachAction,
                            mood: CoachMood,
                            guide_key: str,
                            is_positive: bool,
                            requires_acknowledgment: bool = False):
        
        current_time = time.time()
        
        if (current_time - self._last_interaction_time < self._interaction_cooldown and
            not requires_acknowledgment):
            return
        
        guide_data = NORTHEAST_DIALECT_GUIDES.get(guide_key, {
            "cn": "请调整坐姿",
            "dialect": "给我整好喽！",
            "mood": CoachMood.SERIOUS,
        })
        
        interaction = CoachInteraction(
            timestamp=current_time,
            interaction_type=interaction_type,
            coach_action=action,
            coach_mood=mood,
            message_text=guide_data["cn"],
            dialect_message=guide_data["dialect"],
            is_positive=is_positive,
            requires_acknowledgment=requires_acknowledgment
        )
        
        self._interaction_history.append(interaction)
        self._last_interaction_time = current_time
        
        if self._on_interaction:
            self._on_interaction(interaction)
        
        return interaction
    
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
            "posture_state": self._user_posture_state,
            "consecutive_good": self._consecutive_good_posture_frames,
            "consecutive_bad": self._consecutive_bad_posture_frames,
        }
    
    def get_dialect_message(self, key: str) -> Dict[str, str]:
        data = NORTHEAST_DIALECT_GUIDES.get(key, {
            "cn": "",
            "dialect": "",
            "mood": CoachMood.FRIENDLY,
        })
        return {
            "cn": data["cn"],
            "dialect": data["dialect"],
            "mood": data.get("mood", CoachMood.FRIENDLY).value,
        }
    
    def get_interaction_history(self, count: int = 10) -> List[CoachInteraction]:
        return list(self._interaction_history)[-count:]
    
    def reset(self):
        self._consecutive_good_posture_frames = 0
        self._consecutive_bad_posture_frames = 0
        self._current_mood = CoachMood.FRIENDLY
        self._current_action = CoachAction.IDLE
        self._last_interaction_time = 0.0
        self._update_appearance_by_mood()
    
    def get_appearance(self) -> VirtualCoachAppearance:
        return self._appearance
    
    def get_current_mood(self) -> CoachMood:
        return self._current_mood
    
    def get_current_action(self) -> CoachAction:
        return self._current_action


class CoachMirrorRenderer:
    def __init__(self, coach: VirtualNortheastCoach):
        self._coach = coach
        self._user_landmarks = None
        self._mirror_landmarks = None
    
    def set_user_landmarks(self, landmarks: Any):
        self._user_landmarks = landmarks
        self._generate_mirror_landmarks()
    
    def _generate_mirror_landmarks(self):
        if self._user_landmarks is None:
            return
        
        params = self._coach.get_coach_render_params()
        bounce = params["animation"]["bounce_offset"]
        nod_angle = params["animation"]["nod_angle"]
        
        self._mirror_landmarks = {
            "base_offset": (0, bounce),
            "nod_angle": nod_angle,
            "is_good_posture": params["posture_state"].get("is_good_posture", False),
        }
    
    def render_on_frame(self, frame: Any, user_landmarks: Any = None) -> Any:
        if user_landmarks is not None:
            self.set_user_landmarks(user_landmarks)
        
        try:
            import cv2
            import numpy as np
            
            h, w = frame.shape[:2]
            overlay = frame.copy()
            
            params = self._coach.get_coach_render_params()
            appearance = params["appearance"]
            mood = params["mood"]
            action = params["action"]
            
            coach_x = int(w * 0.85)
            coach_y = int(h * 0.7)
            bounce_offset = int(params["animation"]["bounce_offset"])
            coach_y += bounce_offset
            
            coach_size = int(min(w, h) * 0.2 * appearance.scale_factor)
            
            body_color = appearance.body_color
            head_color = appearance.head_color
            accent_color = appearance.accent_color
            
            body_alpha = appearance.transparency
            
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
                smile_start = (coach_x - eye_offset, eye_y + 10)
                smile_end = (coach_x + eye_offset, eye_y + 10)
                smile_radius = eye_offset
                
                if mood == CoachMood.FRIENDLY or mood == CoachMood.ENCOURAGING:
                    cv2.ellipse(overlay, (coach_x, eye_y + 8),
                               (smile_radius, smile_radius // 2), 0, 0, 180, (0, 0, 0), 2)
                elif mood == CoachMood.SERIOUS:
                    cv2.line(overlay, smile_start, smile_end, (0, 0, 0), 2)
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
            if mood == CoachMood.FRIENDLY:
                status_text = "老铁说：整挺好！"
            elif mood == CoachMood.ENCOURAGING:
                status_text = "老铁说：继续保持！"
            elif mood == CoachMood.SERIOUS:
                status_text = "老铁说：给我整好喽！"
            elif mood == CoachMood.URGENCY:
                status_text = "老铁说：要栽了！醒醒！"
            
            text_y = coach_y + coach_size // 2 + 30
            cv2.putText(overlay, status_text, (coach_x - 120, text_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, accent_color, 2)
            
            if action == CoachAction.GUIDING:
                dev_guide = self._get_deviation_guide(params)
                if dev_guide:
                    guide_text = dev_guide.guide_message_dialect
                    if guide_text and len(guide_text) > 15:
                        guide_text = guide_text[:15] + "..."
                    
                    cv2.putText(overlay, guide_text,
                               (10, h - 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 165, 255), 2)
            
            cv2.addWeighted(overlay, body_alpha, frame, 1 - body_alpha, 0, frame)
            
            return frame
            
        except Exception as e:
            print(f"Coach rendering error: {e}")
            return frame
    
    def _get_deviation_guide(self, params: Dict) -> Optional[PostureDeviationGuide]:
        posture = params["posture_state"]
        
        head_roll = posture.get("head_roll", 0.0)
        head_pitch = posture.get("head_pitch", 0.0)
        shoulder_symmetry = posture.get("shoulder_symmetry", 1.0)
        forward_head = posture.get("forward_head_distance", 0.0)
        
        guide_key = None
        
        if abs(head_roll) > 15.0:
            guide_key = "head_tilt_right" if head_roll > 0 else "head_tilt_left"
        elif head_pitch > 25.0:
            guide_key = "head_down"
        elif forward_head > 0.08:
            guide_key = "head_forward"
        elif shoulder_symmetry < 0.9:
            guide_key = "shoulder_uneven"
        
        if guide_key:
            guide_data = NORTHEAST_DIALECT_GUIDES.get(guide_key, {})
            return PostureDeviationGuide(
                deviation_type=guide_key,
                guide_message_dialect=guide_data.get("dialect", ""),
                guide_message_cn=guide_data.get("cn", ""),
            )
        
        return None
