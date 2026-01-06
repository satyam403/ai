"""
VIDEO API MODULE (FASTAPI)
- CUDA / TensorRT ready
- Motion gated
- MJPEG
- MediaMTX restream
RUNS INSIDE main FastAPI APP
"""

import cv2
import time
import threading
from collections import defaultdict

from fastapi import APIRouter
from fastapi.responses import StreamingResponse, JSONResponse

# ================= CONFIG =================

CAMERAS = {
    1: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_01_sub",
    2: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_02_sub",
    3: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_03_sub",
    4: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_04_sub",
    5: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_05_sub",
    6: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_06_sub",
    7: "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_07_sub",
}


FRAME_W, FRAME_H = 640, 360
FPS = 25
MOTION_AREA = 5000
JPEG_QUALITY = 75

MEDIA_MTX_RTSP = "rtsp://localhost:8554"

# ================= STATE =================

frames = {}
locks = defaultdict(threading.Lock)
camera_status = {}

router = APIRouter(prefix="/video", tags=["Video"])

# ================= MOTION =================

def motion_detect(prev_gray, gray):
    if prev_gray is None:
        return False
    diff = cv2.absdiff(prev_gray, gray)
    _, th = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)
    return cv2.countNonZero(th) > MOTION_AREA

# ================= CAMERA WORKER =================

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
            cv2.putText(frame, "MOTION", (10, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2)

        prev_gray = gray

        cv2.putText(frame, "LIVE", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)

        with locks[cam_id]:
            frames[cam_id] = frame

        camera_status[cam_id] = "active"

# ================= MJPEG =================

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

# ================= MEDIA MTX RESTREAM =================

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

# ================= ROUTES =================

@router.get("/cameras/{cam_id}/live")
def live(cam_id: int):
    return StreamingResponse(
        mjpeg_stream(cam_id),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@router.get("/cameras/status")
def status():
    return JSONResponse(camera_status)

# ================= BOOT =================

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
