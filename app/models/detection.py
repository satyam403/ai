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
    deepstack_response: Dict[str, Any] = {}
    processed: bool = False
    metadata: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
