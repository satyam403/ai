from datetime import datetime
import logging

logger = logging.getLogger(__name__)

async def handle_ai_event(db, event: dict):
    """
    Receives event from Redis (AI Engine)
    Stores into MongoDB + updates employee state + supports dashboard
    """

    event_type  = event.get("type")
    employee_id = event.get("employee_id")
    camera_id   = event.get("camera_id")
    timestamp   = event.get("timestamp") or datetime.utcnow()
    date_str    = timestamp.date().isoformat()

    # ======================================================
    # 1️⃣ ATTENDANCE ENTRY
    # ======================================================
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
                    "first_entry": timestamp,     # 🔥 API compatible
                    "last_exit": None,
                    "total_duration": 0,
                    "camera": camera_id,
                    "status": "present"
                }
            },
            upsert=True
        )

        # 🔥 UPDATE EMPLOYEE LIVE STATE (DASHBOARD)
        await db.employees.update_one(
            {"employee_id": employee_id},
            {
                "$set": {
                    "is_inside": True,
                    "last_seen": timestamp
                }
            }
        )

    # ======================================================
    # 2️⃣ ATTENDANCE EXIT
    # ======================================================
    elif event_type == "attendance_exit":
        duration = event.get("duration", 0)

        await db.attendance.update_one(
            {
                "employee_id": employee_id,
                "date": date_str
            },
            {
                "$set": {
                    "last_exit": timestamp,
                    "total_duration": duration,
                    "status": "present"
                }
            }
        )

        # 🔥 UPDATE EMPLOYEE STATE
        await db.employees.update_one(
            {"employee_id": employee_id},
            {
                "$set": {
                    "is_inside": False,
                    "last_seen": timestamp
                }
            }
        )

    # ======================================================
    # 3️⃣ PHONE USAGE
    # ======================================================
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

    # ======================================================
    # 4️⃣ FACE DETECTION (OPTIONAL BUT POWERFUL)
    # ======================================================
    elif event_type == "face":
        await db.detections.insert_one({
            "type": "face",
            "employee_id": employee_id,          # None = unknown
            "confidence": event.get("confidence", 0),
            "camera": camera_id,
            "timestamp": timestamp
        })

    # ======================================================
    # 5️⃣ RAW EVENT LOG (TTL BASED)
    # ======================================================
    await db.detections.insert_one({
        "employee_id": employee_id,
        "camera": camera_id,
        "type": event_type,
        "timestamp": timestamp
    })

    logger.info(f"✅ AI event stored: {event_type} | {employee_id}")
