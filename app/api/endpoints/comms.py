from fastapi import APIRouter,HTTPException
from ...config.settings import settings
from ...config.database import get_database



from app.core.camera_config import CAMERAS
import subprocess, os


router = APIRouter()

@router.get("/comms/mqtt/status")
async def get_mqtt_status():
    return {
        "success": True,
        "data": {
            "status": "connected",
            "broker": settings.MQTT_BROKER,
            "subscribed_topics": ["frigate/events", "office/attendance/#", "office/phone/#"]
        }
    }

@router.get("/comms/frigate/status")
async def get_frigate_status():
    return {
        "success": True,
        "data": {
            "status": "online",
            "url": settings.FRIGATE_URL,
            "cameras_active": 16
        }
    }

