from fastapi import APIRouter, Depends
from datetime import datetime
from ...config.database import get_database

router = APIRouter()
@router.get("/settings")
async def get_settings(db = Depends(get_database)):
    settings = await db.settings.find_one({})

    # fallback defaults (first time)
    if not settings:
        return {
            "cameras": [],
            "ai": {
                "faceThreshold": 85,
                "motionSensitivity": 70,
                "phoneConfidence": 90
            },
            "notifications": {
                "unknown": True,
                "afterHours": True,
                "phone": False,
                "cameraOffline": True,
                "email": False
            },
            "privacy": {
                "storeFaceData": True,
                "anonymousAnalytics": False
            }
        }

    # load cameras from cameras collection
    cameras = await db.cameras.find({}).to_list(100)

    return {
        "cameras": [
            {
                "id": cam.get("camera_id"),
                "name": cam.get("name"),
                "resolution": cam.get("resolution", "1080p"),
                "status": cam.get("status", "offline")
            }
            for cam in cameras
        ],
        "ai": settings.get("ai", {}),
        "notifications": settings.get("notifications", {}),
        "privacy": settings.get("privacy", {})
    }

    
@router.post("/settings/save")
async def save_settings(payload: dict, db = Depends(get_database)):
    await db.settings.update_one(
        {},
        {
            "$set": {
                "ai": payload.get("ai", {}),
                "notifications": payload.get("notifications", {}),
                "privacy": payload.get("privacy", {}),
                "updated_at": datetime.utcnow()
            }
        },
        upsert=True
    )

    return {"status": "saved"}
