import time
import json
import hashlib
import hmac
import base64
import threading
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod
from pathlib import Path
from datetime import datetime


class SyncStatus(Enum):
    IDLE = "idle"
    SYNCING = "syncing"
    SUCCESS = "success"
    FAILED = "failed"
    PENDING = "pending"


SYNC_STATUS_NAMES = {
    SyncStatus.IDLE: "空闲",
    SyncStatus.SYNCING: "同步中",
    SyncStatus.SUCCESS: "同步成功",
    SyncStatus.FAILED: "同步失败",
    SyncStatus.PENDING: "待同步",
}


class SyncTarget(Enum):
    WECHAT_MINI_PROGRAM = "wechat_mp"
    HTTP_SERVER = "http_server"
    LOCAL_BACKUP = "local_backup"


@dataclass
class SyncConfig:
    sync_enabled: bool = False
    auto_sync_enabled: bool = True
    sync_interval_minutes: int = 60
    
    target: SyncTarget = SyncTarget.WECHAT_MINI_PROGRAM
    
    server_url: str = ""
    api_key: str = ""
    api_secret: str = ""
    
    encryption_enabled: bool = True
    compression_enabled: bool = True
    
    wechat_app_id: str = ""
    wechat_open_id: str = ""
    wechat_union_id: str = ""
    
    user_id: str = ""
    user_token: str = ""
    
    max_retries: int = 3
    retry_delay_seconds: int = 5


@dataclass
class SyncRecord:
    record_id: str = ""
    timestamp: float = 0.0
    sync_status: SyncStatus = SyncStatus.IDLE
    sync_target: SyncTarget = SyncTarget.WECHAT_MINI_PROGRAM
    
    report_type: str = ""
    report_date: str = ""
    
    file_path: str = ""
    file_hash: str = ""
    file_size: int = 0
    
    error_message: str = ""
    retry_count: int = 0
    server_response: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HealthReportData:
    report_date: str = ""
    report_type: str = "daily"
    
    user_id: str = ""
    user_name: str = ""
    
    generated_at: float = 0.0
    
    summary: Dict[str, Any] = field(default_factory=dict)
    statistics: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)
    
    raw_data: Dict[str, Any] = field(default_factory=dict)


class ISyncProvider(ABC):
    @abstractmethod
    def sync(self, report_data: HealthReportData) -> Tuple[bool, str]:
        pass
    
    @abstractmethod
    def validate_config(self) -> bool:
        pass
    
    @abstractmethod
    def get_provider_name(self) -> str:
        pass


class EncryptionUtils:
    @staticmethod
    def generate_hash(data: str) -> str:
        return hashlib.sha256(data.encode('utf-8')).hexdigest()
    
    @staticmethod
    def generate_hmac(data: str, secret: str) -> str:
        return hmac.new(
            secret.encode('utf-8'),
            data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
    
    @staticmethod
    def encode_base64(data: str) -> str:
        return base64.b64encode(data.encode('utf-8')).decode('utf-8')
    
    @staticmethod
    def decode_base64(encoded: str) -> str:
        return base64.b64decode(encoded.encode('utf-8')).decode('utf-8')
    
    @staticmethod
    def simple_encrypt(data: str, key: str) -> str:
        key_bytes = hashlib.sha256(key.encode()).digest()
        data_bytes = data.encode('utf-8')
        
        encrypted = bytearray()
        for i, byte in enumerate(data_bytes):
            key_byte = key_bytes[i % len(key_bytes)]
            encrypted.append(byte ^ key_byte)
        
        return base64.b64encode(bytes(encrypted)).decode('utf-8')
    
    @staticmethod
    def simple_decrypt(encoded: str, key: str) -> str:
        key_bytes = hashlib.sha256(key.encode()).digest()
        encrypted = base64.b64decode(encoded.encode('utf-8'))
        
        decrypted = bytearray()
        for i, byte in enumerate(encrypted):
            key_byte = key_bytes[i % len(key_bytes)]
            decrypted.append(byte ^ key_byte)
        
        return bytes(decrypted).decode('utf-8')


class CloudSyncService:
    def __init__(self, config: Optional[SyncConfig] = None):
        self.config = config or SyncConfig()
        
        self._current_status: SyncStatus = SyncStatus.IDLE
        self._sync_history: List[SyncRecord] = []
        self._pending_syncs: List[SyncRecord] = []
        
        self._sync_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._is_running: bool = False
        
        self._on_sync_start: Optional[Callable[[], None]] = None
        self._on_sync_success: Optional[Callable[[SyncRecord], None]] = None
        self._on_sync_failed: Optional[Callable[[SyncRecord, str], None]] = None
        self._on_status_change: Optional[Callable[[SyncStatus, SyncStatus], None]] = None
        
        self._last_sync_time: float = 0.0
        self._sync_error_count: int = 0
    
    def _get_current_date(self) -> str:
        return datetime.now().strftime("%Y-%m-%d")
    
    def _generate_record_id(self) -> str:
        import uuid
        return str(uuid.uuid4())
    
    def set_on_sync_start(self, callback: Callable[[], None]):
        self._on_sync_start = callback
    
    def set_on_sync_success(self, callback: Callable[[SyncRecord], None]):
        self._on_sync_success = callback
    
    def set_on_sync_failed(self, callback: Callable[[SyncRecord, str], None]):
        self._on_sync_failed = callback
    
    def set_on_status_change(self, callback: Callable[[SyncStatus, SyncStatus], None]):
        self._on_status_change = callback
    
    def _update_status(self, new_status: SyncStatus):
        old_status = self._current_status
        self._current_status = new_status
        
        if self._on_status_change and old_status != new_status:
            self._on_status_change(old_status, new_status)
    
    def prepare_report_data(self, 
                           summary: Dict[str, Any],
                           statistics: Dict[str, Any],
                           events: List[Dict[str, Any]] = None,
                           raw_data: Dict[str, Any] = None,
                           user_id: str = "",
                           user_name: str = "") -> HealthReportData:
        return HealthReportData(
            report_date=self._get_current_date(),
            report_type="daily",
            user_id=user_id or self.config.user_id,
            user_name=user_name,
            generated_at=time.time(),
            summary=summary or {},
            statistics=statistics or {},
            events=events or [],
            raw_data=raw_data or {}
        )
    
    def sync_report(self, report_data: HealthReportData, force: bool = False) -> bool:
        if not self.config.sync_enabled and not force:
            return False
        
        with self._lock:
            if self._current_status == SyncStatus.SYNCING:
                return False
            
            self._update_status(SyncStatus.SYNCING)
        
        if self._on_sync_start:
            self._on_sync_start()
        
        record = SyncRecord(
            record_id=self._generate_record_id(),
            timestamp=time.time(),
            sync_status=SyncStatus.SYNCING,
            sync_target=self.config.target,
            report_type=report_data.report_type,
            report_date=report_data.report_date
        )
        
        success, error_msg = self._perform_sync(report_data, record)
        
        with self._lock:
            if success:
                self._update_status(SyncStatus.SUCCESS)
                record.sync_status = SyncStatus.SUCCESS
                self._last_sync_time = time.time()
                self._sync_error_count = 0
                
                if self._on_sync_success:
                    self._on_sync_success(record)
            else:
                self._update_status(SyncStatus.FAILED)
                record.sync_status = SyncStatus.FAILED
                record.error_message = error_msg
                self._sync_error_count += 1
                
                if self._on_sync_failed:
                    self._on_sync_failed(record, error_msg)
            
            self._sync_history.append(record)
            
            if len(self._sync_history) > 100:
                self._sync_history = self._sync_history[-50:]
        
        return success
    
    def _perform_sync(self, report_data: HealthReportData, record: SyncRecord) -> Tuple[bool, str]:
        if self.config.target == SyncTarget.WECHAT_MINI_PROGRAM:
            return self._sync_to_wechat_mp(report_data, record)
        elif self.config.target == SyncTarget.HTTP_SERVER:
            return self._sync_to_http_server(report_data, record)
        elif self.config.target == SyncTarget.LOCAL_BACKUP:
            return self._sync_to_local_backup(report_data, record)
        else:
            return False, "未支持的同步目标"
    
    def _sync_to_wechat_mp(self, report_data: HealthReportData, record: SyncRecord) -> Tuple[bool, str]:
        if not self.config.wechat_app_id or not self.config.wechat_open_id:
            return False, "微信小程序配置不完整"
        
        try:
            report_json = json.dumps(asdict(report_data), ensure_ascii=False, default=str)
            
            if self.config.encryption_enabled and self.config.api_secret:
                report_json = EncryptionUtils.simple_encrypt(report_json, self.config.api_secret)
            
            payload = {
                "app_id": self.config.wechat_app_id,
                "open_id": self.config.wechat_open_id,
                "union_id": self.config.wechat_union_id,
                "report_data": report_json,
                "report_date": report_data.report_date,
                "timestamp": int(time.time()),
                "encrypted": self.config.encryption_enabled
            }
            
            if self.config.api_key:
                sign_data = f"{self.config.api_key}{payload['timestamp']}{report_data.report_date}"
                payload["signature"] = EncryptionUtils.generate_hmac(sign_data, self.config.api_secret)
            
            record.file_size = len(report_json)
            record.file_hash = EncryptionUtils.generate_hash(report_json)
            record.server_response = {
                "status": "simulated",
                "message": "微信小程序同步框架已就绪，请配置服务器地址后启用实际同步",
                "timestamp": time.time()
            }
            
            if self.config.server_url:
                return self._make_http_request(self.config.server_url, payload, record)
            
            return True, "模拟同步成功（请配置服务器地址以启用实际同步）"
            
        except Exception as e:
            return False, f"微信小程序同步失败: {str(e)}"
    
    def _sync_to_http_server(self, report_data: HealthReportData, record: SyncRecord) -> Tuple[bool, str]:
        if not self.config.server_url:
            return False, "HTTP服务器地址未配置"
        
        try:
            report_json = json.dumps(asdict(report_data), ensure_ascii=False, default=str)
            
            if self.config.encryption_enabled and self.config.api_secret:
                report_json = EncryptionUtils.simple_encrypt(report_json, self.config.api_secret)
            
            payload = {
                "user_id": self.config.user_id,
                "token": self.config.user_token,
                "report_data": report_json,
                "report_date": report_data.report_date,
                "timestamp": int(time.time()),
                "encrypted": self.config.encryption_enabled
            }
            
            if self.config.api_key:
                sign_data = f"{self.config.api_key}{payload['timestamp']}"
                payload["signature"] = EncryptionUtils.generate_hmac(sign_data, self.config.api_secret)
            
            record.file_size = len(report_json)
            record.file_hash = EncryptionUtils.generate_hash(report_json)
            
            return self._make_http_request(self.config.server_url, payload, record)
            
        except Exception as e:
            return False, f"HTTP同步失败: {str(e)}"
    
    def _sync_to_local_backup(self, report_data: HealthReportData, record: SyncRecord) -> Tuple[bool, str]:
        try:
            backup_dir = Path("sync_backups")
            backup_dir.mkdir(exist_ok=True)
            
            date_dir = backup_dir / report_data.report_date
            date_dir.mkdir(exist_ok=True)
            
            file_name = f"report_{int(time.time())}.json"
            file_path = date_dir / file_name
            
            report_json = json.dumps(asdict(report_data), ensure_ascii=False, indent=2, default=str)
            
            if self.config.encryption_enabled and self.config.api_secret:
                report_json = EncryptionUtils.simple_encrypt(report_json, self.config.api_secret)
                file_name = f"report_{int(time.time())}.enc"
                file_path = date_dir / file_name
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(report_json)
            
            record.file_path = str(file_path)
            record.file_size = len(report_json)
            record.file_hash = EncryptionUtils.generate_hash(report_json)
            record.server_response = {
                "status": "success",
                "local_path": str(file_path),
                "timestamp": time.time()
            }
            
            return True, f"本地备份成功: {file_path}"
            
        except Exception as e:
            return False, f"本地备份失败: {str(e)}"
    
    def _make_http_request(self, url: str, payload: Dict[str, Any], record: SyncRecord) -> Tuple[bool, str]:
        try:
            import urllib.request
            import urllib.error
            
            json_data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            
            req = urllib.request.Request(
                url,
                data=json_data,
                headers={
                    'Content-Type': 'application/json',
                    'User-Agent': 'HealthSyncClient/1.0'
                },
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=10) as response:
                response_data = response.read().decode('utf-8')
                try:
                    result = json.loads(response_data)
                except:
                    result = {"raw_response": response_data}
                
                record.server_response = result
                
                if response.status == 200:
                    return True, "HTTP同步成功"
                else:
                    return False, f"HTTP错误: {response.status}"
                    
        except urllib.error.URLError as e:
            return False, f"网络错误: {str(e)}"
        except Exception as e:
            return False, f"请求失败: {str(e)}"
    
    def get_current_status(self) -> SyncStatus:
        return self._current_status
    
    def get_status_name(self) -> str:
        return SYNC_STATUS_NAMES.get(self._current_status, "未知")
    
    def get_sync_history(self, limit: int = 20) -> List[SyncRecord]:
        return self._sync_history[-limit:]
    
    def get_sync_statistics(self) -> Dict[str, Any]:
        success_count = sum(1 for r in self._sync_history if r.sync_status == SyncStatus.SUCCESS)
        failed_count = sum(1 for r in self._sync_history if r.sync_status == SyncStatus.FAILED)
        total_count = len(self._sync_history)
        
        return {
            "total_syncs": total_count,
            "success_count": success_count,
            "failed_count": failed_count,
            "success_rate": success_count / total_count if total_count > 0 else 0.0,
            "last_sync_time": self._last_sync_time,
            "current_status": self._current_status.value,
            "error_count": self._sync_error_count,
            "sync_enabled": self.config.sync_enabled,
            "auto_sync_enabled": self.config.auto_sync_enabled
        }
    
    def validate_config(self) -> Tuple[bool, List[str]]:
        errors: List[str] = []
        
        if not self.config.sync_enabled:
            return True, ["同步功能未启用"]
        
        if self.config.target == SyncTarget.WECHAT_MINI_PROGRAM:
            if not self.config.wechat_app_id:
                errors.append("微信小程序 AppID 未配置")
            if not self.config.wechat_open_id:
                errors.append("微信 OpenID 未配置")
        
        if self.config.target == SyncTarget.HTTP_SERVER:
            if not self.config.server_url:
                errors.append("HTTP 服务器地址未配置")
        
        if self.config.encryption_enabled and not self.config.api_secret:
            errors.append("加密已启用但 API 密钥未配置")
        
        return len(errors) == 0, errors
    
    def update_config(self, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
    
    def reset(self):
        with self._lock:
            self._current_status = SyncStatus.IDLE
            self._last_sync_time = 0.0
            self._sync_error_count = 0
