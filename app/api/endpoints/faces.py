from fastapi import APIRouter, Depends
from datetime import datetime
from ...config.database import get_database

router = APIRouter()


def format_time(dt: datetime) -> str:
    return dt.strftime("%I:%M %p")


def threat_level(confidence: float) -> str:
    if confidence >= 90:
        return "low"
    elif confidence >= 70:
        return "medium"
    return "high"


# 🔴 UNKNOWN FACES
@router.get("/faces/unknown")
async def get_unknown_faces(db = Depends(get_database)):
    detections = (
        await db.detections
        .find({"type": "face", "employee_id": None})
        .sort("timestamp", -1)
        .limit(50)
        .to_list(50)
    )

    result = []

    for det in detections:
        confidence = int((det.get("confidence", 0) or 0) * 100)

        result.append({
            "id": str(det["_id"]),
            "threat": threat_level(confidence),
            "confidence": confidence,
            "camera": det.get("camera"),
            "time": format_time(det["timestamp"])
        })

    return result


# 🟢 KNOWN FACES
@router.get("/faces/known")
async def get_known_faces(db = Depends(get_database)):
    detections = (
        await db.detections
        .find({"type": "face", "employee_id": {"$ne": None}})
        .sort("timestamp", -1)
        .limit(50)
        .to_list(50)
    )

    result = []

    for det in detections:
        employee = await db.employees.find_one(
            {"_id": det["employee_id"]}
        )

        if not employee:
            continue

        confidence = int((det.get("confidence", 0) or 0) * 100)

        result.append({
            "id": str(det["_id"]),
            "name": employee["name"],
            "department": employee.get("department"),
            "confidence": confidence,
            "camera": det.get("camera"),
            "time": format_time(det["timestamp"])
        })

    return result
