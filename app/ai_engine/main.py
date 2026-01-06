# ============================================
# AIEngine – PRODUCTION STABLE (Reolink SAFE)
# ============================================

import os
import sys
import time
import threading
import traceback
import atexit
import subprocess
import numpy as np
import urllib.parse
import warnings
import platform
from datetime import datetime

# ===============================
# Silence logs
# ===============================
warnings.filterwarnings("ignore")

os.environ["OPENCV_LOG_LEVEL"] = "SILENT"
os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "-8"

if platform.system() == "Windows":
    sys.stderr = open("NUL", "w")
else:
    sys.stderr = open("/dev/null", "w")

# ===============================
# IMPORT AI MODULES
# ===============================
from .detector import TRTDetector
from .face_recognizer import FaceRecognizer
from .rules_engine import RulesEngine
from .redis_queue import emit_event

# ===============================
# SHARED DETECTOR (Singleton)
# ===============================
_shared_detector = None
_detector_lock = threading.Lock()

def get_shared_detector():
    global _shared_detector
    if _shared_detector is None:
        with _detector_lock:
            if _shared_detector is None:
                print("[AIEngine] 🚀 Loading TensorRT detector...")
                _shared_detector = TRTDetector()
                print("[AIEngine] ✅ Detector ready")
    return _shared_detector

@atexit.register
def cleanup_detector():
    global _shared_detector
    if _shared_detector:
        _shared_detector.cleanup()

# ===============================
# FFmpegCamera – STABLE VERSION
# ===============================
class FFmpegCamera:
    def __init__(self, rtsp_url, width=640, height=480):
        self.rtsp_url = self._encode_url(rtsp_url)
        self.width = width
        self.height = height

        self.process = None
        self.frame = None
        self.lock = threading.Lock()
        self.running = True
        self.last_frame_time = time.time()

        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

        print(f"[FFmpegCamera] 📹 {rtsp_url.split('@')[1]}")

    def _encode_url(self, url):
        p = urllib.parse.urlparse(url)
        if p.username and p.password:
            user = urllib.parse.quote(p.username, safe="")
            pwd = urllib.parse.quote(p.password, safe="")
            netloc = f"{user}:{pwd}@{p.hostname}"
            if p.port:
                netloc += f":{p.port}"
            return urllib.parse.urlunparse(
                (p.scheme, netloc, p.path, "", "", "")
            )
        return url

    def _cmd(self):
        return [
            "ffmpeg",
            "-loglevel", "error",

            "-rtsp_transport", "tcp",
            "-fflags", "nobuffer",
            "-flags", "low_delay",
            "-max_delay", "500000",
            "-rw_timeout", "5000000",

            "-i", self.rtsp_url,

            "-an",
            "-pix_fmt", "bgr24",
            "-vf", f"scale={self.width}:{self.height}",
            "-r", "10",

            "-f", "rawvideo",
            "pipe:1"
        ]

    def _start(self):
        return subprocess.Popen(
            self._cmd(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=10**8
        )

    def _reader(self):
        frame_size = self.width * self.height * 3
        buffer = b""

        while self.running:
            if self.process is None or self.process.poll() is not None:
                try:
                    self.process = self._start()
                    buffer = b""
                except Exception:
                    time.sleep(2)
                    continue

            try:
                chunk = self.process.stdout.read(4096)
                if not chunk:
                    time.sleep(0.01)
                    continue

                buffer += chunk

                while len(buffer) >= frame_size:
                    raw = buffer[:frame_size]
                    buffer = buffer[frame_size:]

                    frame = np.frombuffer(raw, np.uint8).reshape(
                        (self.height, self.width, 3)
                    )

                    with self.lock:
                        self.frame = frame
                        self.last_frame_time = time.time()

            except Exception:
                if self.process:
                    self.process.kill()
                self.process = None
                time.sleep(1)

    def read(self):
        with self.lock:
            if self.frame is not None:
                return True, self.frame.copy()
        return False, None

    def is_alive(self):
        return (time.time() - self.last_frame_time) < 5

    def release(self):
        self.running = False
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=1)

# ===============================
# AIEngine – PER CAMERA
# ===============================
class AIEngine(threading.Thread):
    def __init__(self, rtsp_url, camera_id):
        super().__init__(daemon=True)
        self.camera_id = camera_id
        self.running = True

        self.detector = get_shared_detector()
        self.face_recognizer = FaceRecognizer()
        self.rules_engine = RulesEngine()
        self.camera = FFmpegCamera(rtsp_url)

        self.track_seq = 0
        self.frame_count = 0
        self.last_log = time.time()

        print(f"[AIEngine] ✅ Started {camera_id}")

    def run(self):
        time.sleep(2)

        while self.running:
            ret, frame = self.camera.read()
            if not ret:
                time.sleep(0.01)
                continue

            self.frame_count += 1
            h, w, _ = frame.shape

            persons, phones = self.detector.infer(frame)

            for (x1, y1, x2, y2) in persons:
                self.track_seq += 1
                if self.track_seq > 1_000_000:
                    self.track_seq = 0

                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(w, x2), min(h, y2)
                if x2 <= x1 or y2 <= y1:
                    continue

                face = frame[y1:y2, x1:x2]
                person = self.face_recognizer.identify(face) or "unknown"

                phone = any(
                    px1 < x2 and px2 > x1 and py1 < y2 and py2 > y1
                    for px1, py1, px2, py2 in phones
                )

                event = self.rules_engine.update(
                    tid=f"{self.camera_id}_{self.track_seq}",
                    person=person,
                    phone=phone
                )

                if event:
                    emit_event({
                        "camera": self.camera_id,
                        "person": person,
                        **event
                    })

            for e in self.rules_engine.cleanup():
                emit_event({"camera": self.camera_id, **e})

            self._stats()
            time.sleep(0.005)

        self.camera.release()

    def _stats(self):
        now = time.time()
        if now - self.last_log > 30:
            fps = self.frame_count / 30
            print(
                f"[STATS] {self.camera_id} | "
                f"FPS={fps:.1f} | "
                f"Alive={self.camera.is_alive()} | "
                f"Tracks={len(self.rules_engine.active)}"
            )
            self.frame_count = 0
            self.last_log = now

    def stop(self):
        self.running = False

# ===============================
# MULTI CAMERA STARTER
# ===============================
def start_all_cameras(rtsp_urls):
    engines = []
    for i, url in enumerate(rtsp_urls, 1):
        e = AIEngine(url, f"cam{i}")
        e.start()
        engines.append(e)
        time.sleep(2)  # stagger start
    return engines
