import threading
from typing import Optional, Callable, Any, Tuple
from queue import Queue


class VideoCaptureService:
    def __init__(self, 
                 camera_index: int = 0,
                 width: int = 1280,
                 height: int = 720,
                 fps: int = 30):
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.fps = fps
        
        self._cap: Optional[Any] = None
        self._is_running = False
        self._is_paused = False
        self._lock = threading.Lock()
        
        self.frame_available: Optional[Callable[[Any], None]] = None
        self.error_occurred: Optional[Callable[[str], None]] = None
        
        self._capture_thread: Optional[threading.Thread] = None
        self._frame_queue: Queue = Queue(maxsize=1)
    
    def _get_cv2(self) -> Any:
        import cv2
        return cv2
    
    def start(self) -> bool:
        with self._lock:
            if self._is_running:
                return True
            
            cv2 = self._get_cv2()
            self._cap = cv2.VideoCapture(self.camera_index)
            
            if not self._cap.isOpened():
                if self.error_occurred:
                    self.error_occurred(f"无法打开摄像头 (索引: {self.camera_index})")
                return False
            
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self._cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            actual_width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            actual_fps = int(self._cap.get(cv2.CAP_PROP_FPS))
            
            self.width = actual_width
            self.height = actual_height
            self.fps = actual_fps
            
            self._is_running = True
            self._is_paused = False
            
            self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
            self._capture_thread.start()
            
            return True
    
    def _capture_loop(self):
        cv2 = self._get_cv2()
        frame_delay = 1.0 / self.fps if self.fps > 0 else 0.033
        
        while self._is_running:
            if self._is_paused:
                import time
                time.sleep(0.1)
                continue
            
            if not self._cap or not self._cap.isOpened():
                import time
                time.sleep(0.5)
                self._reconnect_camera()
                continue
            
            ret, frame = self._cap.read()
            
            if not ret:
                if self.error_occurred:
                    self.error_occurred("读取帧失败")
                import time
                time.sleep(0.1)
                continue
            
            frame = cv2.flip(frame, 1)
            
            try:
                self._frame_queue.get_nowait()
            except:
                pass
            self._frame_queue.put(frame)
            
            if self.frame_available:
                self.frame_available(frame.copy())
            
            import time
            time.sleep(frame_delay)
    
    def _reconnect_camera(self) -> bool:
        cv2 = self._get_cv2()
        
        if self._cap:
            self._cap.release()
            self._cap = None
        
        import time
        time.sleep(0.5)
        
        self._cap = cv2.VideoCapture(self.camera_index)
        
        if self._cap.isOpened():
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            return True
        return False
    
    def get_latest_frame(self) -> Tuple[bool, Any]:
        try:
            frame = self._frame_queue.get(timeout=0.05)
            return (True, frame)
        except:
            return (False, None)
    
    def pause(self):
        self._is_paused = True
    
    def resume(self):
        self._is_paused = False
    
    def stop(self):
        with self._lock:
            self._is_running = False
            self._is_paused = False
            
            if self._cap:
                self._cap.release()
                self._cap = None
            
            while not self._frame_queue.empty():
                try:
                    self._frame_queue.get_nowait()
                except:
                    pass
    
    def is_running(self) -> bool:
        return self._is_running and not self._is_paused
    
    def is_opened(self) -> bool:
        return self._cap is not None and self._cap.isOpened()
    
    def get_resolution(self) -> Tuple[int, int]:
        return (self.width, self.height)
    
    def get_fps(self) -> int:
        return self.fps
    
    def switch_camera(self, camera_index: int) -> bool:
        was_running = self._is_running
        
        if was_running:
            self.stop()
        
        self.camera_index = camera_index
        
        if was_running:
            return self.start()
        
        return True
