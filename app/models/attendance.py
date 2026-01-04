from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from bson import ObjectId


class AttendanceEntry(BaseModel):
    entry_time: datetime
    exit_time: Optional[datetime] = None
    camera: str
    location: Optional[str] = None
    entry_snapshot: Optional[str] = None
    exit_snapshot: Optional[str] = None
    duration: Optional[int] = None
    frigate_event_id: Optional[str] = None

    class Config:
        arbitrary_types_allowed = True
        json_encoders = {datetime: lambda v: v.isoformat()}


class Attendance(BaseModel):
    id: Optional[ObjectId] = Field(alias="_id", default=None)
    employee_id: ObjectId
    date: datetime

    # ⚠️ SAME FIELD, SAFE DEFAULT
    entries: List[AttendanceEntry] = Field(default_factory=list)

    total_duration: int = 0
    status: str = "absent"

    first_entry: Optional[datetime] = None
    last_exit: Optional[datetime] = None

    is_late: bool = False
    late_by: int = 0
    entry: Optional[str] = None
    exit: Optional[str] = None
    duration: Optional[str] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
