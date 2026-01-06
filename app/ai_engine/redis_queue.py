# ============================================
# Redis Event Bus – PRODUCTION STABLE
# ============================================

import json
import redis
import time
import threading
from datetime import datetime
from queue import Queue, Empty

# ===============================
# CONFIG
# ===============================
REDIS_HOST = "localhost"
REDIS_PORT = 6379

STREAM_NAME = "ai_events_stream"
MAX_STREAM_LEN = 100_000   # auto-trim

# ===============================
# REDIS CLIENT
# ===============================
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
    retry_on_timeout=True
)

# ===============================
# CONNECTION CHECK
# ===============================
REDIS_AVAILABLE = True
try:
    redis_client.ping()
    print("[Redis] ✅ Connected")
except Exception as e:
    REDIS_AVAILABLE = False
    print(f"[Redis] ❌ NOT CONNECTED: {e}")

# ===============================
# ASYNC EVENT QUEUE
# ===============================
_event_queue: Queue = Queue(maxsize=5000)
_worker_running = True

# ===============================
# BACKGROUND WORKER
# ===============================
def _redis_worker():
    global REDIS_AVAILABLE

    while _worker_running:
        try:
            event = _event_queue.get(timeout=1)
        except Empty:
            continue

        if not REDIS_AVAILABLE:
            continue

        try:
            redis_client.xadd(
                STREAM_NAME,
                event,
                maxlen=MAX_STREAM_LEN,
                approximate=True
            )

        except redis.ConnectionError:
            REDIS_AVAILABLE = False
            print("[Redis] ⚠️ Connection lost")

        except Exception as e:
            print(f"[Redis ERROR] {e}")

        finally:
            _event_queue.task_done()

# ===============================
# START WORKER
# ===============================
_worker_thread = threading.Thread(
    target=_redis_worker,
    daemon=True,
    name="RedisEventWorker"
)
_worker_thread.start()

# ===============================
# PUBLIC API
# ===============================
def emit_event(event: dict) -> bool:
    """
    Fire-and-forget AI → Redis
    NEVER blocks AI thread
    """
    try:
        event["ts"] = time.time()

        _event_queue.put_nowait(event)

        # lightweight debug (safe)
        now = datetime.now().strftime("%H:%M:%S")
        print(
            f"[{now}] 📤 EVENT "
            f"{event.get('camera')} | "
            f"{event.get('person')} | "
            f"{event.get('event')}"
        )

        return True

    except Exception:
        return False


def redis_health() -> dict:
    return {
        "connected": REDIS_AVAILABLE,
        "queue_size": _event_queue.qsize(),
        "stream": STREAM_NAME
    }

# ===============================
# CLEAN SHUTDOWN
# ===============================
def shutdown():
    global _worker_running
    _worker_running = False

