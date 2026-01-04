import cv2
import time
import threading
from redis import Redis

from detector import TRTDetector
from bytetrack import ByteTracker
from face_recognizer import FaceRecognizer
from rules_engine import RulesEngine
from redis_queue import emit_event   # 🔥 AI → Redis → Backend

# ======================================================
# ⚙️ CONFIG
# ======================================================

PERSON_CONF_THRESHOLD = 0.45
PHONE_CONF_THRESHOLD  = 0.40

ENTRY_CONFIRM_TIME = 2.0
EXIT_TIMEOUT       = 8.0
PHONE_MIN_DURATION = 2.0

TRACK_IOU_THRESHOLD = 0.3
TRACK_MAX_AGE       = 30

FACE_CHECK_INTERVAL_FRAMES = 15

FRAME_SLEEP = 0.003
FRAME_SIZE = (640, 360)

# ======================================================
# 🎥 CAMERAS
# ======================================================

CAMERAS = [
    {"id": "CAM-01", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_01_main"},
    {"id": "CAM-02", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_02_main"},
    {"id": "CAM-03", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_03_main"},
    {"id": "CAM-04", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_04_main"},
    {"id": "CAM-05", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_05_main"},
    {"id": "CAM-06", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_06_main"},
    {"id": "CAM-07", "url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_07_main"},
]

# ======================================================
# 🔥 GLOBAL INIT (ONCE)
# ======================================================

detector = TRTDetector("yolov8m.onnx")
face_recognizer = FaceRecognizer()
rules_engine = RulesEngine(exit_timeout=EXIT_TIMEOUT)

redis = Redis(host="localhost", port=6379, decode_responses=True)

# ======================================================
# 🧠 UTILS
# ======================================================

def phone_inside_person(phone_box, person_box):
    px1, py1, px2, py2 = person_box
    x1, y1, x2, y2 = phone_box
    return x1 > px1 and y1 > py1 and x2 < px2 and y2 < py2

# ======================================================
# 🎥 CAMERA WORKER
# ======================================================

def camera_worker(cam):
    cap = cv2.VideoCapture(cam["url"], cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    tracker = ByteTracker(
        iou=TRACK_IOU_THRESHOLD,
        max_age=TRACK_MAX_AGE
    )

    # 🔁 reset redis counters
    redis.hset(f"cam:{cam['id']}", mapping={"inside": 0, "phone": 0})

    track_to_person = {}
    track_first_seen = {}
    phone_timers = {}

    frame_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(1)
            continue

        frame = cv2.resize(frame, FRAME_SIZE)
        frame_count += 1
        now = time.time()

        persons, phones = detector.infer(frame)
        tracks = tracker.update(persons)

        for track_id, bbox in tracks:
            x1, y1, x2, y2 = bbox

            # ---------------- ENTRY CONFIRM ----------------
            if track_id not in track_first_seen:
                track_first_seen[track_id] = now
                continue

            if now - track_first_seen[track_id] < ENTRY_CONFIRM_TIME:
                continue

            # ---------------- FACE RECOGNITION ----------------
            if (
                track_id not in track_to_person
                and frame_count % FACE_CHECK_INTERVAL_FRAMES == 0
            ):
                crop = frame[y1:y2, x1:x2]
                pid, confidence = face_recognizer.identify(crop)

                # 🔥 FACE EVENT (KNOWN / UNKNOWN)
                emit_event({
                    "type": "face",
                    "employee_id": pid,
                    "confidence": confidence,
                    "camera_id": cam["id"]
                })

                if pid:
                    track_to_person[track_id] = pid

                    # 🔥 ENTRY REDIS + EVENT
                    redis.hincrby(f"cam:{cam['id']}", "inside", 1)

                    emit_event({
                        "type": "attendance_entry",
                        "employee_id": pid,
                        "camera_id": cam["id"]
                    })

            # ---------------- PHONE DETECTION ----------------
            phone_detected = any(
                phone_inside_person(p, bbox) for p in phones
            )

            if phone_detected:
                if track_id not in phone_timers:
                    phone_timers[track_id] = now
                elif now - phone_timers[track_id] >= PHONE_MIN_DURATION:
                    redis.hincrby(f"cam:{cam['id']}", "phone", 1)

                    emit_event({
                        "type": "phone_usage",
                        "employee_id": track_to_person.get(track_id),
                        "camera_id": cam["id"]
                    })

                    phone_timers[track_id] = now + 999
            else:
                phone_timers.pop(track_id, None)

        # ---------------- EXIT CLEANUP ----------------
        for evt in rules_engine.cleanup():
            pid = evt.get("person")

            redis.hincrby(f"cam:{cam['id']}", "inside", -1)

            emit_event({
                "type": "attendance_exit",
                "employee_id": pid,
                "camera_id": cam["id"],
                "duration": evt.get("duration", 0)
            })

        time.sleep(FRAME_SLEEP)

# ======================================================
# 🚀 START AI ENGINE
# ======================================================

def start_office_ai_monitor(cameras=CAMERAS):
    print("🚀 Office AI Engine started (FULL REALTIME MODE)")

    for cam in cameras:
        t = threading.Thread(
            target=camera_worker,
            args=(cam,),
            daemon=True
        )
        t.start()
        time.sleep(0.3)

    return True
