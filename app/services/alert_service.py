from datetime import datetime
from config.database import db
import paho.mqtt.client as mqtt
import json
import logging

logger = logging.getLogger(__name__)


class AlertService:
    def __init__(self):
        # MQTT Client
        self.mqtt_client = None
        try:
            self.mqtt_client = mqtt.Client()
            self.mqtt_client.connect(
                getattr(settings, 'MQTT_BROKER', 'localhost'),
                getattr(settings, 'MQTT_PORT', 1883)
            )
            self.mqtt_client.loop_start()
            logger.info("✅ MQTT Connected")
        except Exception as e:
            logger.warning(f"⚠️ MQTT not available: {e}")

    @staticmethod
    async def create_alert(alert_type: str, severity: str, title: str, **kwargs):
        """Existing alert creation (database mein save)"""
        alert_doc = {
            "type": alert_type,
            "severity": severity,
            "title": title,
            "description": kwargs.get("description"),
            "camera": kwargs.get("camera"),
            "timestamp": datetime.utcnow(),
            "status": "active",
            # AI specific fields
            "person_id": kwargs.get("person_id"),
            "employee_id": kwargs.get("employee_id"),
            "activity_data": kwargs.get("activity_data")
        }
        result = await db.db.alerts.insert_one(alert_doc)
        return str(result.inserted_id)

    async def check_and_send(self, person_id: str, activity_state: dict):
        """AI Engine se alerts check karke send karo"""
        
        if activity_state.get('alerts'):
            for alert in activity_state['alerts']:
                # MongoDB mein save
                alert_id = await self.create_alert(
                    alert_type=alert['type'],
                    severity=alert.get('severity', 'warning'),
                    title=alert['message'],
                    description=f"Person: {person_id}",
                    person_id=person_id,
                    activity_data={
                        'total_time': activity_state['total_time'],
                        'phone_time': activity_state['phone_time'],
                        'work_time': activity_state['work_time']
                    }
                )
                
                # MQTT pe publish
                if self.mqtt_client:
                    topic = f"camera/alerts/{alert['type']}"
                    payload = {
                        'alert_id': alert_id,
                        'person_id': person_id,
                        'type': alert['type'],
                        'message': alert['message'],
                        'severity': alert.get('severity', 'warning'),
                        'timestamp': datetime.utcnow().isoformat(),
                        'data': {
                            'total_time': activity_state['total_time'],
                            'phone_time': activity_state['phone_time'],
                            'work_time': activity_state['work_time']
                        }
                    }
                    
                    try:
                        self.mqtt_client.publish(topic, json.dumps(payload))
                        logger.info(f"📢 Alert sent: {alert['message']}")
                    except Exception as e:
                        logger.error(f"Failed to send MQTT alert: {e}")