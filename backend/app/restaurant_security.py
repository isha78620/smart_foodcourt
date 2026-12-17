import os

from bson import ObjectId
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

from app.database import database


SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"

security = HTTPBearer(auto_error=False)


async def get_approved_restaurant(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Restaurant login required"
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        restaurant_id = payload.get("restaurant_id")

        if not restaurant_id or not ObjectId.is_valid(restaurant_id):
            raise HTTPException(
                status_code=401,
                detail="Invalid restaurant token"
            )

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired restaurant token"
        )

    restaurant = await database.restaurants.find_one(
        {"_id": ObjectId(restaurant_id)}
    )

    if not restaurant:
        raise HTTPException(
            status_code=401,
            detail="Restaurant account not found"
        )

    status = str(restaurant.get("status", "")).strip().lower()

    # Active is allowed for existing legacy accounts.
    if status not in ("approved", "active"):
        if status == "pending":
            message = "Your restaurant is waiting for admin approval."
        elif status == "rejected":
            message = "Your restaurant registration was rejected."
        else:
            message = "Your restaurant account is not approved."

        raise HTTPException(status_code=403, detail=message)

    return restaurant


async def verify_restaurant_path(
    restaurant_id: str,
    restaurant: dict = Depends(get_approved_restaurant)
):
    if str(restaurant["_id"]) != restaurant_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another restaurant's data."
        )

    return restaurant