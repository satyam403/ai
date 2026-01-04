import aiohttp
import logging
from typing import Dict, List, Optional
from ..config.settings import settings

logger = logging.getLogger(__name__)

class FrigateService:
    def __init__(self):
        self.base_url = settings.FRIGATE_URL
        self.api_key = settings.FRIGATE_API_KEY
        self.session = None
    
    async def init_session(self):
        if not self.session:
            self.session = aiohttp.ClientSession()
    
    async def close_session(self):
        if self.session:
            await self.session.close()
    
    async def get_events(self, camera: Optional[str] = None, limit: int = 10) -> List[Dict]:
        try:
            await self.init_session()
            params = {"limit": limit}
            if camera:
                params["camera"] = camera
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            async with self.session.get(f"{self.base_url}/api/events", params=params, headers=headers) as response:
                if response.status == 200:
                    return await response.json()
                return []
        except Exception as e:
            logger.error(f"Frigate events error: {e}")
            return []

frigate_service = FrigateService()