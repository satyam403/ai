from fastapi import Depends, HTTPException, Header, status
from bson import ObjectId

from app.utils.security import decode_token
from app.config.database import get_database


async def get_current_user(
    authorization: str = Header(None),
    db = Depends(get_database)
):
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing"
        )

    try:
        scheme, token = authorization.split(" ")
        if scheme.lower() != "bearer":
            raise ValueError("Invalid auth scheme")

        payload = decode_token(token)
        user_id = payload.get("user_id")

        if not user_id:
            raise ValueError("Invalid token payload")

        user = await db.users.find_one(
            {"_id": ObjectId(user_id)}
        )

        if not user or not user.get("is_active"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive"
            )

        return user

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
