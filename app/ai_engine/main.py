import cv2
import time
import threading
import traceback

from .detector import TRTDetector
from .face_recognizer import FaceRecognizer
from .rules_engine import RulesEngine
from .redis_queue import emit_event


class AIEngine(threading.Thread):
    """
    One AIEngine instance = One Camera
    Thread based (safe for 16 cameras)
    """

    def __init__(self, rtsp_url: str, camera_id: str):
        super().__init__(daemon=True)

        self.rtsp_url = rtsp_url
        self.camera_id = camera_id

        # -------------------------------
        # AI MODULES (LOAD ONCE)
        # -------------------------------
        self.detector = TRTDetector()   # ✅ path handled inside detector
        self.face_recognizer = FaceRecognizer()
        self.rules_engine = RulesEngine()

        # -------------------------------
        # VIDEO
        # -------------------------------
        self.cap = None
        self.running = True
        self.reconnect_delay = 1

        # track-id counter (stable)
        self.track_seq = 0

    # -------------------------------------------------
    # CAMERA CONNECT
    # -------------------------------------------------
    def _connect_camera(self):
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass

        self.cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    # -------------------------------------------------
    # MAIN LOOP
    # -------------------------------------------------
    def run(self):
        print(f"[AIEngine] 🚀 Starting camera {self.camera_id}")
        self._connect_camera()

        while self.running:
            try:
                ret, frame = self.cap.read()

                if not ret or frame is None:
                    print(f"[AIEngine] ⚠️ Reconnecting {self.camera_id}")
                    time.sleep(self.reconnect_delay)
                    self._connect_camera()
                    continue

                # -------------------------------
                # YOLO DETECTION
                # -------------------------------
                persons, phones = self.detector.infer(frame)

                h, w, _ = frame.shape

                # -------------------------------
                # PROCESS EACH PERSON
                # -------------------------------
                for box in persons:
                    self.track_seq += 1
                    tid = f"{self.camera_id}_{self.track_seq}"

                    x1, y1, x2, y2 = box
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(w, x2), min(h, y2)

                    if x2 <= x1 or y2 <= y1:
                        continue  # ❌ invalid crop

                    face_crop = frame[y1:y2, x1:x2]
                    if face_crop.size == 0:
                        continue

                    person_id = self.face_recognizer.identify(face_crop)
                    if not person_id:
                        person_id = "unknown"

                    # 🔥 phone overlap check (proper)
                    phone_present = False
                    for px1, py1, px2, py2 in phones:
                        if px1 < x2 and px2 > x1 and py1 < y2 and py2 > y1:
                            phone_present = True
                            break

                    event = self.rules_engine.update(
                        tid=tid,
                        person=person_id,
                        phone=phone_present,
                    )

                    if event:
                        emit_event({
                            "camera": self.camera_id,
                            "person": person_id,
                            **event
                        })

                # -------------------------------
                # CLEANUP EXIT EVENTS
                # -------------------------------
                exits = self.rules_engine.cleanup()
                for e in exits:
                    emit_event({
                        "camera": self.camera_id,
                        **e
                    })

            except Exception:
                print(f"[AIEngine ERROR] {self.camera_id}")
                traceback.print_exc()
                time.sleep(0.5)

        # -------------------------------------------------
        # SHUTDOWN
        # -------------------------------------------------
        try:
            self.cap.release()
        except Exception:
            pass

        print(f"[AIEngine] 🛑 Stopped camera {self.camera_id}")

    # -------------------------------------------------
    # STOP ENGINE
    # -------------------------------------------------
    def stop(self):
        self.running = False
