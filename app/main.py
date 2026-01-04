from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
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
from fastapi.middleware.wsgi import WSGIMiddleware
from app.endpoints.video_api import video_app, start_video_backend
sys.stdout.reconfigure(encoding="utf-8")





setup_logging()
logger = logging.getLogger(__name__)

def start_ai_engine_thread(rtsp_url, camera_id):
    """Separate thread mein AI engine chalaao"""
    from ai_engine.main import AIEngine
    engine = AIEngine(rtsp_url, camera_id)
    engine.start()

start_video_backend()

# mount Flask video app
app.mount(
    "/video",
    WSGIMiddleware(video_app)
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AI Office Monitoring System...")
    try:
        await db.connect_db()
        mqtt_service.connect()
        await frigate_service.init_session()
        await deepstack_service.init_session()
        logger.info("All services started")
        yield
    finally:
        logger.info("Shutting down...")
        await db.close_db()
        mqtt_service.disconnect()
        await frigate_service.close_session()
        await deepstack_service.close_session()


# ✅ APP CREATE FIRST
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan
)

# ✅ THEN MOUNT STATIC FILES
app.mount(
    "/streams",
    StaticFiles(directory="app/streams"),
    name="streams"
)

# ✅ MIDDLEWARE
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.on_event("startup")
async def startup():
    await db.connect_db()
    
    # AI Engines start (separate threads)
    cameras = [
        {'id': 'camera_1', 'rtsp_url': 'rtsp://localhost:8554/camera1'},
        {'id': 'camera_2', 'rtsp_url': 'rtsp://localhost:8554/camera2'}
    ]
    
    for cam in cameras:
        thread = threading.Thread(
            target=start_ai_engine_thread,
            args=(cam['rtsp_url'], cam['id']),
            daemon=True
        )
        thread.start()
print("✅ All changes integrated!")
# ✅ ROUTERS
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
