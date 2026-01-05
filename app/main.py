from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import logging
import sys
import threading

from .config.settings import settings
from .config.database import db
from .services.mqtt_service import mqtt_service
from .services.frigate_service import frigate_service
from .services.deepstack_service import deepstack_service
from .api import api_router
from .core.logging import setup_logging
from app.api.endpoints.video_api import start_video_backend

sys.stdout.reconfigure(encoding="utf-8")

setup_logging()
logger = logging.getLogger(__name__)

# ------------------------------------------------
# 1️⃣ APP CREATE — SABSE PEHLE
# ------------------------------------------------
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
)

# ------------------------------------------------
# 2️⃣ STATIC FILES (AB APP EXIST KARTA HAI)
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
# 4️⃣ AI ENGINE THREAD
# ------------------------------------------------
def start_ai_engine_thread(rtsp_url, camera_id):
    from app.ai_engine.main import AIEngine
    engine = AIEngine(rtsp_url, camera_id)
    engine.start()

# ------------------------------------------------
# 5️⃣ STARTUP EVENT (YAHI VIDEO START HOGA)
# ------------------------------------------------
@app.on_event("startup")
async def startup():
    logger.info("Starting AI Office Monitoring System...")

    await db.connect_db()
    mqtt_service.connect()
    await frigate_service.init_session()
    await deepstack_service.init_session()

    # 🎥 VIDEO BACKEND
    start_video_backend()

    cameras = [
        {'id': 'camera_1', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_01_main'},
        {'id': 'camera_2', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_02_main'},
        {'id': 'camera_3', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_03_main'},
        {'id': 'camera_4', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_04_main'},
        {'id': 'camera_5', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_05_main'},
        {'id': 'camera_6', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_06_main'},
        {'id': 'camera_7', 'rtsp_url': 'rtsp://gopi:Gopi%232121@192.168.1.58:554/h264Preview_07_main'},
    ]

    for cam in cameras:
        threading.Thread(
            target=start_ai_engine_thread,
            args=(cam['rtsp_url'], cam['id']),
            daemon=True
        ).start()

    logger.info("All services started")

# ------------------------------------------------
# 6️⃣ SHUTDOWN
# ------------------------------------------------
@app.on_event("shutdown")
async def shutdown():
    logger.info("Shutting down...")
    await db.close_db()
    mqtt_service.disconnect()
    await frigate_service.close_session()
    await deepstack_service.close_session()

# ------------------------------------------------
# 7️⃣ ROUTERS
# ------------------------------------------------
app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# ------------------------------------------------
# 8️⃣ HEALTH
# ------------------------------------------------
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "services": {
            "mongodb": db.client is not None,
            "mqtt": mqtt_service.is_connected
        }
    }

@app.get("/")
async def root():
    return {
        "message": "AI Office Monitoring System API",
        "version": settings.APP_VERSION,
        "docs": "/docs"
    }

# ------------------------------------------------
# 9️⃣ RUN
# ------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
