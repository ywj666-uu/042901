import time
import threading
from typing import Optional, Callable, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
import json
import os


@dataclass
class SessionData:
    session_id: str = field(default_factory=lambda: datetime.now().strftime("%Y%m%d_%H%M%S"))
    start_time: Any = field(default_factory=datetime.now)
    end_time: Optional[Any] = None
    duration: float = 0.0
    
    focus_duration: float = 0.0
    distracted_duration: float = 0.0
    distraction_count: int = 0
    
    avg_focus_score: float = 0.0
    min_focus_score: float = 1.0
    max_focus_score: float = 0.0
    
    avg_fatigue_score: float = 0.0
    max_fatigue_score: float = 0.0
    yawn_count: int = 0
    eye_blink_count: int = 0
    eyes_closed_total: float = 0.0
    
    avg_posture_score: float = 0.0
    min_posture_score: float = 1.0
    bad_posture_count: int = 0
    bad_posture_total: float = 0.0
    posture_issues: Dict[str, int] = field(default_factory=dict)
    
    avg_head_tilt: float = 0.0
    avg_head_yaw: float = 0.0
    avg_head_pitch: float = 0.0
    
    _focus_samples: List[float] = field(default_factory=list)
    _fatigue_samples: List[float] = field(default_factory=list)
    _posture_samples: List[float] = field(default_factory=list)
    
    def end_session(self):
        self.end_time = datetime.now()
        if self.start_time:
            self.duration = (self.end_time - self.start_time).total_seconds()
        
        if self._focus_samples:
            self.avg_focus_score = sum(self._focus_samples) / len(self._focus_samples)
            self.min_focus_score = min(self._focus_samples)
            self.max_focus_score = max(self._focus_samples)
        
        if self._fatigue_samples:
            self.avg_fatigue_score = sum(self._fatigue_samples) / len(self._fatigue_samples)
            self.max_fatigue_score = max(self._fatigue_samples)
        
        if self._posture_samples:
            self.avg_posture_score = sum(self._posture_samples) / len(self._posture_samples)
            self.min_posture_score = min(self._posture_samples)
    
    def add_sample(self, 
                   focus_score: float,
                   fatigue_score: float,
                   posture_score: float,
                   head_tilt: float = 0.0,
                   head_yaw: float = 0.0,
                   head_pitch: float = 0.0):
        self._focus_samples.append(focus_score)
        self._fatigue_samples.append(fatigue_score)
        self._posture_samples.append(posture_score)
        
        sample_count = len(self._posture_samples)
        self.avg_head_tilt = (self.avg_head_tilt * (sample_count - 1) + head_tilt) / sample_count
        self.avg_head_yaw = (self.avg_head_yaw * (sample_count - 1) + head_yaw) / sample_count
        self.avg_head_pitch = (self.avg_head_pitch * (sample_count - 1) + head_pitch) / sample_count
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration": self.duration,
            "focus": {
                "focus_duration": self.focus_duration,
                "distracted_duration": self.distracted_duration,
                "distraction_count": self.distraction_count,
                "avg_focus_score": self.avg_focus_score,
                "min_focus_score": self.min_focus_score,
                "max_focus_score": self.max_focus_score
            },
            "fatigue": {
                "avg_fatigue_score": self.avg_fatigue_score,
                "max_fatigue_score": self.max_fatigue_score,
                "yawn_count": self.yawn_count,
                "eye_blink_count": self.eye_blink_count,
                "eyes_closed_total": self.eyes_closed_total
            },
            "posture": {
                "avg_posture_score": self.avg_posture_score,
                "min_posture_score": self.min_posture_score,
                "bad_posture_count": self.bad_posture_count,
                "bad_posture_total": self.bad_posture_total,
                "posture_issues": self.posture_issues,
                "avg_head_tilt": self.avg_head_tilt,
                "avg_head_yaw": self.avg_head_yaw,
                "avg_head_pitch": self.avg_head_pitch
            }
        }


@dataclass
class DailyReport:
    date: Any
    date_str: str = ""
    
    def __post_init__(self):
        if not self.date_str:
            self.date_str = self.date.strftime("%Y-%m-%d")
        
        self.sessions: List[SessionData] = []
        
        self.total_duration: float = 0.0
        self.total_focus_duration: float = 0.0
        self.total_distracted_duration: float = 0.0
        
        self.avg_daily_focus: float = 0.0
        self.avg_daily_fatigue: float = 0.0
        self.avg_daily_posture: float = 0.0
        
        self.total_distraction_count: int = 0
        self.total_yawn_count: int = 0
        self.total_bad_posture_count: int = 0
        
        self.health_score: float = 0.0
        self.health_level: str = "待评估"
    
    def add_session(self, session: SessionData):
        self.sessions.append(session)
        self._calculate_daily_stats()
    
    def _calculate_daily_stats(self):
        if not self.sessions:
            return
        
        total_focus = 0.0
        total_fatigue = 0.0
        total_posture = 0.0
        
        for session in self.sessions:
            self.total_duration += session.duration
            self.total_focus_duration += session.focus_duration
            self.total_distracted_duration += session.distracted_duration
            
            total_focus += session.avg_focus_score
            total_fatigue += session.avg_fatigue_score
            total_posture += session.avg_posture_score
            
            self.total_distraction_count += session.distraction_count
            self.total_yawn_count += session.yawn_count
            self.total_bad_posture_count += session.bad_posture_count
        
        session_count = len(self.sessions)
        self.avg_daily_focus = total_focus / session_count if session_count > 0 else 0.0
        self.avg_daily_fatigue = total_fatigue / session_count if session_count > 0 else 0.0
        self.avg_daily_posture = total_posture / session_count if session_count > 0 else 0.0
        
        self._calculate_health_score()
    
    def _calculate_health_score(self):
        focus_weight = 0.35
        posture_weight = 0.35
        fatigue_weight = 0.30
        
        focus_score = self.avg_daily_focus
        posture_score = self.avg_daily_posture
        fatigue_score = 1.0 - self.avg_daily_fatigue
        
        self.health_score = (
            focus_score * focus_weight +
            posture_score * posture_weight +
            fatigue_score * fatigue_weight
        )
        
        if self.health_score >= 0.8:
            self.health_level = "优秀"
        elif self.health_score >= 0.6:
            self.health_level = "良好"
        elif self.health_score >= 0.4:
            self.health_level = "一般"
        elif self.health_score >= 0.2:
            self.health_level = "较差"
        else:
            self.health_level = "很差"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "date": self.date_str,
            "summary": {
                "total_duration": self.total_duration,
                "total_focus_duration": self.total_focus_duration,
                "total_distracted_duration": self.total_distracted_duration,
                "avg_daily_focus": self.avg_daily_focus,
                "avg_daily_fatigue": self.avg_daily_fatigue,
                "avg_daily_posture": self.avg_daily_posture,
                "health_score": self.health_score,
                "health_level": self.health_level,
                "total_distraction_count": self.total_distraction_count,
                "total_yawn_count": self.total_yawn_count,
                "total_bad_posture_count": self.total_bad_posture_count
            },
            "sessions": [s.to_dict() for s in self.sessions]
        }


class ReportGenerator:
    def __init__(self, output_dir: Optional[str] = None):
        if output_dir is None:
            output_dir = os.path.join(os.path.expanduser("~"), "PostureMonitor", "reports")
        
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.current_session: Optional[SessionData] = None
        self.daily_reports: Dict[str, DailyReport] = {}
        
    def start_new_session(self) -> SessionData:
        if self.current_session:
            self.end_current_session()
        
        self.current_session = SessionData()
        return self.current_session
    
    def end_current_session(self) -> Optional[SessionData]:
        if not self.current_session:
            return None
        
        self.current_session.end_session()
        
        date_key = self.current_session.start_time.strftime("%Y-%m-%d")
        if date_key not in self.daily_reports:
            self.daily_reports[date_key] = DailyReport(self.current_session.start_time)
        
        self.daily_reports[date_key].add_session(self.current_session)
        
        ended_session = self.current_session
        self.current_session = None
        return ended_session
    
    def update_session_data(self,
                            focus_score: float,
                            fatigue_score: float,
                            posture_score: float,
                            focus_duration: float = 0.0,
                            distracted_duration: float = 0.0,
                            distraction_count: int = 0,
                            yawn_count: int = 0,
                            eye_blink_count: int = 0,
                            eyes_closed_total: float = 0.0,
                            bad_posture_count: int = 0,
                            bad_posture_total: float = 0.0,
                            posture_issues: Optional[Dict[str, int]] = None,
                            head_tilt: float = 0.0,
                            head_yaw: float = 0.0,
                            head_pitch: float = 0.0):
        if not self.current_session:
            return
        
        self.current_session.add_sample(focus_score, fatigue_score, posture_score,
                                         head_tilt, head_yaw, head_pitch)
        
        self.current_session.focus_duration = focus_duration
        self.current_session.distracted_duration = distracted_duration
        self.current_session.distraction_count = distraction_count
        
        self.current_session.yawn_count = yawn_count
        self.current_session.eye_blink_count = eye_blink_count
        self.current_session.eyes_closed_total = eyes_closed_total
        
        self.current_session.bad_posture_count = bad_posture_count
        self.current_session.bad_posture_total = bad_posture_total
        
        if posture_issues:
            for issue, count in posture_issues.items():
                self.current_session.posture_issues[issue] = count
    
    def generate_html_report(self, daily_report: Optional[DailyReport] = None) -> str:
        if daily_report is None:
            today = datetime.now()
            date_key = today.strftime("%Y-%m-%d")
            if date_key in self.daily_reports:
                daily_report = self.daily_reports[date_key]
            else:
                return "<p>今日暂无数据</p>"
        
        html = self._create_html_template(daily_report)
        return html
    
    def _create_html_template(self, report: DailyReport) -> str:
        def format_duration(seconds: float) -> str:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            
            if hours > 0:
                return f"{hours}小时{minutes}分钟{secs}秒"
            elif minutes > 0:
                return f"{minutes}分钟{secs}秒"
            else:
                return f"{secs}秒"
        
        def get_score_color(score: float) -> str:
            if score >= 0.7:
                return "#28a745"
            elif score >= 0.5:
                return "#ffc107"
            else:
                return "#dc3545"
        
        def get_score_bar(score: float) -> str:
            color = get_score_color(score)
            percentage = int(score * 100)
            return f'''
            <div style="width: 100%; background-color: #e9ecef; border-radius: 10px; overflow: hidden;">
                <div style="width: {percentage}%; background-color: {color}; height: 20px; border-radius: 10px; transition: width 0.3s;"></div>
            </div>
            <div style="text-align: center; margin-top: 5px; font-weight: bold; color: {color};">{percentage}%</div>
            '''
        
        focus_ratio = report.total_focus_duration / report.total_duration if report.total_duration > 0 else 0
        
        html = f'''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>每日健康报告 - {report.date_str}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Microsoft YaHei', 'Segoe UI', sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}
        .container {{
            max-width: 1000px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        .header .date {{
            font-size: 1.2em;
            opacity: 0.9;
        }}
        .health-level {{
            display: inline-block;
            margin-top: 20px;
            padding: 10px 30px;
            background: rgba(255,255,255,0.2);
            border-radius: 30px;
            font-size: 1.5em;
            font-weight: bold;
        }}
        .content {{
            padding: 40px;
        }}
        .section {{
            margin-bottom: 40px;
        }}
        .section h2 {{
            color: #667eea;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #667eea;
            display: inline-block;
        }}
        .score-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 30px;
            margin-top: 20px;
        }}
        .score-card {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 15px;
            text-align: center;
        }}
        .score-card h3 {{
            color: #495057;
            margin-bottom: 15px;
            font-size: 1.1em;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 20px;
            margin-top: 20px;
        }}
        .stat-item {{
            display: flex;
            justify-content: space-between;
            padding: 15px 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }}
        .stat-item .label {{
            color: #6c757d;
        }}
        .stat-item .value {{
            font-weight: bold;
            color: #495057;
        }}
        .sessions-list {{
            margin-top: 20px;
        }}
        .session-item {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 15px;
        }}
        .session-header {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 15px;
        }}
        .session-id {{
            font-weight: bold;
            color: #667eea;
        }}
        .session-time {{
            color: #6c757d;
            font-size: 0.9em;
        }}
        .session-stats {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
        }}
        .session-stat {{
            text-align: center;
            padding: 10px;
            background: white;
            border-radius: 8px;
        }}
        .session-stat .value {{
            font-weight: bold;
            font-size: 1.1em;
        }}
        .session-stat .label {{
            font-size: 0.8em;
            color: #6c757d;
        }}
        .footer {{
            text-align: center;
            padding: 30px;
            color: #6c757d;
            background: #f8f9fa;
            font-size: 0.9em;
        }}
        .recommendations {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 20px;
            border-radius: 5px;
            margin-top: 20px;
        }}
        .recommendations h3 {{
            color: #856404;
            margin-bottom: 10px;
        }}
        .recommendations ul {{
            color: #856404;
            margin-left: 20px;
        }}
        .recommendations li {{
            margin-bottom: 8px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 每日健康报告</h1>
            <div class="date">{report.date_str}</div>
            <div class="health-level">健康等级: {report.health_level}</div>
        </div>
        
        <div class="content">
            <div class="section">
                <h2>📈 综合健康评分</h2>
                <div class="score-grid">
                    <div class="score-card">
                        <h3>🎯 专注度评分</h3>
                        {get_score_bar(report.avg_daily_focus)}
                    </div>
                    <div class="score-card">
                        <h3>💪 坐姿评分</h3>
                        {get_score_bar(report.avg_daily_posture)}
                    </div>
                    <div class="score-card">
                        <h3>😴 疲劳度评分</h3>
                        {get_score_bar(1 - report.avg_daily_fatigue)}
                    </div>
                </div>
            </div>
            
            <div class="section">
                <h2>📋 今日统计</h2>
                <div class="stats-grid">
                    <div class="stat-item">
                        <span class="label">总工作时长</span>
                        <span class="value">{format_duration(report.total_duration)}</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">专注时长</span>
                        <span class="value">{format_duration(report.total_focus_duration)}</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">分心时长</span>
                        <span class="value">{format_duration(report.total_distracted_duration)}</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">专注率</span>
                        <span class="value">{int(focus_ratio * 100)}%</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">分心次数</span>
                        <span class="value">{report.total_distraction_count} 次</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">打哈欠次数</span>
                        <span class="value">{report.total_yawn_count} 次</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">不良坐姿次数</span>
                        <span class="value">{report.total_bad_posture_count} 次</span>
                    </div>
                    <div class="stat-item">
                        <span class="label">会话数量</span>
                        <span class="value">{len(report.sessions)} 个</span>
                    </div>
                </div>
            </div>
            
            <div class="section">
                <h2>💡 健康建议</h2>
                <div class="recommendations">
                    <h3>根据今日数据，建议您：</h3>
                    <ul>
'''
        
        if report.avg_daily_posture < 0.6:
            html += '''
                        <li>您的坐姿需要改进，建议每30分钟站起来活动一下</li>
                        <li>调整显示器高度，使其与眼睛平齐</li>
'''
        
        if report.avg_daily_fatigue > 0.4:
            html += '''
                        <li>检测到疲劳迹象，建议适当休息，每小时休息5-10分钟</li>
                        <li>保持充足的睡眠，避免熬夜</li>
'''
        
        if report.avg_daily_focus < 0.5:
            html += '''
                        <li>专注度较低，可以尝试番茄工作法（25分钟专注+5分钟休息）</li>
                        <li>减少环境干扰，保持工作区域整洁</li>
'''
        
        html += '''
                        <li>建议进行眼部保健，每隔一段时间远眺窗外</li>
                        <li>保持适当的饮水，有助于保持清醒状态</li>
                    </ul>
                </div>
            </div>
            
            <div class="section">
                <h2>🕐 会话详情</h2>
                <div class="sessions-list">
'''
        
        for i, session in enumerate(report.sessions, 1):
            session_focus_ratio = session.focus_duration / session.duration if session.duration > 0 else 0
            html += f'''
                    <div class="session-item">
                        <div class="session-header">
                            <span class="session-id">会话 #{i} (ID: {session.session_id})</span>
                            <span class="session-time">{format_duration(session.duration)}</span>
                        </div>
                        <div class="session-stats">
                            <div class="session-stat">
                                <div class="value" style="color: {get_score_color(session.avg_focus_score)}">{int(session.avg_focus_score * 100)}%</div>
                                <div class="label">专注度</div>
                            </div>
                            <div class="session-stat">
                                <div class="value" style="color: {get_score_color(session.avg_posture_score)}">{int(session.avg_posture_score * 100)}%</div>
                                <div class="label">坐姿</div>
                            </div>
                            <div class="session-stat">
                                <div class="value" style="color: {get_score_color(1 - session.avg_fatigue_score)}">{int((1 - session.avg_fatigue_score) * 100)}%</div>
                                <div class="label">清醒度</div>
                            </div>
                        </div>
                    </div>
'''
        
        html += f'''
                </div>
            </div>
        </div>
        
        <div class="footer">
            <p>智能坐姿矫正与专注度分析系统 | 报告生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
            <p>本报告仅供参考，如有持续不适请咨询专业医生</p>
        </div>
    </div>
</body>
</html>
'''
        
        return html
    
    def save_report(self, filename: Optional[str] = None) -> str:
        if not filename:
            today = datetime.now().strftime("%Y-%m-%d")
            filename = f"report_{today}.html"
        
        file_path = self.output_dir / filename
        
        html_content = self.generate_html_report()
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return str(file_path)
    
    def save_session_json(self, session: Optional[SessionData] = None) -> str:
        if session is None:
            session = self.current_session
        
        if session is None:
            return ""
        
        json_dir = self.output_dir / "sessions"
        json_dir.mkdir(exist_ok=True)
        
        filename = f"session_{session.session_id}.json"
        file_path = json_dir / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(session.to_dict(), f, indent=2, ensure_ascii=False)
        
        return str(file_path)
    
    def load_daily_report(self, date_str: str) -> Optional[DailyReport]:
        if date_str in self.daily_reports:
            return self.daily_reports[date_str]
        
        json_file = self.output_dir / f"daily_{date_str}.json"
        if json_file.exists():
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            date = datetime.strptime(date_str, "%Y-%m-%d")
            report = DailyReport(date)
            
            for session_data in data.get("sessions", []):
                session = SessionData()
                session.session_id = session_data["session_id"]
                session.duration = session_data["duration"]
                session.avg_focus_score = session_data["focus"]["avg_focus_score"]
                session.avg_fatigue_score = session_data["fatigue"]["avg_fatigue_score"]
                session.avg_posture_score = session_data["posture"]["avg_posture_score"]
                report.sessions.append(session)
            
            report._calculate_daily_stats()
            self.daily_reports[date_str] = report
            return report
        
        return None
