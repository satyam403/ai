

from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class EmployeeCreate(BaseModel):
    # frontend does NOT send this → backend can generate
    employee_id: Optional[str] = None

    name: str
    email: Optional[EmailStr] = None

    department: str

    # 🔁 frontend uses `role`
    designation: Optional[str] = Field(None, alias="role")

    phone_number: Optional[str] = None
    joined_date: Optional[datetime] = None

    location: Optional[str] = None
    status: Optional[str] = "active"

    class Config:
        allow_population_by_field_name = True


class EmployeeUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    department: Optional[str] = None

    designation: Optional[str] = Field(None, alias="role")

    phone_number: Optional[str] = None
    status: Optional[str] = None
    location: Optional[str] = None

    class Config:
        allow_population_by_field_name = True

class EmployeeResponse(BaseModel):
    id: str                
    employee_id: str

    name: str
    email: Optional[str] = None
    department: str

    status: str
    is_inside: bool

    # ➕ frontend fields
    role: Optional[str] = None
    location: Optional[str] = None
    lastSeen: Optional[str] = None
