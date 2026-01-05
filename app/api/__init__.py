from fastapi import APIRouter
from .endpoints import (
    dashboard,
    cameras,
    attendance,
    employees,
    faces,
    phone_usage,
    alerts,
    reports,
    comms,
    authentication,
    settings,
    live,
    video_api,   # ✅ ADDED
)

api_router = APIRouter()

# 🔐 AUTH
api_router.include_router(authentication.router, tags=["authentication"])

# ⚙️ SETTINGS
api_router.include_router(settings.router, tags=["Settings"])

# 📊 OTHER ROUTES
api_router.include_router(dashboard.router, tags=["Dashboard"])
api_router.include_router(cameras.router, tags=["Cameras"])
api_router.include_router(attendance.router, tags=["Attendance"])
api_router.include_router(employees.router, tags=["Employees"])
api_router.include_router(faces.router, tags=["Faces"])
api_router.include_router(phone_usage.router, tags=["Phone Usage"])
api_router.include_router(alerts.router, tags=["Alerts"])
api_router.include_router(reports.router, tags=["Reports"])
api_router.include_router(comms.router, tags=["Communications"])
api_router.include_router(live.router, tags=["Live"])

# 🎥 VIDEO (MJPEG / MediaMTX RESTREAM)
api_router.include_router(video_api.router, tags=["Video"])
