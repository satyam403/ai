"""
VIDEO API MODULE (IMPORT-ONLY)
- CUDA + TensorRT
- Motion-gated AI
- Ultra-low latency MJPEG
- RTSP restream (MediaMTX)
NO app.run(), NO port
"""

import cv2
import time
import threading
import numpy as np
from flask import Flask, Response, jsonify
from flask_cors import CORS
from collections import defaultdict

# ================== CONFIG ==================

CAMERAS = {
    1: "rtsp://user:pass@192.168.1.58:554/h264Preview_01_main",
}

FRAME_W, FRAME_H = 640, 360
FPS = 25
MOTION_AREA = 5000
JPEG_QUALITY = 75

MEDIA_MTX_RTSP = "rtsp://localhost:8554"  # MediaMTX already running

# ================== APP ==================

video_app = Flask(__name__)
CORS(video_app)

frames = {}
locks = defaultdict(threading.Lock)
camera_status = {}

# ================== TENSORRT (SAFE STUB – PLUG YOUR ENGINE) ==================

class TRTDetector:
    def __init__(self, engine_path="models/yolov5s.trt"):
        self.engine_path = engine_path
        # assume engine already loaded elsewhere if needed

    def detect(self, frame):
        # return [(x,y,w,h), ...] when integrated
        return []

DETECTOR = TRTDetector()

# ================== MOTION ==================

def motion_detect(prev_gray, gray):
    if prev_gray is None:
        return False
    diff = cv2.absdiff(prev_gray, gray)
    _, th = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)
    return cv2.countNonZero(th) > MOTION_AREA

# ================== CAMERA WORKER ==================

def camera_worker(cam_id, rtsp_url):
    cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    prev_gray = None

    while True:
        ret, frame = cap.read()
        if not ret:
            camera_status[cam_id] = "reconnecting"
            cap.release()
            time.sleep(1)
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            continue

        frame = cv2.resize(frame, (FRAME_W, FRAME_H))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        if motion_detect(prev_gray, gray):
            boxes = DETECTOR.detect(frame)
            for (x, y, w, h) in boxes:
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)

        prev_gray = gray

        cv2.putText(frame, "LIVE", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)

        with locks[cam_id]:
            frames[cam_id] = frame

        camera_status[cam_id] = "active"

# ================== MJPEG STREAM ==================

def mjpeg_stream(cam_id):
    while True:
        with locks[cam_id]:
            frame = frames.get(cam_id)

        if frame is None:
            time.sleep(0.01)
            continue

        ok, buf = cv2.imencode(
            ".jpg", frame,
            [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
        )
        if not ok:
            continue

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n" +
            buf.tobytes() + b"\r\n"
        )
        time.sleep(1 / FPS)

# ================== RTSP RESTREAM (MediaMTX) ==================

def restream_to_mediatx(cam_id):
    out = cv2.VideoWriter(
        f"{MEDIA_MTX_RTSP}/camera{cam_id}",
        cv2.VideoWriter_fourcc(*"H264"),
        FPS,
        (FRAME_W, FRAME_H),
    )
    while True:
        with locks[cam_id]:
            frame = frames.get(cam_id)
        if frame is not None:
            out.write(frame)
        time.sleep(0.01)

# ================== API ROUTES ==================

@video_app.route("/api/v1/cameras/<int:cam_id>/live")
def live(cam_id):
    return Response(
        mjpeg_stream(cam_id),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )

@video_app.route("/api/v1/cameras/status")
def status():
    return jsonify(camera_status)

# ================== BOOT (CALL FROM MAIN) ==================

def start_video_backend():
    for cam_id, url in CAMERAS.items():
        threading.Thread(
            target=camera_worker,
            args=(cam_id, url),
            daemon=True
        ).start()

        threading.Thread(
            target=restream_to_mediatx,
            args=(cam_id,),
            daemon=True
        ).start()

# EXPORTS
__all__ = ["video_app", "start_video_backend"]
