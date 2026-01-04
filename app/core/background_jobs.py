import asyncio
import logging
from app.services.alert_jobs import check_phone_abuse

logger = logging.getLogger(__name__)

async def start_background_jobs():
    async def runner():
        logger.info("🚨 Phone abuse checker started")
        while True:
            try:
                await check_phone_abuse()
            except Exception as e:
                logger.exception(f"Phone abuse job failed: {e}")

            await asyncio.sleep(300)  # 5 minutes

    asyncio.create_task(runner())
