from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId

class CameraStats(BaseModel):
    total_detections: int = 0
    today_detections: int = 0
    uptime: Optional[int] = None
    fps: Optional[float] = None

class CameraSettings(BaseModel):
    recording_enabled: bool = True
    motion_detection: bool = True
    face_recognition: bool = True
    phone_detection: bool = True
    sensitivity: float = 0.5

class Camera(BaseModel):
    id: Optional[ObjectId] = Field(alias="_id", default=None)
    camera_id: str
    name: str
    location: str
    type: str
    frigate_config: Dict[str, Any] = {}
    status: str = "offline"
    last_seen: Optional[datetime] = None
    stats: CameraStats = CameraStats()
    settings: CameraSettings = CameraSettings()
    metadata: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}