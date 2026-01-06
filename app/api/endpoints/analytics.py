from fastapi import APIRouter, Depends, Query
from typing import Optional
from datetime import datetime, timedelta
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.live_stream import broadcast
from ...config.database import get_database
from fastapi.responses import StreamingResponse
import json
from app.core.live_stream import register_client, unregister_client
router = APIRouter()


# --------------------------------------------------
# 🛠️ HELPERS
# --------------------------------------------------
def format_duration(seconds: int) -> str:
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    return f"{hours}h {minutes}m"


def format_time(dt: Optional[datetime]) -> Optional[str]:
    if not dt:
        return None
    return dt.strftime("%I:%M %p")

   

# --------------------------------------------------
# 📌 ATTENDANCE LIST
# --------------------------------------------------
@router.get("/attendance")
async def get_attendance(
    date: Optional[str] = None,
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    if date:
        query_date = datetime.fromisoformat(date)
    else:
        query_date = datetime.utcnow().replace(
            hour=0, minute=0, second=0, microsecond=0
        )

    records = await db.attendance.find(
        {"date": query_date}
    ).to_list(length=1000)
    await broadcast("detections", detections)
    formatted = []

    for record in records:
        employee = await db.employees.find_one(
            {"_id": record["employee_id"]}
        )

        if not employee:
            continue

        formatted.append({
            # frontend keys
            "id": str(record["_id"]),
            "name": employee["name"],
            "department": employee["department"],
            "entry": format_time(record.get("first_entry")),
            "exit": format_time(record.get("last_exit")),
            "duration": format_duration(
                record.get("total_duration", 0)
            ),
            "status": record["status"],

            # backend-safe extras
            "employee": {
                "id": employee.get("employee_id"),
                "photo": employee.get("profile_image"),
            },
            "date": record["date"].isoformat(),
            "first_entry": record.get("first_entry"),
            "last_exit": record.get("last_exit"),
            "total_duration": record.get("total_duration", 0),
        })

    return formatted


# --------------------------------------------------
# 📊 ATTENDANCE TRENDS
# --------------------------------------------------
@router.get("/attendance/trends")
async def get_attendance_trends(
    days: int = Query(7, ge=1, le=30),
    db=Depends(get_database),
):
    end_date = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_date = end_date - timedelta(days=days - 1)

    pipeline = [
        {
            "$match": {
                "date": {
                    "$gte": start_date.strftime("%Y-%m-%d"),
                    "$lte": end_date.strftime("%Y-%m-%d"),
                }
            }
        },
        {
            "$group": {
                "_id": "$date",
                "present": {
                    "$sum": {
                        "$cond": [
                            {"$in": ["$status", ["present", "half_day"]]},
                            1,
                            0,
                        ]
                    }
                },
                "absent": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$status", "absent"]},
                            1,
                            0,
                        ]
                    }
                },
            }
        },
        {"$sort": {"_id": 1}},
    ]

    records = await db.attendance.aggregate(pipeline).to_list(days)

    return [
        {
            "day": r["_id"].strftime("%a"),
            "present": r["present"],
            "absent": r["absent"],
        }
        for r in records
    ]


# --------------------------------------------------
# 📌 DASHBOARD SUMMARY
# --------------------------------------------------
@router.get("/summary")
async def get_reports_summary(db=Depends(get_database)):
    today = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    total_employees = await db.employees.count_documents(
        {"status": "active"}
    )

    present_today = await db.attendance.count_documents({
        "date": today,
        "status": {"$in": ["present", "half_day"]},
    })

    absent_today = await db.attendance.count_documents({
        "date": today,
        "status": "absent",
    })

    return {
        "totalEmployees": total_employees,
        "presentToday": present_today,
        "absentToday": absent_today,
    }


# --------------------------------------------------
# ⏱️ TIME SPENT REPORT
# --------------------------------------------------
@router.get("/time-spent")
async def get_time_spent_report(
    days: int = Query(7, ge=1, le=30),
    db=Depends(get_database),
):
    end_date = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_date = end_date - timedelta(days=days - 1)

    pipeline = [
        {
            "$match": {
                "date": {
                    "$gte": start_date.strftime("%Y-%m-%d"),
                    "$lte": end_date.strftime("%Y-%m-%d"),
                }
            }
        },
        {
            "$group": {
                "_id": "$date",
                "total_duration": {"$sum": "$total_duration"},
            }
        },
        {"$sort": {"_id": 1}},
    ]

    records = await db.attendance.aggregate(pipeline).to_list(days)

    return [
        {
            "day": r["_id"].strftime("%a"),
            "hours": round(r["total_duration"] / 3600, 2),
        }
        for r in records
    ]


# --------------------------------------------------
# 📷 CAMERA ACTIVITY
# --------------------------------------------------
@router.get("/camera-activity")
async def camera_activity_report(
    days: int = Query(7, ge=1, le=30),
    db=Depends(get_database),
):
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    pipeline = [
        {
            "$match": {
                "date": {
                    "$gte": start_date.strftime("%Y-%m-%d"),
                    "$lte": end_date.strftime("%Y-%m-%d"),
                }
            }
        },
        {
            "$group": {
                "_id": "$camera",
                "events": {"$sum": 1},
            }
        },
        {"$sort": {"events": -1}},
    ]

    records = await db.detections.aggregate(pipeline).to_list(100)

    return [
        {
            "camera": r["_id"],
            "events": r["events"],
        }
        for r in records
    ]


# --------------------------------------------------
# 📱 PHONE USAGE
# --------------------------------------------------
@router.get("/phone-usage")
async def phone_usage_report(
    employee_id: Optional[str] = None,
    db=Depends(get_database),
):
    query = {}
    if employee_id:
        query["employee_id"] = employee_id

    cursor = db.phone_usage.find(query)

    results = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        results.append(doc)

    return results


# --------------------------------------------------
# 🔴 LIVE DETECTIONS
# --------------------------------------------------
@router.get("/detections")
async def live_detections(
    seconds: int = Query(5, ge=1, le=30),
    camera: Optional[str] = None,
    db=Depends(get_database),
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

    results = []
    async for doc in cursor:
        results.append({
            "id": str(doc["_id"]),
            "camera": doc.get("camera"),
            "type": doc.get("type"),
            "track_id": doc.get("track_id"),
            "timestamp": doc.get("timestamp"),
        })

    return {
        "count": len(results),
        "data": results,
    }
@router.get("/live/stream")
async def live_stream():

    async def event_generator():
        queue = await register_client()
        try:
            while True:
                data = await queue.get()
                yield f"data: {json.dumps(data)}\n\n"
        finally:
            await unregister_client(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )