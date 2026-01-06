# ================================================
# app/main.py (Modified for Sequential Camera Startup)
# ================================================

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import logging
import sys
import threading
import time
import os

# ============================================
# SUPPRESS FFMPEG / OPENCV WARNINGS
# ============================================
os.environ['OPENCV_LOG_LEVEL'] = 'ERROR'
os.environ['OPENCV_VIDEOIO_DEBUG'] = '0'

from .config.settings import settings
from .config.database import db
from .api import api_router
from .core.logging import setup_logging
from app.api.endpoints.video_api import start_video_backend

sys.stdout.reconfigure(encoding="utf-8")
logging.basicConfig(stream=sys.stdout, encoding='utf-8')
setup_logging()
logger = logging.getLogger(__name__)

# Global camera engines dict
camera_engines = {}

# ------------------------------------------------
# 1️⃣ APP CREATE
# ------------------------------------------------
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
)

# ------------------------------------------------
# 2️⃣ STATIC FILES
# ------------------------------------------------
app.mount(
    "/streams",
    StaticFiles(directory="app/streams"),
    name="streams"
)

# ------------------------------------------------
# 3️⃣ MIDDLEWARE
# ------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------
# 4️⃣ AI ENGINE START FUNCTION WITH RETRY
# ------------------------------------------------
def start_ai_engine_thread(rtsp_url, camera_id, retries=2):
    """Start AI engine with retry mechanism"""
    from app.ai_engine.main import AIEngine
    for attempt in range(1, retries + 1):
        try:
            logger.info(f"[AIEngine] Initializing {camera_id} (Attempt {attempt})")
            engine = AIEngine(rtsp_url, camera_id)
            camera_engines[camera_id] = engine  # Store reference
            engine.start()
            logger.info(f"[AIEngine] Started {camera_id}")
            return
        except Exception as e:
            logger.error(f"[AIEngine] Failed to start {camera_id} on attempt {attempt}: {e}")
            time.sleep(2)  # wait before retry
    logger.error(f"[AIEngine] Could not start {camera_id} after {retries} attempts")

# ------------------------------------------------
# 5️⃣ STARTUP EVENT
# ------------------------------------------------
@app.on_event("startup")
async def startup():
    logger.info("="*50)
    logger.info("AI Office Monitoring System Starting...")
    logger.info("="*50)

    # Connect to services
    try:
        await db.connect_db()
        logger.info("[OK] MongoDB connected")
    except Exception as e:
        logger.error(f"[FAIL] MongoDB: {e}")

    # VIDEO BACKEND
    try:
        start_video_backend()
        logger.info("[OK] Video backend started")
    except Exception as e:
        logger.error(f"[FAIL] Video backend: {e}")

    # ------------------------------------------------
    # CAMERA CONFIGURATION (URL-encoded passwords)
    # ------------------------------------------------
    cameras = [
    {"id": "cam1", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_01_sub"},
    {"id": "cam2", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_02_sub"},
    {"id": "cam3", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_03_sub"},
    {"id": "cam4", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_04_sub"},
    {"id": "cam5", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_05_sub"},
    {"id": "cam6", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_06_sub"},
    {"id": "cam7", "rtsp_url": "rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_07_sub"},
]

    # ------------------------------------------------
    # START CAMERAS SEQUENTIALLY WITH THREADS
    # ------------------------------------------------
    logger.info("="*50)
    logger.info(f"Starting {len(cameras)} Camera Engines Sequentially...")
    logger.info("="*50)
    
    for i, cam in enumerate(cameras):
        try:
            # Sequential start with staggered delay
            t = threading.Thread(
                target=lambda cam=cam, idx=i: (time.sleep(idx * 2), start_ai_engine_thread(cam['rtsp_url'], cam['id'])),
                daemon=True,
                name=f"AIEngine-{cam['id']}"
            )
            t.start()
            logger.info(f"[{i+1}/{len(cameras)}] Launched {cam['id']}")
        except Exception as e:
            logger.error(f"Failed to start {cam['id']}: {e}")

    logger.info("="*50)
    logger.info("All services started successfully!")
    logger.info("System ready for monitoring...")
    logger.info("="*50)

# ------------------------------------------------
# 6️⃣ SHUTDOWN EVENT
# ------------------------------------------------
@app.on_event("shutdown")
async def shutdown():
    logger.info("Shutting down AI Office Monitoring System...")

    # Stop all camera engines
    logger.info("Stopping camera engines...")
    for camera_id, engine in camera_engines.items():
        try:
            logger.info(f"Stopping {camera_id}...")
            engine.stop()
        except Exception as e:
            logger.error(f"Error stopping {camera_id}: {e}")

    # Close services
    try:
        await db.close_db()
        logger.info("MongoDB closed")
    except Exception as e:
        logger.error(f"Error closing MongoDB: {e}")

    logger.info("Shutdown complete")

# ------------------------------------------------
# 7️⃣ ROUTERS
# ------------------------------------------------
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# ------------------------------------------------
# 8️⃣ HEALTH CHECK
# ------------------------------------------------
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "services": {
            "mongodb": db.client is not None,
            "camera_engines": len(camera_engines)
        },
        "cameras": {
            cam_id: "running" for cam_id in camera_engines.keys()
        }
    }

@app.get("/")
async def root():
    return {
        "message": "AI Office Monitoring System API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "active_cameras": len(camera_engines)
    }

@app.get("/cameras/status")
async def camera_status():
    """Get status of all cameras"""
    status = {}
    for cam_id, engine in camera_engines.items():
        status[cam_id] = {
            "running": engine.running,
            "last_frame_time": getattr(engine, "last_frame_time", None),
            "track_seq": getattr(engine, "track_seq", None)
        }
    return status

# ------------------------------------------------
# 🔟 RUN WITH UVICORN
# ------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
