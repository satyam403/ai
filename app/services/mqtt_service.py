import paho.mqtt.client as mqtt
import json
import logging
from datetime import datetime
from ..config.settings import settings

logger = logging.getLogger(__name__)

class MQTTService:
    def __init__(self):
        self.client = None
        self.is_connected = False
        
    def connect(self):
        try:
            self.client = mqtt.Client(client_id=f"office_monitor_{datetime.utcnow().timestamp()}")
            self.client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)
            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            self.client.on_message = self._on_message
            self.client.connect(settings.MQTT_BROKER, settings.MQTT_PORT, settings.MQTT_KEEPALIVE)
            self.client.loop_start()
            logger.info(f"✅ MQTT connecting to {settings.MQTT_BROKER}")
        except Exception as e:
            logger.error(f"❌ MQTT error: {e}")
    
    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            logger.info("✅ MQTT Connected")
            self.subscribe_to_topics()
    
    def _on_disconnect(self, client, userdata, rc):
        self.is_connected = False
        logger.warning("⚠️ MQTT Disconnected")
    
    def _on_message(self, client, userdata, msg):
        try:
            topic = msg.topic
            payload = json.loads(msg.payload.decode())
            logger.info(f"📨 MQTT: {topic}")
        except Exception as e:
            logger.error(f"MQTT message error: {e}")
    
    def subscribe_to_topics(self):
        topics = [("frigate/events", 0), ("frigate/+/person", 0), ("office/attendance/#", 0), ("office/phone/#", 0)]
        for topic, qos in topics:
            self.client.subscribe(topic, qos)
            logger.info(f"📡 Subscribed: {topic}")
    
    def publish(self, topic: str, payload: dict):
        if self.is_connected:
            self.client.publish(topic, json.dumps(payload))
    
    def disconnect(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()

mqtt_service = MQTTService()