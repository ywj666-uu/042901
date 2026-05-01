import time
import threading
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass, field
from queue import Queue, Empty
from enum import Enum


class DialectType(Enum):
    STANDARD = "standard"
    NORTHEAST = "northeast"
    SICHUAN = "sichuan"
    GUANGDONG = "guangdong"
    HENAN = "henan"


DIALECT_NAMES = {
    DialectType.STANDARD: "普通话",
    DialectType.NORTHEAST: "东北话",
    DialectType.SICHUAN: "四川话",
    DialectType.GUANGDONG: "广东话",
    DialectType.HENAN: "河南话",
}


NORTHEAST_PRAISE_MESSAGES = [
    "老铁，这姿势老帅了！整得挺标准啊！",
    "哎呀妈呀，这坐姿太板正了！继续保持啊！",
    "杠杠的！老铁你这坐姿绝了，太标准了！",
    "必须给你点个赞！这姿势整得贼拉标准！",
    "老铁666！这坐姿整得明白儿的！",
    "小样儿，整得还挺像样儿！继续保持啊！",
    "敞亮！这坐姿整得太敞亮了！",
    "得劲儿！这姿势坐着肯定得劲儿！",
]

SICHUAN_PRAISE_MESSAGES = [
    "巴适得板！这坐姿简直太巴适了！",
    "雄起！你这坐姿整得相当标准哈！",
    "安逸得很！这姿势坐到舒服惨了！",
    "要得要得！这坐姿整得太要得了！",
    "霸道！这坐姿整得太霸道了！",
    "扎起！继续保持哈，这坐姿安逸得很！",
]

GUANGDONG_PRAISE_MESSAGES = [
    "靓仔！呢个姿势真系正啊！",
    "掂过碌蔗！呢个坐姿真系掂！",
    "犀利！呢个姿势真系犀利啊！",
    "正啊！呢个坐姿真系正到爆！",
    "得得得！呢个姿势整得真系得！",
]

HENAN_PRAISE_MESSAGES = [
    "中！这坐姿整得真中！",
    "可得劲！这姿势坐着可得劲！",
    "中中中！这坐姿整得太中了！",
    "不赖不赖！这姿势整得真不赖！",
    "齐整！这坐姿整得真齐整！",
]

STANDARD_PRAISE_MESSAGES = [
    "太棒了！你的坐姿非常标准！",
    "完美！继续保持这个姿势！",
    "优秀！这是正确的坐姿！",
    "很好！你的坐姿很标准！",
    "正确！请继续保持这个姿势！",
]


FATIGUE_WARNING_MESSAGES = {
    DialectType.STANDARD: [
        "检测到您可能疲劳，请休息一下",
        "您看起来有些困倦，建议站起来活动一下",
        "注意休息，长时间工作容易疲劳",
    ],
    DialectType.NORTHEAST: [
        "老铁，瞅你这状态有点懵啊，歇会儿呗？",
        "哎呀妈呀，这眼睛都快闭上了，起来溜达溜达！",
        "别硬撑了老铁，歇会儿再整！",
    ],
    DialectType.SICHUAN: [
        "遭不住了哇？歇一哈嘛！",
        "眼睛都要闭上了，起来活动一哈撒！",
        "累了就歇到，身体是本钱噻！",
    ],
    DialectType.GUANGDONG: [
        "攰啦？唞唞先啦！",
        "眼瞓咗？起身活动下啦！",
        "唔好硬撑啦，唞唞先啦！",
    ],
    DialectType.HENAN: [
        "累了吧？歇会儿再弄！",
        "瞅你困类，起来活动活动！",
        "别硬撑了，歇会儿中不中？",
    ],
}


POSTURE_WARNING_MESSAGES = {
    DialectType.STANDARD: [
        "您的坐姿不正确，请调整坐姿",
        "请保持正确的坐姿，抬头挺胸",
        "检测到不良坐姿，请注意调整",
    ],
    DialectType.NORTHEAST: [
        "我说老铁，你这姿势咋整的？给我坐直溜儿的！",
        "别窝着啊！坐直溜儿的，抬头挺胸！",
        "哎呀妈呀，这姿势也太埋汰了，给我整过来！",
    ],
    DialectType.SICHUAN: [
        "坐端正嘛！莫歪起歪起的！",
        "抬头挺胸撒！莫驼起背背！",
        "要得要不得？坐端正点儿噻！",
    ],
    DialectType.GUANGDONG: [
        "坐端正啲啦！唔好佗背！",
        "抬头挺胸啦！唔好缩埋一旧！",
        "呢个姿势唔得啊！坐端正啲啦！",
    ],
    DialectType.HENAN: [
        "坐端正！别佝偻着！",
        "抬头挺胸中不中？坐直溜儿类！",
        "你这姿势不中！给我坐直！",
    ],
}


DISTRACTION_WARNING_MESSAGES = {
    DialectType.STANDARD: [
        "您似乎有些分心，请专注工作",
        "检测到分心状态，请集中注意力",
        "请注意专注当前任务",
    ],
    DialectType.NORTHEAST: [
        "瞅啥呢老铁？给我集中注意力！",
        "别整那没用的！专注干活儿！",
        "想啥呢？给我精神儿的！",
    ],
    DialectType.SICHUAN: [
        "在想啥子？集中注意力嘛！",
        "莫走神儿撒！专注到工作上！",
        "想啥子想？给我整起走！",
    ],
    DialectType.GUANGDONG: [
        "唗唗唗！集中精神啦！",
        "唔好分心啦！专注工作啦！",
        "谂紧乜？集中精神先啦！",
    ],
    DialectType.HENAN: [
        "想啥类？集中注意力中不中？",
        "别走神儿！专注干活儿！",
        "给我精神点儿！别想那些没用类！",
    ],
}


POMODORO_MESSAGES = {
    DialectType.STANDARD: {
        "work_start": "工作时间开始了，请专注工作",
        "work_half": "时间已经过半，请继续保持专注",
        "work_end": "工作时间结束，休息一下吧",
        "break_start": "休息时间开始了，放松一下",
        "break_half": "休息时间已经过半",
        "break_end": "休息时间结束，准备开始工作",
    },
    DialectType.NORTHEAST: {
        "work_start": "老铁，开工了！给我精神儿的！",
        "work_half": "时间造半儿了，继续整！",
        "work_end": "干完了老铁！歇会儿去吧！",
        "break_start": "歇着了啊！该浪浪会儿去！",
        "break_half": "歇一半儿了啊！",
        "break_end": "歇够了吧？起来整活儿！",
    },
    DialectType.SICHUAN: {
        "work_start": "开工了哈！雄起！",
        "work_half": "整了一半了，继续雄起！",
        "work_end": "整完了！歇到起！",
        "break_start": "耍一哈！放松放松！",
        "break_half": "耍了一半了哦！",
        "break_end": "耍够了哇？又整起走！",
    },
    DialectType.GUANGDONG: {
        "work_start": "开工啦！俾啲精神！",
        "work_half": "做咗一半啦，继续努力！",
        "work_end": "做完啦！唞唞先啦！",
        "break_start": "休息啦！放松下先！",
        "break_half": "唞咗一半啦！",
        "break_end": "唞够啦？继续做嘢啦！",
    },
    DialectType.HENAN: {
        "work_start": "开始干活儿了！精神儿类！",
        "work_half": "干一半儿了，继续弄！",
        "work_end": "干完了！歇会儿去吧！",
        "break_start": "歇会儿吧！放松放松！",
        "break_half": "歇一半儿了啊！",
        "break_end": "歇够了吧？起来干活儿！",
    },
}


LIGHT_MESSAGES = {
    DialectType.STANDARD: {
        "too_dark": "环境光线较暗，建议开灯保护视力",
        "too_bright": "环境光线过强，建议调整光线",
        "normal": "环境光线适中，继续保持",
    },
    DialectType.NORTHEAST: {
        "too_dark": "我说老铁，这屋儿太黑了，开点灯呗？",
        "too_bright": "这光也太亮了，晃眼睛！调调呗？",
        "normal": "这光正合适，敞亮！",
    },
    DialectType.SICHUAN: {
        "too_dark": "屋头太黑了噻，开个灯嘛！",
        "too_bright": "光太亮了晃眼睛，调一哈撒！",
        "normal": "光线巴适得板！",
    },
    DialectType.GUANGDONG: {
        "too_dark": "屋头太暗啦，开下灯啦！",
        "too_bright": "光太光啦，调暗啲啦！",
        "normal": "光线刚刚好！",
    },
    DialectType.HENAN: {
        "too_dark": "屋类太黑了，开点灯中不中？",
        "too_bright": "光太亮了晃眼，调调呗？",
        "normal": "这光线可得劲！",
    },
}


@dataclass
class VoiceConfig:
    dialect: DialectType = DialectType.STANDARD
    voice_enabled: bool = True
    praise_enabled: bool = True
    warning_enabled: bool = True
    voice_rate: int = 150
    voice_volume: float = 0.8
    praise_cooldown: float = 30.0
    warning_cooldown: float = 5.0


class DialectVoiceService:
    def __init__(self, config: Optional[VoiceConfig] = None):
        self.config = config or VoiceConfig()
        
        self._engine: Optional[Any] = None
        self._message_queue: Queue = Queue()
        self._speaking_thread: Optional[threading.Thread] = None
        self._running = False
        
        self._last_praise_time: float = 0.0
        self._last_warning_time: Dict[str, float] = {
            "fatigue": 0.0,
            "posture": 0.0,
            "distraction": 0.0,
            "light": 0.0,
            "pomodoro": 0.0,
        }
        
        self._consecutive_good_posture_count: int = 0
        self._last_good_posture_time: float = 0.0
        
        self._alert_history: list = []
        
        self.on_alert_start: Optional[Callable[[str], None]] = None
        self.on_alert_end: Optional[Callable[[str], None]] = None
        
        self._init_engine()
    
    def _init_engine(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty('rate', self.config.voice_rate)
            self._engine.setProperty('volume', self.config.voice_volume)
            
            voices = self._engine.getProperty('voices')
            if voices:
                for voice in voices:
                    if 'chinese' in voice.name.lower() or 'zh' in voice.id.lower():
                        self._engine.setProperty('voice', voice.id)
                        break
        except ImportError:
            try:
                import win32com.client
                self._engine = win32com.client.Dispatch("SAPI.SpVoice")
                self._engine.Rate = self.config.voice_rate // 10
            except ImportError:
                self._engine = None
                print("警告: 未找到语音引擎。请安装 pyttsx3 或 pywin32")
    
    def set_dialect(self, dialect: DialectType):
        self.config.dialect = dialect
    
    def get_dialect_name(self) -> str:
        return DIALECT_NAMES.get(self.config.dialect, "普通话")
    
    def get_available_dialects(self) -> Dict[DialectType, str]:
        return DIALECT_NAMES.copy()
    
    def _speak_worker(self):
        while self._running:
            try:
                message = self._message_queue.get(timeout=0.5)
                if message is None:
                    continue
                
                if self.on_alert_start:
                    self.on_alert_start(message)
                
                self._speak_message(message)
                
                if self.on_alert_end:
                    self.on_alert_end(message)
                    
            except Empty:
                continue
    
    def _speak_message(self, message: str):
        if self._engine is None or not self.config.voice_enabled:
            return
        
        try:
            if hasattr(self._engine, 'say'):
                self._engine.say(message)
                self._engine.runAndWait()
            elif hasattr(self._engine, 'Speak'):
                self._engine.Speak(message)
        except Exception as e:
            print(f"语音播报错误: {e}")
    
    def _check_cooldown(self, alert_type: str, cooldown: float) -> bool:
        current_time = time.time()
        last_time = self._last_warning_time.get(alert_type, 0.0)
        
        if current_time - last_time < cooldown:
            return False
        
        self._last_warning_time[alert_type] = current_time
        return True
    
    def _check_praise_cooldown(self) -> bool:
        current_time = time.time()
        if current_time - self._last_praise_time < self.config.praise_cooldown:
            return False
        self._last_praise_time = current_time
        return True
    
    def get_praise_message(self) -> str:
        messages = {
            DialectType.STANDARD: STANDARD_PRAISE_MESSAGES,
            DialectType.NORTHEAST: NORTHEAST_PRAISE_MESSAGES,
            DialectType.SICHUAN: SICHUAN_PRAISE_MESSAGES,
            DialectType.GUANGDONG: GUANGDONG_PRAISE_MESSAGES,
            DialectType.HENAN: HENAN_PRAISE_MESSAGES,
        }
        
        import random
        dialect_messages = messages.get(self.config.dialect, STANDARD_PRAISE_MESSAGES)
        return random.choice(dialect_messages)
    
    def get_warning_message(self, alert_type: str) -> str:
        message_maps = {
            "fatigue": FATIGUE_WARNING_MESSAGES,
            "posture": POSTURE_WARNING_MESSAGES,
            "distraction": DISTRACTION_WARNING_MESSAGES,
        }
        
        messages = message_maps.get(alert_type, FATIGUE_WARNING_MESSAGES)
        dialect_messages = messages.get(self.config.dialect, messages[DialectType.STANDARD])
        
        import random
        return random.choice(dialect_messages)
    
    def get_pomodoro_message(self, event_type: str) -> str:
        pomodoro_map = POMODORO_MESSAGES.get(self.config.dialect, POMODORO_MESSAGES[DialectType.STANDARD])
        return pomodoro_map.get(event_type, "")
    
    def get_light_message(self, light_type: str) -> str:
        light_map = LIGHT_MESSAGES.get(self.config.dialect, LIGHT_MESSAGES[DialectType.STANDARD])
        return light_map.get(light_type, "")
    
    def praise_good_posture(self, consecutive_count: int = 1) -> bool:
        if not self.config.voice_enabled or not self.config.praise_enabled:
            return False
        
        self._consecutive_good_posture_count = consecutive_count
        
        if consecutive_count < 5:
            return False
        
        if not self._check_praise_cooldown():
            return False
        
        message = self.get_praise_message()
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": "praise",
            "message": message,
            "dialect": self.config.dialect.value,
            "consecutive_count": consecutive_count,
            "timestamp": time.time()
        })
        
        return True
    
    def alert_fatigue(self) -> bool:
        if not self.config.voice_enabled or not self.config.warning_enabled:
            return False
        
        if not self._check_cooldown("fatigue", self.config.warning_cooldown):
            return False
        
        message = self.get_warning_message("fatigue")
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": "fatigue",
            "message": message,
            "dialect": self.config.dialect.value,
            "timestamp": time.time()
        })
        
        return True
    
    def alert_posture(self, issues: list = None) -> bool:
        if not self.config.voice_enabled or not self.config.warning_enabled:
            return False
        
        if not self._check_cooldown("posture", self.config.warning_cooldown):
            return False
        
        if issues and self.config.dialect == DialectType.STANDARD:
            issue_str = "、".join(issues)
            message = f"检测到{issue_str}，请调整坐姿"
        else:
            message = self.get_warning_message("posture")
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": "posture",
            "message": message,
            "dialect": self.config.dialect.value,
            "issues": issues,
            "timestamp": time.time()
        })
        
        return True
    
    def alert_distraction(self) -> bool:
        if not self.config.voice_enabled or not self.config.warning_enabled:
            return False
        
        if not self._check_cooldown("distraction", self.config.warning_cooldown):
            return False
        
        message = self.get_warning_message("distraction")
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": "distraction",
            "message": message,
            "dialect": self.config.dialect.value,
            "timestamp": time.time()
        })
        
        return True
    
    def alert_pomodoro(self, event_type: str) -> bool:
        if not self.config.voice_enabled:
            return False
        
        if not self._check_cooldown("pomodoro", 1.0):
            return False
        
        message = self.get_pomodoro_message(event_type)
        if not message:
            return False
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": "pomodoro",
            "message": message,
            "dialect": self.config.dialect.value,
            "event_type": event_type,
            "timestamp": time.time()
        })
        
        return True
    
    def alert_light(self, light_type: str) -> bool:
        if not self.config.voice_enabled or not self.config.warning_enabled:
            return False
        
        if not self._check_cooldown("light", 30.0):
            return False
        
        message = self.get_light_message(light_type)
        if not message:
            return False
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": "light",
            "message": message,
            "dialect": self.config.dialect.value,
            "light_type": light_type,
            "timestamp": time.time()
        })
        
        return True
    
    def alert_custom(self, message: str, alert_type: str = "custom") -> bool:
        if not self.config.voice_enabled:
            return False
        
        if self._running:
            self._message_queue.put(message)
        
        self._alert_history.append({
            "type": alert_type,
            "message": message,
            "dialect": self.config.dialect.value,
            "timestamp": time.time()
        })
        
        return True
    
    def start(self):
        if self._running:
            return
        
        self._running = True
        self._speaking_thread = threading.Thread(target=self._speak_worker, daemon=True)
        self._speaking_thread.start()
    
    def stop(self):
        self._running = False
        if self._speaking_thread:
            self._speaking_thread.join(timeout=2.0)
    
    def reset_cooldown(self):
        self._last_praise_time = 0.0
        for key in self._last_warning_time:
            self._last_warning_time[key] = 0.0
        self._consecutive_good_posture_count = 0
    
    def get_alert_history(self) -> list:
        return self._alert_history.copy()
    
    def get_alert_count_by_type(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for event in self._alert_history:
            event_type = event.get("type", "unknown")
            counts[event_type] = counts.get(event_type, 0) + 1
        return counts
    
    def clear_history(self):
        self._alert_history.clear()
    
    def is_available(self) -> bool:
        return self._engine is not None
    
    def update_config(self,
                      dialect: Optional[DialectType] = None,
                      voice_enabled: Optional[bool] = None,
                      praise_enabled: Optional[bool] = None,
                      warning_enabled: Optional[bool] = None,
                      voice_rate: Optional[int] = None,
                      voice_volume: Optional[float] = None,
                      praise_cooldown: Optional[float] = None,
                      warning_cooldown: Optional[float] = None):
        if dialect is not None:
            self.config.dialect = dialect
        
        if voice_enabled is not None:
            self.config.voice_enabled = voice_enabled
        
        if praise_enabled is not None:
            self.config.praise_enabled = praise_enabled
        
        if warning_enabled is not None:
            self.config.warning_enabled = warning_enabled
        
        if voice_rate is not None:
            self.config.voice_rate = voice_rate
            if self._engine:
                if hasattr(self._engine, 'setProperty'):
                    self._engine.setProperty('rate', voice_rate)
                elif hasattr(self._engine, 'Rate'):
                    self._engine.Rate = voice_rate // 10
        
        if voice_volume is not None:
            self.config.voice_volume = max(0.0, min(1.0, voice_volume))
            if self._engine and hasattr(self._engine, 'setProperty'):
                self._engine.setProperty('volume', self.config.voice_volume)
        
        if praise_cooldown is not None:
            self.config.praise_cooldown = praise_cooldown
        
        if warning_cooldown is not None:
            self.config.warning_cooldown = warning_cooldown
