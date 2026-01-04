import aiohttp
import base64
import logging
from typing import Dict
from ..config.settings import settings

logger = logging.getLogger(__name__)

class DeepStackService:
    def __init__(self):
        self.base_url = settings.DEEPSTACK_URL
        self.api_key = settings.DEEPSTACK_API_KEY
        self.session = None
    
    async def init_session(self):
        if not self.session:
            timeout = aiohttp.ClientTimeout(total=settings.DEEPSTACK_TIMEOUT)
            self.session = aiohttp.ClientSession(timeout=timeout)
    
    async def close_session(self):
        if self.session:
            await self.session.close()
    
    async def recognize_face(self, image_bytes: bytes) -> Dict:
        try:
            await self.init_session()
            image_base64 = base64.b64encode(image_bytes).decode()
            data = {"image": image_base64}
            if self.api_key:
                data["api_key"] = self.api_key
            async with self.session.post(f"{self.base_url}/v1/vision/face/recognize", json=data) as response:
                if response.status == 200:
                    return await response.json()
                return {"success": False, "predictions": []}
        except Exception as e:
            logger.error(f"DeepStack face recognition error: {e}")
            return {"success": False, "predictions": []}

deepstack_service = DeepStackService()