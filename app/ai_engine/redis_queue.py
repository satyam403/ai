import json
import redis
import time

redis_client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

QUEUE_NAME = "ai_events"

def emit_event(event: dict):
    """
    Non-blocking AI -> Redis
    """
    try:
        event["emitted_at"] = time.time()
        redis_client.lpush(QUEUE_NAME, json.dumps(event))
    except Exception as e:
        # NEVER crash AI loop
        pass
