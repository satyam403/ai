from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from bson import ObjectId


class BoundingBox(BaseModel):
    x: int
    y: int
    width: int
    height: int


class Detection(BaseModel):
    id: Optional[ObjectId] = Field(alias="_id", default=None)

    camera: str
    type: str
    employee_id: Optional[ObjectId] = None

    timestamp: datetime
    confidence: float

    bounding_box: Optional[BoundingBox] = None
    snapshot: Optional[str] = None
    frigate_event_id: Optional[str] = None

    deepstack_response: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    processed: bool = False

    # ✅ ADD (frontend-friendly, derived)
    time: Optional[str] = None          # "10:32 AM"
    threat: Optional[str] = None        # low | medium | high
    confidence_percent: Optional[int] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
