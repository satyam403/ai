from fastapi import APIRouter, Depends, Query
from typing import Optional
from datetime import datetime, timedelta
from motor.motor_asyncio import AsyncIOMotorDatabase

from ...config.database import get_database
from app.core.live_stream import broadcast

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


# --------------------------------------------------
# 🔧 HELPERS
# --------------------------------------------------
def format_duration(seconds: int) -> str:
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours}h {minutes}m"


def format_time(dt: Optional[datetime]) -> Optional[str]:
    return dt.strftime("%I:%M %p") if dt else None


def today_utc():
    return datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)


# --------------------------------------------------
# 📋 ATTENDANCE LIST (TABLE)
# --------------------------------------------------
@router.get("/attendance")
async def get_attendance(
    date: Optional[str] = None,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    query_date = (
        datetime.fromisoformat(date)
        if date else today_utc()
    )

    records = await db.attendance.find(
        {"date": query_date}
    ).to_list(1000)

    formatted = []

    for record in records:
        employee = await db.employees.find_one(
            {"_id": record["employee_id"]}
        )

        if not employee:
            continue

        formatted.append({
            "id": str(record["_id"]),
            "name": employee["name"],
            "department": employee["department"],
            "entry": format_time(record.get("first_entry")),
            "exit": format_time(record.get("last_exit")),
            "duration": format_duration(record.get("total_duration", 0)),
            "status": record["status"],
            "date": record["date"].isoformat()
        })

    return formatted


# --------------------------------------------------
# 📈 ATTENDANCE TRENDS (CHART)
# --------------------------------------------------
@router.get("/attendance-trends")
async def attendance_trends(
    days: int = Query(7, ge=1, le=30),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    end = today_utc()
    start = end - timedelta(days=days - 1)

    pipeline = [
        {
            "$match": {
                "date": {"$gte": start, "$lte": end}
            }
        },
        {
            "$group": {
                "_id": "$date",
                "present": {
                    "$sum": {
                        "$cond": [
                            {"$in": ["$status", ["present", "half_day"]]},
                            1, 0
                        ]
                    }
                },
                "absent": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$status", "absent"]},
                            1, 0
                        ]
                    }
                }
            }
        },
        {"$sort": {"_id": 1}}
    ]

    records = await db.attendance.aggregate(pipeline).to_list(days)

    return [
        {
            "day": r["_id"].strftime("%a"),
            "present": r["present"],
            "absent": r["absent"]
        }
        for r in records
    ]


# --------------------------------------------------
# 📊 DASHBOARD SUMMARY
# --------------------------------------------------
@router.get("/summary")
async def dashboard_summary(
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    today = today_utc()

    total = await db.employees.count_documents({"status": "active"})
    present = await db.attendance.count_documents({
        "date": today,
        "status": {"$in": ["present", "half_day"]}
    })
    absent = await db.attendance.count_documents({
        "date": today,
        "status": "absent"
    })

    summary = {
        "totalEmployees": total,
        "presentToday": present,
        "absentToday": absent
    }

    await broadcast("attendance", {"summary": summary})

    return summary


# --------------------------------------------------
# ⏱️ TIME SPENT REPORT
# --------------------------------------------------
@router.get("/time-spent")
async def time_spent(
    days: int = Query(7, ge=1, le=30),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    end = today_utc()
    start = end - timedelta(days=days - 1)

    pipeline = [
        {
            "$match": {
                "date": {"$gte": start, "$lte": end}
            }
        },
        {
            "$group": {
                "_id": "$date",
                "total_duration": {"$sum": "$total_duration"}
            }
        },
        {"$sort": {"_id": 1}}
    ]

    records = await db.attendance.aggregate(pipeline).to_list(days)

    return [
        {
            "day": r["_id"].strftime("%a"),
            "hours": round(r["total_duration"] / 3600, 2)
        }
        for r in records
    ]


# --------------------------------------------------
# 📷 CAMERA ACTIVITY
# --------------------------------------------------
@router.get("/camera-activity")
async def camera_activity(
    days: int = Query(7, ge=1, le=30),
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    since = datetime.utcnow() - timedelta(days=days)

    pipeline = [
        {"$match": {"timestamp": {"$gte": since}}},
        {
            "$group": {
                "_id": "$camera",
                "events": {"$sum": 1}
            }
        },
        {"$sort": {"events": -1}}
    ]

    records = await db.detections.aggregate(pipeline).to_list(100)

    return [
        {"camera": r["_id"], "events": r["events"]}
        for r in records
    ]


# --------------------------------------------------
# 🔴 LIVE DETECTIONS (POLLING)
# --------------------------------------------------
@router.get("/detections")
async def live_detections(
    seconds: int = Query(5, ge=1, le=30),
    camera: Optional[str] = None,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    since = datetime.utcnow() - timedelta(seconds=seconds)

    query = {"timestamp": {"$gte": since}}
    if camera:
        query["camera"] = camera

    cursor = (
        db.detections
        .find(query)
        .sort("timestamp", -1)
        .limit(100)
    )

    data = []
    async for doc in cursor:
        data.append({
            "id": str(doc["_id"]),
            "camera": doc.get("camera"),
            "type": doc.get("type"),
            "track_id": doc.get("track_id"),
            "timestamp": doc.get("timestamp")
        })

    return {"count": len(data), "data": data}
