from datetime import datetime
from config.database import db
from app.services.alert_service import AlertService

alert_service = AlertService()

async def check_phone_abuse():
    today = datetime.utcnow().strftime("%Y-%m-%d")

    cursor = db.db.phone_usage.find({
        "date": today,
        "count": {"$gte": 5}
    })

    async for doc in cursor:
        await alert_service.create_alert(
            alert_type="phone_abuse",
            severity="high",
            title="Excessive Phone Usage",
            description=f"{doc['employee_id']} used phone frequently",
            employee_id=doc["employee_id"]
        )
