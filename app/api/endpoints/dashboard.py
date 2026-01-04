from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime, timedelta
from typing import Dict, Any
import logging
from ...config.database import get_database

router = APIRouter()
logger = logging.getLogger(__name__)

@router.get("/dashboard/summary")
async def get_dashboard_summary(db: AsyncIOMotorDatabase = Depends(get_database)):
    try:
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        total_employees = await db.employees.count_documents({"status": "active"})
        currently_inside = await db.employees.count_documents({"status": "active", "is_inside": True})
        present_today = await db.attendance.count_documents({"date": today, "status": {"$in": ["present", "half_day"]}})
        unknown_persons = await db.detections.count_documents({"type": "unknown_face", "timestamp": {"$gte": today}, "processed": False})
        
        activities = await db.detections.find({
            "timestamp": {"$gte": datetime.utcnow() - timedelta(hours=2)},
            "type": {"$in": ["face", "person"]}
        }).sort("timestamp", -1).limit(20).to_list(20)
        
        formatted_activities = []
        for activity in activities:
            employee = None
            if activity.get("employee_id"):
                employee = await db.employees.find_one({"_id": activity["employee_id"]})
            formatted_activities.append({
                "type": "entry" if activity.get("metadata", {}).get("action") == "entry" else "exit",
                "name": employee["name"] if employee else "Unknown Person",
                "time": activity["timestamp"].isoformat(),
                "camera": activity["camera"],
                "snapshot": activity.get("snapshot")
            })
        
        active_alerts = await db.alerts.count_documents({"status": "active", "timestamp": {"$gte": today}})
        cameras = await db.cameras.find({}).to_list(100)
        online_cameras = sum(1 for cam in cameras if cam.get("status") == "online")
        
        return {
            "success": True,
            "data": {
                "kpis": {
                    "total_employees": total_employees,
                    "currently_inside": currently_inside,
                    "present_today": present_today,
                    "unknown_persons": unknown_persons,
                    "active_alerts": active_alerts,
                    "online_cameras": online_cameras,
                    "total_cameras": len(cameras)
                },
                "activities": formatted_activities,
                "system_status": {
                    "ai_status": "online",
                    "mqtt_status": "connected",
                    "frigate_status": "online",
                    "deepstack_status": "online"
                }
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        raise HTTPException(status_code=500, detail=str(e))