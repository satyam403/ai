from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class AttendanceResponse(BaseModel):
    id: str
    employee_id: str
    date: datetime
    status: str
    first_entry: Optional[datetime]
    last_exit: Optional[datetime]
    total_duration: int