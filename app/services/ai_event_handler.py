from datetime import datetime
import logging

logger = logging.getLogger(__name__)

async def handle_ai_event(db, event: dict):
    """
    Receives event from Redis (AI Engine)
    Stores into MongoDB using your existing schema
    """

    event_type = event.get("type")
    employee_id = event.get("employee_id")
    camera_id = event.get("camera_id")
    timestamp = datetime.utcnow()
    date_str = timestamp.date().isoformat()

    # =========================
    # ENTRY EVENT
    # =========================
    if event_type == "attendance_entry":
        await db.attendance.update_one(
            {
                "employee_id": employee_id,
                "date": date_str
            },
            {
                "$setOnInsert": {
                    "employee_id": employee_id,
                    "date": date_str,
                    "entry_time": timestamp,
                    "camera_id": camera_id,
                    "status": "inside"
                }
            },
            upsert=True
        )

    # =========================
    # EXIT EVENT
    # =========================
    elif event_type == "attendance_exit":
        await db.attendance.update_one(
            {
                "employee_id": employee_id,
                "date": date_str
            },
            {
                "$set": {
                    "exit_time": timestamp,
                    "duration": event.get("duration", 0),
                    "status": "outside"
                }
            }
        )

    # =========================
    # PHONE USAGE EVENT
    # =========================
    elif event_type == "phone_usage":
        await db.phone_usage.update_one(
            {
                "employee_id": employee_id,
                "date": date_str
            },
            {
                "$inc": {"count": 1},
                "$setOnInsert": {
                    "employee_id": employee_id,
                    "date": date_str
                }
            },
            upsert=True
        )

    # =========================
    # RAW DETECTION LOG (TTL)
    # =========================
    await db.detections.insert_one({
        "employee_id": employee_id,
        "camera": camera_id,
        "type": event_type,
        "timestamp": timestamp
    })

    logger.info(f"✅ AI event stored: {event_type} | {employee_id}")
