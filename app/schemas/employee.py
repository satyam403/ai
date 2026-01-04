from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class EmployeeCreate(BaseModel):
    employee_id: str
    name: str
    email: EmailStr
    department: str
    designation: str
    phone_number: str
    joined_date: datetime

class EmployeeUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    department: Optional[str] = None
    designation: Optional[str] = None
    phone_number: Optional[str] = None
    status: Optional[str] = None

class EmployeeResponse(BaseModel):
    id: str
    employee_id: str
    name: str
    email: str
    department: str
    status: str
    is_inside: bool