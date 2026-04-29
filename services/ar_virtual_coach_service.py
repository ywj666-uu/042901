import time
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from collections import deque
from enum import Enum


class PostureAssessment(Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    CRITICAL = "critical"


POSTURE_ASSESSMENT_NAMES = {
    PostureAssessment.EXCELLENT: "完美",
    PostureAssessment.GOOD: "良好",
    PostureAssessment.FAIR: "一般",
    PostureAssessment.POOR: "较差",
    PostureAssessment.CRITICAL: "需调整",
}


@dataclass
class ReferencePosture:
    name: str = "标准坐姿"
    head_pitch_range: Tuple[float, float] = (-10.0, 5.0)
    head_yaw_range: Tuple[float, float] = (-10.0, 10.0)
    head_roll_range: Tuple[float, float] = (-8.0, 8.0)
    nose_to_shoulder_ratio: float = 0.15
    shoulder_level_tolerance: float = 0.05


@dataclass
class ARCoachConfig:
    coach_enabled: bool = True
    show_reference_bones: bool = True
    show_deviation_highlight: bool = True
    show_assessment_text: bool = True
    show_guidance_arrows: bool = True
    transparency: float = 0.6
    reference_color: Tuple[int, int, int] = (0, 191, 255)
    user_color: Tuple[int, int, int] = (245, 117, 66)
    warning_color: Tuple[int, int, int] = (0, 0, 255)
    good_color: Tuple[int, int, int] = (0, 255, 0)
    assessment_threshold_excellent: float = 0.9
    assessment_threshold_good: float = 0.7
    assessment_threshold_fair: float = 0.5
    assessment_threshold_poor: float = 0.3


@dataclass
class PostureDeviation:
    area: str
    current_value: float
    recommended_value: float
    deviation_percent: float
    is_critical: bool
    guidance_direction: str
    guidance_text: str


@dataclass
class ARCoachResult:
    overall_score: float
    overall_assessment: PostureAssessment
    deviations: List[PostureDeviation]
    head_pitch_score: float
    head_yaw_score: float
    head_roll_score: float
    shoulder_level_score: float
    forward_head_score: float


class ARVirtualCoachService:
    def __init__(self, config: Optional[ARCoachConfig] = None):
        self.config = config or ARCoachConfig()
        self._reference_posture = ReferencePosture()
        self._score_history: Any = deque(maxlen=30)
        self._last_assessment: Optional[ARCoachResult] = None
    
    def _get_cv2(self) -> Any:
        import cv2
        return cv2
    
    def _get_numpy(self) -> Any:
        import numpy as np
        return np
    
    def _get_mediapipe(self) -> Tuple[Any, Any]:
        import mediapipe as mp
        return mp.solutions.pose, mp.solutions.drawing_utils
    
    def _calculate_angle_score(self, 
                                current: float, 
                                min_range: float, 
                                max_range: float) -> float:
        ideal_mid = (min_range + max_range) / 2
        range_width = max_range - min_range
        
        if range_width == 0:
            return 1.0 if abs(current - ideal_mid) < 5 else 0.0
        
        deviation = abs(current - ideal_mid)
        max_deviation = range_width / 2
        
        if deviation <= max_deviation * 0.5:
            return 1.0
        elif deviation <= max_deviation:
            return 1.0 - (deviation - max_deviation * 0.5) / (max_deviation * 0.5)
        else:
            return max(0.0, 1.0 - (deviation - max_deviation) / (max_deviation * 2))
    
    def _calculate_forward_head_score(self, ratio: float, ideal_ratio: float) -> float:
        deviation = abs(ratio - ideal_ratio)
        max_deviation = 0.1
        
        if deviation <= 0.05:
            return 1.0
        elif deviation <= max_deviation:
            return 1.0 - (deviation - 0.05) / (max_deviation - 0.05) * 0.5
        else:
            return max(0.0, 0.5 - (deviation - max_deviation) / max_deviation * 0.5)
    
    def _calculate_shoulder_level_score(self, level_diff: float, tolerance: float) -> float:
        if level_diff <= tolerance:
            return 1.0
        elif level_diff <= tolerance * 2:
            return 1.0 - (level_diff - tolerance) / tolerance
        else:
            return max(0.0, 0.0)
    
    def _determine_assessment(self, score: float) -> PostureAssessment:
        if score >= self.config.assessment_threshold_excellent:
            return PostureAssessment.EXCELLENT
        elif score >= self.config.assessment_threshold_good:
            return PostureAssessment.GOOD
        elif score >= self.config.assessment_threshold_fair:
            return PostureAssessment.FAIR
        elif score >= self.config.assessment_threshold_poor:
            return PostureAssessment.POOR
        else:
            return PostureAssessment.CRITICAL
    
    def assess_posture(self,
                        head_angles: Dict[str, float],
                        pose_metrics: Dict[str, Any],
                        landmarks: Any = None) -> ARCoachResult:
        pitch = head_angles.get("pitch", 0.0)
        yaw = head_angles.get("yaw", 0.0)
        roll = head_angles.get("roll", 0.0)
        
        forward_head = pose_metrics.get("forward_head_distance", 0.0)
        shoulder_symmetry = pose_metrics.get("shoulder_symmetry", 1.0)
        shoulder_level_diff = 1.0 - shoulder_symmetry
        
        head_pitch_score = self._calculate_angle_score(
            pitch, 
            self._reference_posture.head_pitch_range[0],
            self._reference_posture.head_pitch_range[1]
        )
        
        head_yaw_score = self._calculate_angle_score(
            yaw,
            self._reference_posture.head_yaw_range[0],
            self._reference_posture.head_yaw_range[1]
        )
        
        head_roll_score = self._calculate_angle_score(
            roll,
            self._reference_posture.head_roll_range[0],
            self._reference_posture.head_roll_range[1]
        )
        
        forward_head_score = self._calculate_forward_head_score(
            forward_head,
            self._reference_posture.nose_to_shoulder_ratio
        )
        
        shoulder_level_score = self._calculate_shoulder_level_score(
            shoulder_level_diff,
            self._reference_posture.shoulder_level_tolerance
        )
        
        overall_score = (
            head_pitch_score * 0.25 +
            head_yaw_score * 0.2 +
            head_roll_score * 0.2 +
            forward_head_score * 0.2 +
            shoulder_level_score * 0.15
        )
        
        self._score_history.append(overall_score)
        smoothed_score = sum(self._score_history) / len(self._score_history)
        
        deviations: List[PostureDeviation] = []
        
        if head_pitch_score < 0.7:
            direction = "抬头" if pitch < self._reference_posture.head_pitch_range[0] else "低头"
            deviations.append(PostureDeviation(
                area="头部俯仰",
                current_value=pitch,
                recommended_value=(self._reference_posture.head_pitch_range[0] + 
                                   self._reference_posture.head_pitch_range[1]) / 2,
                deviation_percent=(1.0 - head_pitch_score) * 100,
                is_critical=head_pitch_score < 0.4,
                guidance_direction=direction,
                guidance_text=f"请{direction}，保持平视"
            ))
        
        if head_yaw_score < 0.7:
            direction = "向左转" if yaw < self._reference_posture.head_yaw_range[0] else "向右转"
            deviations.append(PostureDeviation(
                area="头部转向",
                current_value=yaw,
                recommended_value=0.0,
                deviation_percent=(1.0 - head_yaw_score) * 100,
                is_critical=head_yaw_score < 0.4,
                guidance_direction=direction,
                guidance_text=f"请{direction}，面对前方"
            ))
        
        if head_roll_score < 0.7:
            direction = "左歪" if roll < 0 else "右歪"
            deviations.append(PostureDeviation(
                area="头部倾斜",
                current_value=roll,
                recommended_value=0.0,
                deviation_percent=(1.0 - head_roll_score) * 100,
                is_critical=head_roll_score < 0.4,
                guidance_direction=direction,
                guidance_text="请摆正头部"
            ))
        
        if forward_head_score < 0.7:
            deviations.append(PostureDeviation(
                area="探颈",
                current_value=forward_head,
                recommended_value=self._reference_posture.nose_to_shoulder_ratio,
                deviation_percent=(1.0 - forward_head_score) * 100,
                is_critical=forward_head_score < 0.4,
                guidance_direction="向后收",
                guidance_text="请向后收下巴，避免探颈"
            ))
        
        if shoulder_level_score < 0.7:
            deviations.append(PostureDeviation(
                area="肩部倾斜",
                current_value=shoulder_level_diff,
                recommended_value=0.0,
                deviation_percent=(1.0 - shoulder_level_score) * 100,
                is_critical=shoulder_level_score < 0.4,
                guidance_direction="平衡",
                guidance_text="请保持双肩水平"
            ))
        
        result = ARCoachResult(
            overall_score=smoothed_score,
            overall_assessment=self._determine_assessment(smoothed_score),
            deviations=deviations,
            head_pitch_score=head_pitch_score,
            head_yaw_score=head_yaw_score,
            head_roll_score=head_roll_score,
            shoulder_level_score=shoulder_level_score,
            forward_head_score=forward_head_score
        )
        
        self._last_assessment = result
        return result
    
    def draw_virtual_coach(self,
                            frame: Any,
                            landmarks: Any,
                            assessment: ARCoachResult,
                            mp_pose: Any = None,
                            mp_drawing: Any = None) -> Any:
        if not self.config.coach_enabled:
            return frame
        
        if landmarks is None:
            return frame
        
        cv2 = self._get_cv2()
        np = self._get_numpy()
        
        h, w = frame.shape[:2]
        result_frame = frame.copy()
        
        if self.config.show_reference_bones and mp_drawing and mp_pose:
            try:
                overlay = frame.copy()
                
                pose_landmarks_spec = mp_drawing.DrawingSpec(
                    color=self.config.reference_color,
                    thickness=3,
                    circle_radius=4
                )
                pose_connection_spec = mp_drawing.DrawingSpec(
                    color=self.config.reference_color,
                    thickness=2
                )
                
                mp_drawing.draw_landmarks(
                    overlay,
                    landmarks,
                    mp_pose.POSE_CONNECTIONS,
                    pose_landmarks_spec,
                    pose_connection_spec
                )
                
                cv2.addWeighted(overlay, self.config.transparency, result_frame, 
                              1.0 - self.config.transparency, 0, result_frame)
                
            except Exception as e:
                print(f"绘制虚拟骨骼失败: {e}")
        
        if self.config.show_deviation_highlight and assessment.deviations:
            critical_areas = [d for d in assessment.deviations if d.is_critical]
            
            if critical_areas:
                cv2.rectangle(result_frame, (5, 5), (w - 5, h - 5),
                             self.config.warning_color, thickness=4)
        
        if self.config.show_assessment_text:
            assessment_name = POSTURE_ASSESSMENT_NAMES.get(
                assessment.overall_assessment, "未知"
            )
            
            if assessment.overall_assessment in [PostureAssessment.EXCELLENT, PostureAssessment.GOOD]:
                text_color = self.config.good_color
            elif assessment.overall_assessment == PostureAssessment.FAIR:
                text_color = (0, 255, 255)
            else:
                text_color = self.config.warning_color
            
            score_text = f"姿势评分: {int(assessment.overall_score * 100)}%"
            assessment_text = f"评估: {assessment_name}"
            
            y_offset = 140
            
            cv2.putText(result_frame, score_text, (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2)
            cv2.putText(result_frame, assessment_text, (20, y_offset + 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2)
            
            if self.config.show_guidance_arrows and assessment.deviations:
                guide_y = y_offset + 55
                for i, dev in enumerate(assessment.deviations[:3]):
                    guide_text = dev.guidance_text
                    color = self.config.warning_color if dev.is_critical else (0, 255, 255)
                    cv2.putText(result_frame, f"→ {guide_text}", (20, guide_y + i * 20),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
        
        return result_frame
    
    def get_last_assessment(self) -> Optional[ARCoachResult]:
        return self._last_assessment
    
    def get_guidance_summary(self) -> Dict[str, Any]:
        if self._last_assessment is None:
            return {
                "has_issues": False,
                "critical_count": 0,
                "warnings": [],
                "is_good_posture": True,
                "score": 1.0,
                "assessment": "未知"
            }
        
        critical_count = len([d for d in self._last_assessment.deviations if d.is_critical])
        warnings = [d.guidance_text for d in self._last_assessment.deviations]
        
        is_good_posture = (
            self._last_assessment.overall_assessment in 
            [PostureAssessment.EXCELLENT, PostureAssessment.GOOD]
        )
        
        return {
            "has_issues": len(self._last_assessment.deviations) > 0,
            "critical_count": critical_count,
            "warnings": warnings,
            "is_good_posture": is_good_posture,
            "score": self._last_assessment.overall_score,
            "assessment": POSTURE_ASSESSMENT_NAMES.get(
                self._last_assessment.overall_assessment, "未知"
            )
        }
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
    
    def reset(self):
        self._score_history.clear()
        self._last_assessment = None
