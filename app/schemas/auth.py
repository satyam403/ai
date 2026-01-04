from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional


# =========================
# SIGNUP SCHEMA
# =========================
class SignupRequest(BaseModel):
    """
    Signup request schema

    - OWNER signup:
        employee_id = "OWNER" (default)

    - EMPLOYEE signup:
        employee_id = actual employee_id (e.g. EMP-001)
    """

    email: EmailStr
    password: str = Field(..., min_length=8)
    employee_id: Optional[str] = "OWNER"

    @validator("password")
    def validate_password(cls, value: str):
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters long")
        return value


# =========================
# LOGIN SCHEMA
# =========================
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# =========================
# TOKEN RESPONSE SCHEMA
# =========================
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# =========================
# AUTH / ME RESPONSE
# =========================
class AuthUserResponse(BaseModel):
    name: str
    role: str
    initials: str
