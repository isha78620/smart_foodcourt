# from fastapi import APIRouter
# from app.db_config import db

# router = APIRouter(
#     prefix="/api/users",
#     tags=["Users"]
# )


# @router.get("/")
# def get_users():

#     users = list(db["users"].find({}))

#     for user in users:
#         user["_id"] = str(user["_id"])

#     return users


from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional
from bson import ObjectId
import bcrypt

from app.db_config import db
from app.security import require_roles

router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


# Only admins can access these endpoints
admin_required = Depends(require_roles("admin"))


class DeliveryPartnerCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    phone: str


@router.get("/")
def get_users(_: dict = admin_required):
    users = list(
        db["users"].find(
            {},
            {"password": 0}
        )
    )

    for user in users:
        user["_id"] = str(user["_id"])

    return users


@router.post("/delivery-partners")
def create_delivery_partner(
    partner: DeliveryPartnerCreate,
    _: dict = admin_required
):
    existing_user = db["users"].find_one({
        "email": partner.email
    })

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    hashed_password = bcrypt.hashpw(
        partner.password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    partner_data = {
        "name": partner.name,
        "email": partner.email,
        "password": hashed_password,
        "phone": partner.phone,
        "role": "delivery",
        "email_verified": True,
        "token_version": 0
    }

    result = db["users"].insert_one(partner_data)

    return {
        "success": True,
        "message": "Delivery partner created successfully",
        "partner_id": str(result.inserted_id)
    }


@router.get("/delivery-partners")
def get_delivery_partners(_: dict = admin_required):
    partners = list(
        db["users"].find(
            {"role": "delivery"},
            {
                "password": 0
            }
        )
    )

    for partner in partners:
        partner["_id"] = str(partner["_id"])

    return partners

class DeliveryPartnerPasswordUpdate(BaseModel):
    new_password: str


@router.put("/delivery-partners/{partner_id}/password")
def reset_delivery_partner_password(
    partner_id: str,
    data: DeliveryPartnerPasswordUpdate,
    _: dict = admin_required
):
    if not ObjectId.is_valid(partner_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid delivery partner ID"
        )

    if len(data.new_password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters"
        )

    partner = db["users"].find_one({
        "_id": ObjectId(partner_id),
        "role": "delivery"
    })

    if not partner:
        raise HTTPException(
            status_code=404,
            detail="Delivery partner not found"
        )

    hashed_password = bcrypt.hashpw(
        data.new_password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    db["users"].update_one(
        {"_id": ObjectId(partner_id)},
        {
            "$set": {"password": hashed_password},
            "$inc": {"token_version": 1}
        }
    )

    return {
        "success": True,
        "message": "Delivery partner password updated successfully"
    }