import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import Enum


class CoachExpression(Enum):
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SERIOUS = "serious"
    URGENCY = "urgency"
    SLEEPY = "sleepy"


class CoachActionType(Enum):
    IDLE = "idle"
    WAVING = "waving"
    POINTING = "pointing"
    THUMBS_UP = "thumbs_up"
    NODDING = "nodding"
    SHAKING_HEAD = "shaking_head"


@dataclass
class CoachRenderParams:
    coach_id: str = "default_coach"
    coach_name: str = "老铁"
    
    body_color_rgb: Tuple[int, int, int] = (255, 140, 0)
    head_color_rgb: Tuple[int, int, int] = (255, 200, 150)
    accent_color_rgb: Tuple[int, int, int] = (255, 87, 34)
    
    transparency: float = 0.6
    scale_factor: float = 1.0
    
    position_x_ratio: float = 0.85
    position_y_ratio: float = 0.7
    offset_x_pixels: int = 0
    offset_y_pixels: int = 0
    
    has_hat: bool = True
    hat_color_rgb: Optional[Tuple[int, int, int]] = None
    hat_style: str = "baseball"
    
    has_glasses: bool = False
    glasses_color_rgb: Tuple[int, int, int] = (0, 0, 0)
    
    expression: CoachExpression = CoachExpression.NEUTRAL
    expression_intensity: float = 0.5
    
    action: CoachActionType = CoachActionType.IDLE
    action_intensity: float = 0.5
    
    scene_icon: str = ""
    scene_label: str = ""
    scene_label_color_rgb: Tuple[int, int, int] = (255, 140, 0)
    
    status_text: str = ""
    status_subtext: str = ""
    
    animation_bounce_offset: float = 0.0
    animation_nod_angle: float = 0.0
    animation_wave_x: float = 0.0
    animation_wave_y: float = 0.0
    
    is_flashing: bool = False
    flash_intensity: float = 0.0
    flash_color_rgb: Tuple[int, int, int] = (255, 0, 0)
    
    show_guide_arrow: bool = False
    guide_arrow_start: Tuple[float, float] = (0.0, 0.0)
    guide_arrow_end: Tuple[float, float] = (0.0, 0.0)
    guide_arrow_color_rgb: Tuple[int, int, int] = (0, 255, 0)
    
    border_effect: Optional[str] = None
    border_effect_intensity: float = 0.0
    
    custom_render_data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FrameRenderParams:
    frame_width: int = 0
    frame_height: int = 0
    
    overlay_alpha: float = 0.6
    
    show_coach: bool = True
    coach_params: Optional[CoachRenderParams] = None
    
    show_scene_banner: bool = False
    scene_banner_text: str = ""
    scene_banner_color_rgb: Tuple[int, int, int] = (255, 140, 0)
    
    show_status_indicator: bool = False
    status_level: str = "normal"
    status_text: str = ""
    
    visual_effect: Optional[str] = None
    visual_effect_intensity: float = 0.5
    visual_effect_duration: float = 0.0
    visual_effect_start_time: float = 0.0
    
    dim_edges: bool = False
    dim_intensity: float = 0.3
    
    color_overlay: Optional[Tuple[int, int, int]] = None
    color_overlay_alpha: float = 0.1
    
    pulse_effect: bool = False
    pulse_intensity: float = 0.5
    
    flash_effect: bool = False
    flash_color_rgb: Tuple[int, int, int] = (255, 0, 0)
    flash_duration: float = 0.5
    flash_start_time: float = 0.0
    
    guide_overlay: Optional[Dict[str, Any]] = None
    landmark_overlay: Optional[Dict[str, Any]] = None
    
    custom_elements: List[Dict[str, Any]] = field(default_factory=list)


class IFrameRenderer(ABC):
    @abstractmethod
    def render(self, frame: Any, params: FrameRenderParams) -> Any:
        pass


class PureCoachRenderer:
    def __init__(self):
        self._last_render_time: float = 0.0
    
    def render(self, frame: Any, params: FrameRenderParams) -> Any:
        try:
            import cv2
            import numpy as np
            
            h, w = frame.shape[:2]
            params.frame_width = w
            params.frame_height = h
            
            overlay = frame.copy()
            
            if params.visual_effect:
                overlay = self._apply_visual_effect(overlay, params)
            
            if params.dim_edges:
                overlay = self._apply_dim_edges(overlay, params)
            
            if params.color_overlay:
                overlay = self._apply_color_overlay(overlay, params)
            
            if params.show_coach and params.coach_params:
                overlay = self._render_coach(overlay, params.coach_params, params)
            
            if params.show_scene_banner:
                overlay = self._render_scene_banner(overlay, params)
            
            if params.show_status_indicator:
                overlay = self._render_status_indicator(overlay, params)
            
            if params.custom_elements:
                overlay = self._render_custom_elements(overlay, params)
            
            cv2.addWeighted(overlay, params.overlay_alpha, frame, 1 - params.overlay_alpha, 0, frame)
            
            self._last_render_time = time.time()
            
            return frame
            
        except Exception as e:
            print(f"PureCoachRenderer error: {e}")
            import traceback
            traceback.print_exc()
            return frame
    
    def _apply_visual_effect(self, frame: Any, params: FrameRenderParams) -> Any:
        import cv2
        import numpy as np
        
        h, w = frame.shape[:2]
        
        if params.visual_effect == "dim_edges":
            return self._apply_dim_edges(frame, params)
        
        elif params.visual_effect == "pulse_warning":
            if params.visual_effect_start_time > 0:
                elapsed = time.time() - params.visual_effect_start_time
                if elapsed < params.visual_effect_duration:
                    pulse = 0.5 + 0.5 * np.sin(elapsed * 5.0)
                    overlay = np.full((h, w, 3), (0, 100, 255), dtype=np.uint8)
                    alpha = params.visual_effect_intensity * pulse * 0.2
                    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        
        elif params.visual_effect == "flash_critical":
            if params.flash_effect and params.flash_start_time > 0:
                elapsed = time.time() - params.flash_start_time
                if elapsed < params.flash_duration:
                    flash_alpha = 1.0 - (elapsed / params.flash_duration)
                    flash_overlay = np.full((h, w, 3), params.flash_color_rgb, dtype=np.uint8)
                    cv2.addWeighted(flash_overlay, flash_alpha * 0.5, frame, 1 - flash_alpha * 0.5, 0, frame)
        
        elif params.visual_effect == "subtle_highlight":
            highlight = np.full((h, w, 3), (100, 255, 100), dtype=np.uint8)
            cv2.addWeighted(highlight, 0.1, frame, 0.9, 0, frame)
        
        return frame
    
    def _apply_dim_edges(self, frame: Any, params: FrameRenderParams) -> Any:
        import cv2
        import numpy as np
        
        h, w = frame.shape[:2]
        
        mask = np.zeros((h, w), dtype=np.float32)
        center_x, center_y = w // 2, h // 2
        radius = min(w, h) // 2
        
        y, x = np.ogrid[:h, :w]
        dist_from_center = np.sqrt((x - center_x) ** 2 + (y - center_y) ** 2)
        
        dim_start = radius * 0.6
        dim_end = radius * 0.95
        
        mask = np.where(dist_from_center < dim_start, 1.0,
                       np.where(dist_from_center > dim_end, 1.0 - params.dim_intensity,
                                1.0 - params.dim_intensity * (dist_from_center - dim_start) / (dim_end - dim_start)))
        
        for c in range(3):
            frame[:, :, c] = (frame[:, :, c] * mask).astype(np.uint8)
        
        return frame
    
    def _apply_color_overlay(self, frame: Any, params: FrameRenderParams) -> Any:
        import cv2
        import numpy as np
        
        h, w = frame.shape[:2]
        overlay = np.full((h, w, 3), params.color_overlay, dtype=np.uint8)
        cv2.addWeighted(overlay, params.color_overlay_alpha, frame, 1 - params.color_overlay_alpha, 0, frame)
        
        return frame
    
    def _render_coach(self, frame: Any, coach: CoachRenderParams, 
                       frame_params: FrameRenderParams) -> Any:
        import cv2
        import numpy as np
        
        h, w = frame.shape[:2]
        
        coach_x = int(w * coach.position_x_ratio) + coach.offset_x_pixels
        coach_y = int(h * coach.position_y_ratio) + coach.offset_y_pixels
        
        coach_x += int(coach.animation_wave_x)
        coach_y += int(coach.animation_bounce_offset)
        
        coach_size = int(min(w, h) * 0.2 * coach.scale_factor)
        
        body_color = coach.body_color_rgb
        head_color = coach.head_color_rgb
        accent_color = coach.accent_color_rgb
        
        hat_color = coach.hat_color_rgb if coach.hat_color_rgb else accent_color
        
        if coach.is_flashing and coach.flash_intensity > 0:
            flash_factor = coach.flash_intensity
            accent_color = (
                int(accent_color[0] * (1 - flash_factor) + 255 * flash_factor),
                int(accent_color[1] * (1 - flash_factor)),
                int(accent_color[2] * (1 - flash_factor))
            )
        
        head_radius = coach_size // 4
        head_center_y = coach_y - coach_size // 2
        
        cv2.circle(frame, (coach_x, head_center_y), head_radius, head_color, -1)
        
        body_top = coach_y - coach_size // 4
        body_bottom = coach_y + coach_size // 2
        body_left = coach_x - coach_size // 4
        body_right = coach_x + coach_size // 4
        cv2.rectangle(frame, (body_left, body_top), (body_right, body_bottom), body_color, -1)
        
        if coach.has_hat:
            hat_y = head_center_y - head_radius
            
            if coach.hat_style == "baseball":
                cv2.ellipse(frame, (coach_x, hat_y + 10),
                           (head_radius + 5, 8), 0, 0, 360, hat_color, -1)
                cv2.rectangle(frame,
                             (coach_x - head_radius, hat_y - 15),
                             (coach_x + head_radius, hat_y + 10),
                             hat_color, -1)
            elif coach.hat_style == "party":
                cv2.rectangle(frame,
                             (coach_x - head_radius, hat_y - 30),
                             (coach_x + head_radius, hat_y + 5),
                             (255, 99, 71), -1)
            elif coach.hat_style == "festive":
                cv2.rectangle(frame,
                             (coach_x - head_radius, hat_y - 35),
                             (coach_x + head_radius, hat_y + 5),
                             (255, 0, 0), -1)
        
        eye_y = head_center_y
        eye_offset = head_radius // 3
        
        left_eye_pos = (coach_x - eye_offset, eye_y - 3)
        right_eye_pos = (coach_x + eye_offset, eye_y - 3)
        
        if coach.expression == CoachExpression.HAPPY:
            cv2.circle(frame, left_eye_pos, 3, (0, 0, 0), -1)
            cv2.circle(frame, right_eye_pos, 3, (0, 0, 0), -1)
            cv2.ellipse(frame, (coach_x, eye_y + 8),
                       (eye_offset, eye_offset // 2), 0, 0, 180, (0, 0, 0), 2)
        
        elif coach.expression == CoachExpression.SERIOUS:
            cv2.line(frame,
                    (left_eye_pos[0] - 5, left_eye_pos[1] - 5),
                    (left_eye_pos[0] + 5, left_eye_pos[1] - 10),
                    (0, 0, 0), 2)
            cv2.line(frame,
                    (right_eye_pos[0] - 5, right_eye_pos[1] - 10),
                    (right_eye_pos[0] + 5, right_eye_pos[1] - 5),
                    (0, 0, 0), 2)
            cv2.line(frame,
                    (coach_x - eye_offset, eye_y + 10),
                    (coach_x + eye_offset, eye_y + 10),
                    (0, 0, 0), 2)
        
        elif coach.expression == CoachExpression.URGENCY:
            cv2.circle(frame, left_eye_pos, 5, (0, 0, 0), -1)
            cv2.circle(frame, right_eye_pos, 5, (0, 0, 0), -1)
            cv2.ellipse(frame, (coach_x, eye_y + 15),
                       (eye_offset, eye_offset // 2), 0, 180, 360, (0, 0, 0), 2)
        
        elif coach.expression == CoachExpression.SLEEPY:
            cv2.line(frame,
                    (left_eye_pos[0] - 5, left_eye_pos[1]),
                    (left_eye_pos[0] + 5, left_eye_pos[1]),
                    (0, 0, 0), 2)
            cv2.line(frame,
                    (right_eye_pos[0] - 5, right_eye_pos[1]),
                    (right_eye_pos[0] + 5, right_eye_pos[1]),
                    (0, 0, 0), 2)
            cv2.line(frame,
                    (coach_x - eye_offset, eye_y + 10),
                    (coach_x + eye_offset, eye_y + 10),
                    (0, 0, 0), 1)
            
            cv2.putText(frame, "z", (coach_x + head_radius + 10, head_center_y - 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 100, 100), 1)
            cv2.putText(frame, "z", (coach_x + head_radius + 25, head_center_y - 35),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (150, 150, 150), 1)
        
        else:
            cv2.circle(frame, left_eye_pos, 3, (0, 0, 0), -1)
            cv2.circle(frame, right_eye_pos, 3, (0, 0, 0), -1)
            cv2.ellipse(frame, (coach_x, eye_y + 8),
                       (eye_offset, eye_offset // 2), 0, 0, 180, (0, 0, 0), 1)
        
        if coach.has_glasses:
            cv2.rectangle(frame,
                         (left_eye_pos[0] - 8, left_eye_pos[1] - 8),
                         (left_eye_pos[0] + 8, left_eye_pos[1] + 8),
                         coach.glasses_color_rgb, 2)
            cv2.rectangle(frame,
                         (right_eye_pos[0] - 8, right_eye_pos[1] - 8),
                         (right_eye_pos[0] + 8, right_eye_pos[1] + 8),
                         coach.glasses_color_rgb, 2)
            cv2.line(frame,
                    (left_eye_pos[0] + 8, left_eye_pos[1]),
                    (right_eye_pos[0] - 8, right_eye_pos[1]),
                    coach.glasses_color_rgb, 2)
        
        hand_x = int(coach_x + coach_size // 3 + coach.animation_wave_x)
        hand_y = int(coach_y + coach.animation_wave_y)
        
        if coach.action == CoachActionType.THUMBS_UP:
            thumb_tip = (hand_x, hand_y - 30)
            cv2.line(frame, (hand_x, hand_y), thumb_tip, accent_color, 4)
            cv2.circle(frame, thumb_tip, 6, accent_color, -1)
            
            cv2.putText(frame, "👍", (hand_x - 15, hand_y - 35),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.5, accent_color, 3)
        
        elif coach.action == CoachActionType.POINTING:
            cv2.arrowedLine(frame, (hand_x, hand_y),
                           (hand_x - 40, hand_y - 40),
                           accent_color, 3, tipLength=0.3)
        
        elif coach.action == CoachActionType.WAVING:
            wave_offset_x = int(np.sin(time.time() * 5.0) * 10)
            cv2.circle(frame, (hand_x + wave_offset_x, hand_y), 8, accent_color, -1)
            cv2.line(frame, (body_right, coach_y), 
                    (hand_x + wave_offset_x, hand_y), accent_color, 4)
        
        status_text = coach.status_text
        if not status_text and coach.scene_label:
            status_text = coach.scene_label
        
        if status_text:
            text_y = coach_y + coach_size // 2 + 30
            
            text_size = cv2.getTextSize(status_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
            text_x = coach_x - text_size[0] // 2
            
            cv2.rectangle(frame,
                         (text_x - 10, text_y - text_size[1] - 10),
                         (text_x + text_size[0] + 10, text_y + 10),
                         (50, 50, 50), -1)
            cv2.rectangle(frame,
                         (text_x - 10, text_y - text_size[1] - 10),
                         (text_x + text_size[0] + 10, text_y + 10),
                         accent_color, 2)
            
            cv2.putText(frame, status_text, (text_x, text_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        if coach.scene_icon:
            icon_size = int(coach_size * 0.3)
            icon_x = coach_x - icon_size // 2
            icon_y = coach_y - coach_size - 20
            
            cv2.putText(frame, coach.scene_icon, (icon_x, icon_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.0, accent_color, 2)
        
        if coach.show_guide_arrow:
            start_x = int(coach.guide_arrow_start[0] * w)
            start_y = int(coach.guide_arrow_start[1] * h)
            end_x = int(coach.guide_arrow_end[0] * w)
            end_y = int(coach.guide_arrow_end[1] * h)
            
            cv2.arrowedLine(frame, (start_x, start_y), (end_x, end_y),
                           coach.guide_arrow_color_rgb, 3, tipLength=0.3)
        
        return frame
    
    def _render_scene_banner(self, frame: Any, params: FrameRenderParams) -> Any:
        import cv2
        import numpy as np
        
        h, w = frame.shape[:2]
        
        if not params.scene_banner_text:
            return frame
        
        text = params.scene_banner_text
        color = params.scene_banner_color_rgb
        
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)[0]
        text_x = (w - text_size[0]) // 2
        text_y = 40
        
        padding = 15
        cv2.rectangle(frame,
                     (text_x - padding, text_y - text_size[1] - padding),
                     (text_x + text_size[0] + padding, text_y + padding),
                     (50, 50, 50), -1)
        cv2.rectangle(frame,
                     (text_x - padding, text_y - text_size[1] - padding),
                     (text_x + text_size[0] + padding, text_y + padding),
                     color, 2)
        
        cv2.putText(frame, text, (text_x, text_y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        return frame
    
    def _render_status_indicator(self, frame: Any, params: FrameRenderParams) -> Any:
        import cv2
        
        h, w = frame.shape[:2]
        
        if not params.status_text:
            return frame
        
        status_colors = {
            "normal": (0, 255, 0),
            "warning": (0, 255, 255),
            "critical": (0, 0, 255),
            "info": (255, 255, 0),
        }
        
        color = status_colors.get(params.status_level, (200, 200, 200))
        
        text = params.status_text
        text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
        text_x = w - text_size[0] - 20
        text_y = h - 30
        
        cv2.putText(frame, text, (text_x, text_y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        return frame
    
    def _render_custom_elements(self, frame: Any, params: FrameRenderParams) -> Any:
        import cv2
        
        for element in params.custom_elements:
            element_type = element.get("type")
            
            if element_type == "text":
                text = element.get("text", "")
                x = element.get("x", 0)
                y = element.get("y", 0)
                size = element.get("size", 0.6)
                color = element.get("color", (255, 255, 255))
                thickness = element.get("thickness", 2)
                
                cv2.putText(frame, text, (x, y),
                           cv2.FONT_HERSHEY_SIMPLEX, size, color, thickness)
            
            elif element_type == "circle":
                x = element.get("x", 0)
                y = element.get("y", 0)
                radius = element.get("radius", 10)
                color = element.get("color", (255, 255, 255))
                thickness = element.get("thickness", -1)
                
                cv2.circle(frame, (x, y), radius, color, thickness)
            
            elif element_type == "rectangle":
                x1 = element.get("x1", 0)
                y1 = element.get("y1", 0)
                x2 = element.get("x2", 0)
                y2 = element.get("y2", 0)
                color = element.get("color", (255, 255, 255))
                thickness = element.get("thickness", 2)
                
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)
            
            elif element_type == "line":
                x1 = element.get("x1", 0)
                y1 = element.get("y1", 0)
                x2 = element.get("x2", 0)
                y2 = element.get("y2", 0)
                color = element.get("color", (255, 255, 255))
                thickness = element.get("thickness", 2)
                
                cv2.line(frame, (x1, y1), (x2, y2), color, thickness)
            
            elif element_type == "arrow":
                x1 = element.get("x1", 0)
                y1 = element.get("y1", 0)
                x2 = element.get("x2", 0)
                y2 = element.get("y2", 0)
                color = element.get("color", (255, 255, 255))
                thickness = element.get("thickness", 2)
                tip_length = element.get("tip_length", 0.3)
                
                cv2.arrowedLine(frame, (x1, y1), (x2, y2), color, thickness, tipLength=tip_length)
        
        return frame


def create_default_coach_params() -> CoachRenderParams:
    return CoachRenderParams(
        coach_id="northeast_coach",
        coach_name="老铁",
        body_color_rgb=(255, 140, 0),
        head_color_rgb=(255, 200, 150),
        accent_color_rgb=(255, 87, 34),
        transparency=0.6,
        scale_factor=1.0,
        position_x_ratio=0.85,
        position_y_ratio=0.7,
        has_hat=True,
        hat_style="baseball",
        has_glasses=False,
        expression=CoachExpression.NEUTRAL,
        expression_intensity=0.5,
        action=CoachActionType.IDLE,
        action_intensity=0.5,
    )


def create_holiday_coach_params(holiday_type: str) -> CoachRenderParams:
    params = create_default_coach_params()
    
    holiday_configs = {
        "labor_day": {
            "body_color_rgb": (255, 140, 0),
            "accent_color_rgb": (255, 87, 34),
            "scene_icon": "🎉",
            "scene_label": "假期",
            "scene_label_color_rgb": (255, 140, 0),
            "expression": CoachExpression.HAPPY,
        },
        "spring_festival": {
            "body_color_rgb": (255, 69, 0),
            "accent_color_rgb": (255, 0, 0),
            "scene_icon": "🧧",
            "scene_label": "春节",
            "scene_label_color_rgb": (255, 0, 0),
            "hat_style": "festive",
            "expression": CoachExpression.HAPPY,
        },
        "national_day": {
            "body_color_rgb": (255, 165, 0),
            "accent_color_rgb": (255, 140, 0),
            "scene_icon": "🇨🇳",
            "scene_label": "国庆",
            "scene_label_color_rgb": (255, 140, 0),
            "expression": CoachExpression.HAPPY,
        },
        "mid_autumn": {
            "body_color_rgb": (255, 215, 0),
            "accent_color_rgb": (255, 200, 50),
            "scene_icon": "🌕",
            "scene_label": "中秋",
            "scene_label_color_rgb": (255, 215, 0),
            "hat_style": "moon_festival",
            "expression": CoachExpression.HAPPY,
        },
        "qingming": {
            "body_color_rgb": (144, 238, 144),
            "accent_color_rgb": (34, 139, 34),
            "scene_icon": "🌿",
            "scene_label": "清明",
            "scene_label_color_rgb": (34, 139, 34),
            "has_hat": False,
            "expression": CoachExpression.NEUTRAL,
        },
        "dragon_boat": {
            "body_color_rgb": (64, 224, 208),
            "accent_color_rgb": (0, 128, 128),
            "scene_icon": "🐲",
            "scene_label": "端午",
            "scene_label_color_rgb": (0, 128, 128),
            "has_hat": False,
            "expression": CoachExpression.HAPPY,
        },
        "new_year": {
            "body_color_rgb": (255, 160, 122),
            "accent_color_rgb": (255, 99, 71),
            "scene_icon": "🎊",
            "scene_label": "元旦",
            "scene_label_color_rgb": (255, 99, 71),
            "hat_style": "party",
            "expression": CoachExpression.HAPPY,
        },
        "work": {
            "body_color_rgb": (70, 130, 180),
            "accent_color_rgb": (30, 144, 255),
            "scene_icon": "💼",
            "scene_label": "工作",
            "scene_label_color_rgb": (30, 144, 255),
            "has_hat": False,
            "has_glasses": True,
            "expression": CoachExpression.SERIOUS,
        },
        "leisure": {
            "body_color_rgb": (255, 182, 193),
            "accent_color_rgb": (255, 105, 180),
            "scene_icon": "🍿",
            "scene_label": "休闲",
            "scene_label_color_rgb": (255, 105, 180),
            "has_hat": False,
            "expression": CoachExpression.HAPPY,
        },
        "sleep": {
            "body_color_rgb": (128, 128, 128),
            "accent_color_rgb": (105, 105, 105),
            "scene_icon": "😴",
            "scene_label": "睡眠",
            "scene_label_color_rgb": (105, 105, 105),
            "has_hat": False,
            "scale_factor": 0.8,
            "expression": CoachExpression.SLEEPY,
        },
    }
    
    config = holiday_configs.get(holiday_type, {})
    for key, value in config.items():
        if hasattr(params, key):
            setattr(params, key, value)
    
    return params
