import subprocess
import numpy as np
import urllib.parse
import threading
import time
import signal


class FFmpegCamera:
    def __init__(self, rtsp_url, width=640, height=360, fps=8):
        self.rtsp_url = self._encode_url(rtsp_url)
        self.width = width
        self.height = height
        self.fps = fps

        self.process = None
        self.frame = None
        self.lock = threading.Lock()
        self.running = True
        self.frame_count = 0

        self.frame_size = self.width * self.height * 3

        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

        print(f"[FFmpegCamera] 📹 Started: {self.rtsp_url}")

    # -----------------------------------------------------

    def _encode_url(self, url):
        parsed = urllib.parse.urlparse(url)
        if parsed.username and parsed.password:
            user = urllib.parse.quote(parsed.username, safe="")
            pwd = urllib.parse.quote(parsed.password, safe="")
            netloc = f"{user}:{pwd}@{parsed.hostname}"
            if parsed.port:
                netloc += f":{parsed.port}"
            return urllib.parse.urlunparse(
                (parsed.scheme, netloc, parsed.path, "", "", "")
            )
        return url

    # -----------------------------------------------------

    def _build_cmd(self):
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
            "-r", str(self.fps),

            "-f", "rawvideo",
            "pipe:1",
        ]

    # -----------------------------------------------------

    def _start_ffmpeg(self):
        try:
            return subprocess.Popen(
                self._build_cmd(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=10**7,
                preexec_fn=lambda: signal.signal(signal.SIGPIPE, signal.SIG_DFL),
            )
        except Exception as e:
            print(f"[FFmpegCamera ERROR] FFmpeg start failed: {e}")
            return None

    # -----------------------------------------------------

    def _reader(self):
        retry_delay = 1

        while self.running:
            if self.process is None:
                self.process = self._start_ffmpeg()
                if self.process is None:
                    time.sleep(2)
                    continue

            try:
                raw = self.process.stdout.read(self.frame_size)

                # tolerate jitter / partial frames
                if not raw or len(raw) < self.frame_size:
                    time.sleep(0.01)
                    continue

                frame = np.frombuffer(raw, np.uint8).reshape(
                    (self.height, self.width, 3)
                )

                with self.lock:
                    self.frame = frame
                    self.frame_count += 1

                retry_delay = 1  # reset on success

            except Exception:
                self._restart_ffmpeg(retry_delay)
                retry_delay = min(retry_delay * 2, 5)

    # -----------------------------------------------------

    def _restart_ffmpeg(self, delay):
        if self.process:
            try:
                self.process.kill()
            except Exception:
                pass
            self.process = None

        time.sleep(delay)

    # -----------------------------------------------------

    def read(self):
        with self.lock:
            if self.frame is not None:
                return True, self.frame.copy()
        return False, None

    # -----------------------------------------------------

    def release(self):
        self.running = False
        if self.process:
            try:
                self.process.kill()
            except Exception:
                pass
        self.thread.join(timeout=2)

        print("[FFmpegCamera] 🛑 Released")
