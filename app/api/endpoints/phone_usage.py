from fastapi import APIRouter, Depends
from datetime import datetime
from ...config.database import get_database

router = APIRouter()
def format_duration(seconds: int) -> str:
    if not seconds:
        return "0m"

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"

@router.get("/phone-usage")
async def get_phone_usage(date: str | None = None, db=Depends(get_database)):

    query_date = (
        date
        if date
        else datetime.utcnow().strftime("%Y-%m-%d")
    )

    records = await db.phone_usage.find(
        {"date": query_date}
    ).to_list(1000)

    result = []

    for record in records:
        employee = await db.employees.find_one(
            {"employee_id": record["employee_id"]}
        )
        if not employee:
            continue

        result.append({
            "id": str(record["_id"]),
            "name": employee["name"],
            "department": employee["department"],
            "timeline": [],
            "totalTime": format_duration(record.get("count", 0) * 60),
            "incidents": record.get("count", 0)
        })

    return result

@router.get("/phone-usage/summary")
async def phone_usage_summary(db=Depends(get_database)):

    records = await db.phone_usage.find({}).to_list(1000)

    total_incidents = sum(r.get("count", 0) for r in records)

    # 1 incident ≈ 1 minute assumption
    total_time_seconds = total_incidents * 60

    avg_time = (
        total_time_seconds // max(len(records), 1)
    )

    return [
        {
            "title": "Total Usage",
            "value": format_duration(total_time_seconds),
            "icon": "clock",
            "color": "text-warning"
        },
        {
            "title": "Violations",
            "value": total_incidents,
            "icon": "alert",
            "color": "text-destructive"
        },
        {
            "title": "Avg Usage",
            "value": format_duration(avg_time),
            "icon": "trending",
            "color": "text-primary"
        },
        {
            "title": "Monitored Employees",
            "value": len(records),
            "icon": "smartphone",
            "color": "text-success"
        }
    ]
