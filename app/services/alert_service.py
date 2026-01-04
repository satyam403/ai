from datetime import datetime
from ..config.database import db

class AlertService:
    @staticmethod
    async def create_alert(alert_type: str, severity: str, title: str, **kwargs):
        alert_doc = {
            "type": alert_type,
            "severity": severity,
            "title": title,
            "description": kwargs.get("description"),
            "camera": kwargs.get("camera"),
            "timestamp": datetime.utcnow(),
            "status": "active"
        }
        result = await db.db.alerts.insert_one(alert_doc)
        return str(result.inserted_id)

