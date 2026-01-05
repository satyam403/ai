from fastapi import APIRouter, Depends, Query
from datetime import datetime, timedelta
from ...config.database import get_database

router = APIRouter()

@router.get("/reports/attendance")
async def get_attendance_trends(
    days: int = Query(7),
    db = Depends(get_database)
):
    end_date = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_date = end_date - timedelta(days=days)

    pipeline = [
        {
            "$match": {
                "date": {"$gte": start_date.strftime("%Y-%m-%d"), "$lte": end_date.strftime("%Y-%m-%d")}
            }
        },
        {
            "$group": {
                "_id": "$date",

                # ✅ PRESENT (present + half_day)
                "present": {
                    "$sum": {
                        "$cond": [
                            {"$in": ["$status", ["present", "half_day"]]},
                            1,
                            0
                        ]
                    }
                },

                # ✅ ABSENT
                "absent": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$status", "absent"]},
                            1,
                            0
                        ]
                    }
                }
            }
        },
        {"$sort": {"_id": 1}}
    ]

    trends = await db.attendance.aggregate(pipeline).to_list(days)

    # ✅ Frontend-ready response
    return [
        {
            "day": t["_id"].strftime("%a"),  # Mon, Tue, Wed
            "present": t["present"],
            "absent": t["absent"]
        }
        for t in trends
    ]
@router.get("/reports/summary")
async def get_reports_summary(db = Depends(get_database)):
    today = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    total_employees = await db.employees.count_documents({"status": "active"})
    present_today = await db.attendance.count_documents({
        "date": today,
        "status": {"$in": ["present", "half_day"]}
    })
    absent_today = await db.attendance.count_documents({
        "date": today,
        "status": "absent"
    })

    return {
        "totalEmployees": total_employees,
        "presentToday": present_today,
        "absentToday": absent_today
    }
@router.get("/reports/time-spent")
async def get_time_spent_report(
    days: int = Query(7),
    db = Depends(get_database)
):
    end_date = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_date = end_date - timedelta(days=days)

    pipeline = [
        {
            "$match": {
                "date": {"$gte": start_date.strftime("%Y-%m-%d"), "$lte": end_date.strftime("%Y-%m-%d")}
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
@router.get("/reports/time-spent")
async def get_time_spent_report(
    days: int = Query(7),
    db = Depends(get_database)
):
    end_date = datetime.utcnow().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_date = end_date - timedelta(days=days)

    pipeline = [
        {
            "$match": {
                "date": {"$gte": start_date.strftime("%Y-%m-%d"), "$lte": end_date.strftime("%Y-%m-%d")}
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
