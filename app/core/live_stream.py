import asyncio
import json

live_clients = set()

async def register_client():
    queue = asyncio.Queue()
    live_clients.add(queue)
    return queue

async def unregister_client(queue):
    live_clients.discard(queue)

async def broadcast(event_type: str, payload: dict):
    message = {
        "type": event_type,
        "payload": payload
    }

    for q in list(live_clients):
        await q.put(message)
