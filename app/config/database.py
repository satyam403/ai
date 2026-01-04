from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING
from typing import Optional
import logging
from .settings import settings

logger = logging.getLogger(__name__)


class MongoDB:
    def __init__(self):
        self.client: Optional[AsyncIOMotorClient] = None
        self.db = None

    async def connect_db(self):
        try:
            self.client = AsyncIOMotorClient(
                settings.MONGODB_URL,
                maxPoolSize=settings.MONGODB_MAX_POOL_SIZE,
                minPoolSize=settings.MONGODB_MIN_POOL_SIZE,
                serverSelectionTimeoutMS=5000,
            )

            self.db = self.client[settings.MONGODB_DB_NAME]

            # test connection
            await self.client.admin.command("ping")

            logger.info(f"✅ MongoDB Connected: {settings.MONGODB_DB_NAME}")

            await self.create_indexes()

        except Exception as e:
            logger.error(f"❌ MongoDB Connection Error: {e}")
            raise

    async def close_db(self):
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")

    async def create_indexes(self):
        try:
            # EMPLOYEES
            await self.db.employees.create_index(
                [("employee_id", ASCENDING)], unique=True
            )
            await self.db.employees.create_index(
                [("email", ASCENDING)], unique=True
            )
            await self.db.employees.create_index(
                [("department", ASCENDING), ("status", ASCENDING)]
            )

            # USERS (AUTH)
            await self.db.users.create_index(
                [("email", ASCENDING)], unique=True
            )
            await self.db.users.create_index(
                [("role", ASCENDING)]
            )

            # ATTENDANCE
            await self.db.attendance.create_index(
                [("employee_id", ASCENDING), ("date", ASCENDING)],
                unique=True,
            )
            await self.db.attendance.create_index(
                [("date", DESCENDING)]
            )

            # DETECTIONS
            await self.db.detections.create_index(
                [("camera", ASCENDING), ("timestamp", DESCENDING)]
            )
            await self.db.detections.create_index(
                [("timestamp", ASCENDING)],
                expireAfterSeconds=2592000,  # 30 days
            )

            # CAMERAS
            await self.db.cameras.create_index(
                [("camera_id", ASCENDING)], unique=True
            )

            # PHONE USAGE
            await self.db.phone_usage.create_index(
                [("employee_id", ASCENDING), ("date", ASCENDING)],
                unique=True,
            )

            # ALERTS
            await self.db.alerts.create_index(
                [("type", ASCENDING), ("status", ASCENDING), ("timestamp", DESCENDING)]
            )

            logger.info("✅ MongoDB indexes created")

        except Exception as e:
            logger.error(f"❌ Index creation error: {e}")


db = MongoDB()


async def get_database():
    return db.db
