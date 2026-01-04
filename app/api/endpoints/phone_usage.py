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
async def get_phone_usage(date: str | None = None, db = Depends(get_database)):
    query_date = (
        datetime.fromisoformat(date)
        if date
        else datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    )

    records = await db.phone_usage.find(
        {"date": query_date}
    ).to_list(1000)

    result = []

    for record in records:
        employee = await db.employees.find_one(
            {"_id": record["employee_id"]}
        )
        if not employee:
            continue

        violations = record.get("violations", [])

        result.append({
            "id": str(record["_id"]),
            "name": employee["name"],
            "department": employee["department"],
            "timeline": build_timeline(violations),
            "totalTime": format_duration(
                record.get("total_duration", 0)
            ),
            "incidents": record.get("violation_count", 0)
        })

    return result
@router.get("/phone-usage/summary")
async def phone_usage_summary(db = Depends(get_database)):
    records = await db.phone_usage.find({}).to_list(1000)

    total_time = sum(r.get("total_duration", 0) for r in records)
    total_incidents = sum(r.get("violation_count", 0) for r in records)

    return [
        {
            "title": "Total Usage",
            "value": format_duration(total_time),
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
            "value": format_duration(
                total_time // max(len(records), 1)
            ),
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
