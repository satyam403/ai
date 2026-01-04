from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId

class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

class FaceEmbedding(BaseModel):
    embedding: List[float]
    image_url: Optional[str] = None
    registered_at: datetime = Field(default_factory=datetime.utcnow)

class Shift(BaseModel):
    start_time: str
    end_time: str

class LastSeen(BaseModel):
    timestamp: datetime
    camera: str
    location: str

class Employee(BaseModel):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    employee_id: str
    name: str
    email: EmailStr
    department: str
    designation: str
    phone_number: str
    face_embeddings: List[FaceEmbedding] = []
    deepstack_user_id: Optional[str] = None
    status: str = "active"
    shift: Optional[Shift] = None
    last_seen: Optional[LastSeen] = None
    is_inside: bool = False
    joined_date: datetime
    profile_image: Optional[str] = None
    metadata: Dict[str, Any] = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}