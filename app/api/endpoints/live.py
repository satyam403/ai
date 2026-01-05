from fastapi import APIRouter
from fastapi.responses import StreamingResponse
import json

from app.core.live_stream import register_client, unregister_client

router = APIRouter(prefix="/live", tags=["Live"])

@router.get("/stream")
async def live_stream():

    async def event_generator():
        queue = await register_client()
        try:
            while True:
                data = await queue.get()
                yield f"data: {json.dumps(data)}\n\n"
        finally:
            await unregister_client(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
