from fastapi import APIRouter, Depends, HTTPException, Form, UploadFile, File
from datetime import datetime
from bson import ObjectId
from ...config.database import get_database
import os
router = APIRouter()

@router.post("/employees")
async def add_employee(payload: dict, db = Depends(get_database)):
    # 🔒 Basic validation
    required_fields = ["name", "department", "role"]
    for field in required_fields:
        if not payload.get(field):
            raise HTTPException(
                status_code=400,
                detail=f"{field} is required"
            )

    # 🆔 Generate employee_id (EMP-0001 type)
    last_employee = await db.employees.find_one(
        {}, sort=[("created_at", -1)]
    )

    if last_employee and last_employee.get("employee_id"):
        last_number = int(last_employee["employee_id"].split("-")[-1])
        employee_id = f"EMP-{last_number + 1:04d}"
    else:
        employee_id = "EMP-0001"

    employee_doc = {
        "employee_id": employee_id,
        "name": payload["name"],
        "email": payload.get("email"),
        "department": payload["department"],
        "role": payload["role"],
        "location": payload.get("location", "N/A"),
        "status": payload.get("status", "active"),
        "is_inside": False,
        "profile_image": None,
        "last_seen": payload.get("lastSeen", "Just now"),
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }

    result = await db.employees.insert_one(employee_doc)

    return {
        "id": employee_id,                     
        "name": employee_doc["name"],
        "department": employee_doc["department"],
        "status": employee_doc["status"],
        "role": employee_doc["role"],
        "lastSeen": employee_doc["last_seen"],
        "location": employee_doc["location"],

        # extra backend-safe fields
        "employee_db_id": str(result.inserted_id),
        "employee_id": employee_id,
        "email": employee_doc["email"],
        "is_inside": employee_doc["is_inside"],
        "profile_image": employee_doc["profile_image"],
    }
@router.get("/employees")
async def get_employees(db=Depends(get_database)):
    employees = await db.employees.find().sort("created_at", -1).to_list(1000)

    return {
        "success": True,
        "data": [
            {
                "id": emp["employee_id"],              # frontend uses `id`
                "name": emp["name"],
                "department": emp["department"],
                "role": emp.get("role", ""),
                "status": emp.get("status", "active"),
                "lastSeen": emp.get("last_seen", "Just now"),
                "location": emp.get("location", "N/A"),
                "email": emp.get("email"),
                "is_inside": emp.get("is_inside", False),
                "profile_image": emp.get("profile_image"),
            }
            for emp in employees
        ],
        "total": len(employees),
    }

UPLOAD_DIR = "app/uploads/profiles"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/employees/{employee_id}/profile")
async def upload_employee_profile(
    employee_id: str,
    name: str = Form(...),
    department: str = Form(...),
    role: str = Form(...),
    location: str = Form("N/A"),
    email: str | None = Form(None),
    file: UploadFile = File(None),
    db = Depends(get_database)
):
    employee = await db.employees.find_one(
        {"employee_id": employee_id}
    )

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    profile_url = employee.get("profile_image")

    # 📸 Save image if uploaded
    if file:
        ext = file.filename.split(".")[-1]
        filename = f"{employee_id}.{ext}"
        file_path = os.path.join(UPLOAD_DIR, filename)

        with open(file_path, "wb") as f:
            f.write(await file.read())

        profile_url = f"/uploads/profiles/{filename}"

    await db.employees.update_one(
        {"employee_id": employee_id},
        {
            "$set": {
                "name": name,
                "department": department,
                "role": role,
                "location": location,
                "email": email,
                "profile_image": profile_url,
                "updated_at": datetime.utcnow(),
            }
        }
    )

    return {
        "success": True,
        "message": "Employee profile updated",
        "profile_image": profile_url,
    }