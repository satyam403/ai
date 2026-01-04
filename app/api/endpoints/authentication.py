from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime
from bson import ObjectId

from app.schemas.auth import SignupRequest, LoginRequest
from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token
)
from app.middlewares.auth_guard import get_current_user
from app.config.database import get_database


router = APIRouter(prefix="/auth", tags=["Auth"])


# =========================
# SIGNUP
# =========================
@router.post("/signup")
async def signup(payload: SignupRequest, db=Depends(get_database)):

    # 🔒 Email already exists
    if await db.users.find_one({"email": payload.email}):
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # 🧠 OWNER SIGNUP
    if payload.employee_id == "OWNER":
        user = {
            "email": payload.email,
            "password": hash_password(payload.password),
            "role": "owner",
            "employee_id": None,
            "is_active": True,
            "created_at": datetime.utcnow()
        }

        await db.users.insert_one(user)

        return {
            "message": "Owner account created successfully"
        }

    # 👷 EMPLOYEE SIGNUP
    employee = await db.employees.find_one(
        {"employee_id": payload.employee_id}
    )

    if not employee:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    user = {
        "email": payload.email,
        "password": hash_password(payload.password),
        "role": "employee",
        "employee_id": employee["_id"],
        "is_active": True,
        "created_at": datetime.utcnow()
    }

    await db.users.insert_one(user)

    return {
        "message": "Employee account created successfully"
    }


# =========================
# LOGIN
# =========================
@router.post("/login")
async def login(payload: LoginRequest, db=Depends(get_database)):

    user = await db.users.find_one({"email": payload.email})
    if not user:
        raise HTTPException(401, "Invalid credentials")

    if not verify_password(payload.password, user["password"]):
        raise HTTPException(401, "Invalid credentials")

    if not user.get("is_active"):
        raise HTTPException(403, "Account disabled")

    token = create_access_token({
        "user_id": str(user["_id"]),
        "role": user["role"]
    })

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# =========================
# ME
# =========================
@router.get("/me")
async def me(
    current_user=Depends(get_current_user),
    db=Depends(get_database)
):
    db_user = await db.users.find_one(
        {"_id": ObjectId(current_user["_id"])}
    )

    employee = None
    if db_user.get("employee_id"):
        employee = await db.employees.find_one(
            {"_id": db_user["employee_id"]}
        )

    name = employee["name"] if employee else "Owner"

    return {
        "name": name,
        "role": db_user["role"],
        "initials": "".join([x[0] for x in name.split()[:2]])
    }
