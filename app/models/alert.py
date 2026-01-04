from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from bson import ObjectId


class Alert(BaseModel):
    id: Optional[ObjectId] = Field(alias="_id", default=None)

    type: str
    severity: str
    title: str
    description: Optional[str] = None

    camera: Optional[str] = None
    location: Optional[str] = None

    employee_id: Optional[ObjectId] = None

    timestamp: datetime = Field(default_factory=datetime.utcnow)
    time: Optional[str] = None

    snapshot: Optional[str] = None
    detection_id: Optional[ObjectId] = None

    status: str = "active"

    acknowledged_by: Optional[ObjectId] = None
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    notes: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
