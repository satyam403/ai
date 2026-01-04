from fastapi import APIRouter, Depends
from ...config.database import get_database
from typing import Optional
from bson import ObjectId
from fastapi import HTTPException

router = APIRouter()

@router.get("/alerts")
async def get_alerts(
    status: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    db = Depends(get_database)
):
    query = {}

    if status:
        query["status"] = status
    if severity:
        query["severity"] = severity

    alerts = (
        await db.alerts
        .find(query)
        .sort("timestamp", -1)
        .limit(limit)
        .to_list(limit)
    )


    return [
        {
            "id": str(alert["_id"]),
            "type": alert["type"],
            "severity": alert["severity"],
            "title": alert["title"],
            "description": alert.get("description"),
            "camera": alert.get("camera"),
            "status": alert["status"],
            "time": alert["timestamp"].strftime("%I:%M %p")  # 👈 frontend expects `time`
        }
        for alert in alerts
    ]
@router.post("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    db = Depends(get_database)
):
    result = await db.alerts.update_one(
        {"_id": ObjectId(alert_id)},
        {"$set": {"status": "resolved"}}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Alert not found")

    return {"success": True, "message": "Alert resolved"}

@router.post("/alerts/{alert_id}/dismiss")
async def dismiss_alert(
    alert_id: str,
    db = Depends(get_database)
):
    result = await db.alerts.update_one(
        {"_id": ObjectId(alert_id)},
        {"$set": {"status": "dismissed"}}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Alert not found")

    return {"success": True, "message": "Alert dismissed"}
