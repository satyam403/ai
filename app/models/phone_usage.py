from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from bson import ObjectId

class PhoneSession(BaseModel):
    start_time: datetime
    end_time: Optional[datetime] = None
    duration: int = 0
    camera: str
    location: Optional[str] = None
    snapshot: Optional[str] = None
    confidence: float = 0.0

class PhoneUsage(BaseModel):
    id: Optional[ObjectId] = Field(alias="_id", default=None)
    employee_id: ObjectId
    date: datetime
    sessions: List[PhoneSession] = []
    total_duration: int = 0
    violation_count: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}