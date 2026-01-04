from .settings import settings

mqtt_config = {
    "broker": settings.MQTT_BROKER,
    "port": settings.MQTT_PORT,
    "username": settings.MQTT_USERNAME,
    "password": settings.MQTT_PASSWORD,
    "keepalive": settings.MQTT_KEEPALIVE,
    "topics": {
        "frigate_events": "frigate/events",
        "frigate_person": "frigate/+/person",
        "attendance": "office/attendance/#",
        "phone": "office/phone/#",
        "alerts": "office/alerts/#"
    }
}
