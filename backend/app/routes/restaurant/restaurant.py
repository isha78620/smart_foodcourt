
import asyncio
import re
import time
import os
import bcrypt
import base64
import binascii

from fastapi.responses import Response

from collections import deque
from weakref import WeakKeyDictionary
from datetime import datetime, timezone, timedelta

from bson import ObjectId
from pymongo import ReturnDocument
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, EmailStr, Field
from jose import jwt

from app.db_config import restaurants_collection, db
from app.database import database
from app.routes.notifications import create_notification

from app.auth_helpers import (
    create_and_send_otp,
    verify_and_consume_otp,
    otp_collection,
    check_login_lock,
    record_failed_login,
    clear_login_attempts,
    create_login_captcha,
    verify_login_captcha
)

from app.models.restaurant.restaurant import (
    RestaurantRegister,
    RestaurantLogin,
    RestaurantEmailVerification,
    RestaurantResendVerification
)

from app.restaurant_security import (
    get_approved_restaurant,
    verify_restaurant_path
)

try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo


router = APIRouter(
    prefix="/api/restaurants",
    tags=["Restaurants"]
)


# ==========================================================
# JWT SETTINGS
# ==========================================================

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"

if not SECRET_KEY:
    raise ValueError("JWT_SECRET_KEY is missing in backend .env")


# ==========================================================
# COLLECTIONS
# ==========================================================

foods_collection = db["foods"]
orders_collection = db["orders"]
tables_collection = db["tables"]






# ==========================================================
# DATABASE PROJECTIONS
# ==========================================================

RESTAURANT_LOGIN_PROJECTION = {
    "_id": 1,
    "email": 1,
    "password": 1,
    "email_verified": 1,
    "status": 1,
    "restaurantName": 1,
}

RESTAURANT_DASHBOARD_PROJECTION = {
    "_id": 1,
    "restaurantName": 1,
    "ownerName": 1,
    "email": 1,
    "phone": 1,
    "address": 1,
    "theme": 1,
}

ORDER_SUMMARY_PROJECTION = {
    "_id": 1,
    "order_number": 1,
    "customer_id": 1,
    "customer_name": 1,
    "customer_email": 1,
    "phone": 1,
    "alternate_phone": 1,
    "delivery_type": 1,
    "delivery_address": 1,
    "table_number": 1,
    "items": 1,
    "payment_method": 1,
    "payment_status": 1,
    "order_status": 1,
    "restaurant_statuses": 1,
    "restaurant_orders": 1,
    "guest_count": 1,
    "number_of_people": 1,
    "created_at": 1,
}


# ==========================================================
# DASHBOARD CACHE
# ==========================================================

DASHBOARD_CACHE_TTL_SECONDS = 8.0

_dashboard_cache: dict[str, tuple[float, dict]] = {}


def invalidate_restaurant_dashboard_cache(
    restaurant_id: str
) -> None:

    _dashboard_cache.pop(restaurant_id, None)


# ==========================================================
# AUTH QUEUE
# ==========================================================

_auth_queue_locks: WeakKeyDictionary = WeakKeyDictionary()

_pending_auth_tickets: deque[int] = deque()

_auth_ticket_seq = 0


def _get_auth_queue_lock() -> asyncio.Lock:

    loop = asyncio.get_running_loop()

    lock = _auth_queue_locks.get(loop)

    if lock is None:
        lock = asyncio.Lock()
        _auth_queue_locks[loop] = lock

    return lock


async def _run_in_auth_queue(func, *args, **kwargs):
    """Run blocking PyMongo, bcrypt and SMTP work in a FIFO queue."""

    global _auth_ticket_seq

    _auth_ticket_seq += 1

    ticket = _auth_ticket_seq

    _pending_auth_tickets.append(ticket)

    lock = _get_auth_queue_lock()

    try:

        async with lock:

            if (
                _pending_auth_tickets
                and _pending_auth_tickets[0] == ticket
            ):
                _pending_auth_tickets.popleft()

            elif ticket in _pending_auth_tickets:
                _pending_auth_tickets.remove(ticket)

            return await asyncio.to_thread(
                func,
                *args,
                **kwargs
            )

    finally:

        if ticket in _pending_auth_tickets:
            _pending_auth_tickets.remove(ticket)


# ==========================================================
# PASSWORD HELPERS
# ==========================================================

def hash_restaurant_password(password: str) -> str:

    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


def verify_restaurant_password(
    plain_password: str,
    stored_password: object
) -> bool:

    if not plain_password or not stored_password:
        return False

    try:

        stored_bytes = (
            stored_password
            if isinstance(stored_password, bytes)
            else str(stored_password).encode("utf-8")
        )

        if stored_bytes.startswith(b"$2y$"):
            stored_bytes = b"$2b$" + stored_bytes[4:]

        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            stored_bytes
        )

    except (ValueError, TypeError):
        return False


def is_restaurant_email_verified(restaurant: dict) -> bool:

    verified = restaurant.get("email_verified")

    if isinstance(verified, bool):
        return verified

    return str(verified).strip().lower() == "true"


# ==========================================================
# MODELS
# ==========================================================

class RestaurantUpdate(BaseModel):
    restaurantName: str
    ownerName: str
    email: EmailStr
    phone: str
    address: str
    logo: str = ""
    theme: dict = Field(default_factory=dict)


class OrderStatusUpdate(BaseModel):
    status: str


class TableCreate(BaseModel):
    table_number: str
    capacity: int = Field(gt=0, le=50)
    notes: str = ""


class TableUpdate(BaseModel):
    table_number: str
    capacity: int = Field(gt=0, le=50)
    notes: str = ""


class TableStatusUpdate(BaseModel):
    status: str


# ==========================================================
# SETTINGS
# ==========================================================

ORDER_STATUS_FLOW = {
    "Placed": ["Accepted", "Rejected"],
    "Accepted": ["Preparing"],
    "Preparing": ["Ready"],
    "Ready": ["Completed"],
    "Completed": [],
    "Rejected": []
}

ALLOWED_TABLE_STATUSES = [
    "Available",
    "Reserved",
    "Cleaning"
]

TERMINAL_ORDER_STATUSES = [
    "completed",
    "delivered",
    "rejected",
    "cancelled"
]


# ==========================================================
# HELPER: CHECK RESTAURANT
# ==========================================================

def check_restaurant_exists(restaurant_id: str):

    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid restaurant ID"
        )

    restaurant = restaurants_collection.find_one({
        "_id": ObjectId(restaurant_id)
    })

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return restaurant


# ==========================================================
# HELPER: GET RESTAURANT ORDERS
# ==========================================================

def get_restaurant_orders(restaurant_id: str):

    restaurant_object_id = ObjectId(restaurant_id)

    restaurant_foods = list(
        foods_collection.find(
            {"restaurant_id": restaurant_id},
            {"_id": 1, "food_name": 1}
        )
    )

    food_ids = [
        str(food["_id"])
        for food in restaurant_foods
    ]

    food_names = {
        str(food["_id"]): food.get("food_name", "")
        for food in restaurant_foods
    }

    if not food_ids:
        return []

    food_object_ids = [
        ObjectId(food_id)
        for food_id in food_ids
        if ObjectId.is_valid(food_id)
    ]

    possible_orders = orders_collection.find(
        {
            "$or": [
                {
                    "restaurant_id": {
                        "$in": [restaurant_id, restaurant_object_id]
                    }
                },
                {
                    "restaurantId": {
                        "$in": [restaurant_id, restaurant_object_id]
                    }
                },
                {
                    "items.food_id": {
                        "$in": food_ids + food_object_ids
                    }
                }
            ]
        },
        ORDER_SUMMARY_PROJECTION
    ).sort("created_at", -1)

    restaurant_orders = []

    for order in possible_orders:

        restaurant_items = []

        for item in order.get("items", []):

            food_id = str(item.get("food_id", ""))

            if food_id not in food_ids:
                continue

            quantity = int(
                item.get("quantity", 1) or 1
            )

            price = float(
                item.get("price", 0) or 0
            )

            subtotal = float(
                item.get(
                    "subtotal",
                    price * quantity
                ) or 0
            )

            restaurant_items.append({
                "food_id": food_id,
                "name": item.get(
                    "name",
                    food_names.get(food_id, "Food")
                ),
                "category": item.get("category", ""),
                "price": price,
                "quantity": quantity,
                "subtotal": subtotal
            })

        if not restaurant_items:
            continue

        restaurant_total = sum(
            item["subtotal"]
            for item in restaurant_items
        )

        total_items = sum(
            item["quantity"]
            for item in restaurant_items
        )

        created_at = order.get("created_at")

        if isinstance(created_at, datetime):
            created_at = created_at.isoformat()

        restaurant_statuses = order.get(
            "restaurant_statuses",
            {}
        )

        if not isinstance(restaurant_statuses, dict):
            restaurant_statuses = {}

        embedded_restaurant_status = next(
    (
        item.get("order_status") or item.get("status")
        for item in order.get("restaurant_orders", [])
        if str(item.get("restaurant_id", "")) == restaurant_id
    ),
    None
)

        restaurant_status = restaurant_statuses.get(
            restaurant_id,
            embedded_restaurant_status or order.get("order_status", "Placed")
        )

        if str(restaurant_status).strip().lower() == "pending":
            restaurant_status = "Placed"

        restaurant_orders.append({
            "_id": str(order["_id"]),
            "order_number": order.get("order_number", ""),
            "customer_id": str(order.get("customer_id", "")),
            "customer_name": order.get(
                "customer_name",
                "Customer"
            ),
            "customer_email": order.get("customer_email", ""),
            "phone": order.get("phone", ""),
            "alternate_phone": order.get("alternate_phone", ""),
            "delivery_type": order.get("delivery_type", ""),
            "delivery_address": order.get(
                "delivery_address",
                {}
            ),
            "table_number": order.get("table_number", ""),
            "items": restaurant_items,
            "total_items": total_items,
            "total_price": restaurant_total,
            "restaurant_total": restaurant_total,
            "payment_method": order.get("payment_method", ""),
            "payment_status": order.get(
                "payment_status",
                "Pending"
            ),
            "order_status": restaurant_status,
            "restaurant_status": restaurant_status,
            "created_at": created_at
        })

    return restaurant_orders


# ==========================================================
# HELPER: CHECK TODAY'S DATE IN INDIA
# ==========================================================

def is_today_order(order):

    created_at = order.get("created_at")

    if not created_at:
        return False

    if isinstance(created_at, str):

        try:
            created_at = datetime.fromisoformat(
                created_at.replace("Z", "+00:00")
            )

        except ValueError:
            return False

    if not isinstance(created_at, datetime):
        return False

    if created_at.tzinfo is None:
        created_at = created_at.replace(
            tzinfo=timezone.utc
        )

    india_timezone = ZoneInfo("Asia/Kolkata")

    order_date = created_at.astimezone(
        india_timezone
    ).date()

    today = datetime.now(
        india_timezone
    ).date()

    return order_date == today


# ==========================================================
# HELPER: CONVERT DATETIME
# ==========================================================

def parse_table_datetime(value):

    if isinstance(value, str):

        try:
            value = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

        except ValueError:
            return None

    if not isinstance(value, datetime):
        return None

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value


# ==========================================================
# HELPER: GET SHARED TABLE ORDERS
# ==========================================================

def get_table_order_details(
    table_number: str,
    last_cleared_at=None
):

    baseline = parse_table_datetime(last_cleared_at)

    dine_in_orders = orders_collection.find({
        "delivery_type": {
            "$regex": "^dine_in$",
            "$options": "i"
        },
        "table_number": table_number
    }).sort("created_at", -1)

    table_orders = []

    for order in dine_in_orders:

        restaurant_statuses = order.get(
            "restaurant_statuses",
            {}
        )
        if not isinstance(restaurant_statuses, dict):
            restaurant_statuses = {}

        order_restaurant_ids = set()
        order_items = []

        for item in order.get("items", []):

            food_id = str(item.get("food_id", ""))

            try:

                food = foods_collection.find_one({
                    "_id": ObjectId(food_id)
                })

                if food:

                    restaurant_id = str(
                        food.get("restaurant_id", "")
                    )

                    if restaurant_id:
                        order_restaurant_ids.add(
                            restaurant_id
                        )

            except Exception:
                pass

            order_items.append({
                "name": item.get("name", "Food"),
                "quantity": int(
                    item.get("quantity", 1) or 1
                )
            })

        statuses = []

        if order_restaurant_ids:

            for rid in order_restaurant_ids:

                embedded_status = next(
                    (
                        item.get("status")
                        for item in order.get("restaurant_orders", [])
                        if str(item.get("restaurant_id", "")) == rid
                    ),
                    None
                )

                status = restaurant_statuses.get(
                    rid,
                    embedded_status or order.get("order_status", "Placed")
                )

                statuses.append(
                    str(status).strip().lower()
                )

        else:

            statuses.append(
                str(
                    order.get("order_status", "Placed")
                ).strip().lower()
            )

        if all(
            status in ["rejected", "cancelled"]
            for status in statuses
        ):
            continue

        created_at = parse_table_datetime(
            order.get("created_at")
        )

        is_after_last_clear = (
            baseline is None
            or created_at is None
            or created_at > baseline
        )

        has_unfinished_order = any(
            status not in TERMINAL_ORDER_STATUSES
            for status in statuses
        )

        if not is_after_last_clear and not has_unfinished_order:
            continue

        can_clear = all(
            status in TERMINAL_ORDER_STATUSES
            for status in statuses
        )

        created_at_value = order.get("created_at")

        if isinstance(created_at_value, datetime):
            created_at_value = created_at_value.isoformat()

        display_status = ", ".join(
            status.title()
            for status in sorted(set(statuses))
        )

        table_orders.append({
            "order_id": str(order["_id"]),
            "order_number": order.get("order_number", ""),
            "customer_name": order.get(
                "customer_name",
                "Customer"
            ),
            "phone": order.get("phone", ""),
            "order_status": display_status,
            "items": order_items,
            "created_at": created_at_value,
            "can_clear": can_clear
        })

    return table_orders


# ==========================================================
# REGISTER RESTAURANT
# ==========================================================


@router.post("/register")
async def register_restaurant(data: RestaurantRegister):

    if data.password != data.confirmPassword:
        raise HTTPException(
            status_code=400,
            detail="Passwords do not match"
        )

    if len(data.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters"
        )

    if len(data.password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=400,
            detail="Password is too long"
        )

    email = str(data.email).strip().lower()

    existing_restaurant = await _run_in_auth_queue(
        restaurants_collection.find_one,
        {
            "email": {
                "$regex": f"^{re.escape(email)}$",
                "$options": "i"
            }
        },
        {"_id": 1}
    )

    if existing_restaurant:
        raise HTTPException(
            status_code=400,
            detail="Restaurant with this email already exists"
        )

    if len(data.logo or "") > 3 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Restaurant logo is too large"
        )

    hashed_password = await _run_in_auth_queue(
        hash_restaurant_password,
        data.password
    )

    restaurant_data = {
        "restaurantName": data.restaurantName.strip(),
        "ownerName": data.ownerName.strip(),
        "email": email,
        "phone": data.phone.strip(),
        "password": hashed_password,
        "address": data.address.strip(),
        "logo": data.logo or "",
        "theme": data.theme,
        "status": "Pending",
        "email_verified": False,
        "created_at": datetime.now(timezone.utc)
    }

    try:
        await _run_in_auth_queue(
            create_and_send_otp,
            email,
            "restaurant_signup",
            restaurant_data
        )

    except ValueError as error:
        raise HTTPException(
            status_code=429,
            detail=str(error)
        )

    except Exception as error:
        print("RESTAURANT SIGNUP EMAIL ERROR:", str(error))
        raise HTTPException(
            status_code=500,
            detail="Unable to send restaurant verification email."
        )

    return {
        "success": True,
        "message": "Restaurant verification OTP sent to your email.",
        "email": email,
        "verification_required": True,
        "next_page": "/restaurant/verify-email"
    }

# ==========================================================
# VERIFY RESTAURANT EMAIL
# ==========================================================

@router.post("/verify-email")
async def verify_restaurant_email(
    data: RestaurantEmailVerification
):

    email = str(data.email).strip().lower()

    def _verify_and_insert():

        restaurant_data = verify_and_consume_otp(
            email,
            data.otp,
            purpose="restaurant_signup"
        )

        if not restaurant_data:

            raise HTTPException(
                status_code=400,
                detail="Invalid or expired OTP. Please request a new OTP."
            )

        existing_restaurant = restaurants_collection.find_one(
            {
                "email": {
                    "$regex": f"^{re.escape(email)}$",
                    "$options": "i"
                }
            },
            {"_id": 1}
        )

        if existing_restaurant:

            raise HTTPException(
                status_code=400,
                detail="This restaurant email is already registered."
            )

        restaurant_data["email_verified"] = True

        restaurant_data["email_verified_at"] = (
            datetime.now(timezone.utc)
        )

        restaurant_data["status"] = "Pending"

        result = restaurants_collection.insert_one(
            restaurant_data
        )

        return (
            result.inserted_id,
            restaurant_data.get(
                "restaurantName",
                "New Restaurant"
            )
        )

    inserted_id, restaurant_name = await _run_in_auth_queue(
        _verify_and_insert
    )

    # Notify all administrators.
    try:

        admin_cursor = database.users.find({
            "role": {
                "$regex": "^admin$",
                "$options": "i"
            }
        })

        async for admin in admin_cursor:

            await create_notification(
                recipient_id=str(admin["_id"]),
                recipient_role="admin",
                title="New Restaurant Registration",
                message=(
                    f"{restaurant_name} has verified its email "
                    "and is waiting for your approval."
                ),
                notification_type="restaurant_approval",
                related_id=str(inserted_id)
            )

    except Exception as error:

        print(
            "ADMIN RESTAURANT NOTIFICATION ERROR:",
            str(error)
        )

    return {
        "success": True,
        "message": (
            "Email verified successfully. "
            "Your restaurant is waiting for admin approval."
        ),
        "restaurant_id": str(inserted_id),
        "restaurantName": restaurant_name,
        "status": "Pending",
        "next_page": "/login"
    }


# ==========================================================
# RESEND RESTAURANT VERIFICATION
# ==========================================================

@router.post("/resend-verification")
async def resend_restaurant_verification(
    data: RestaurantResendVerification
):

    email = str(data.email).strip().lower()

    def _lookup_and_resend():

        existing = restaurants_collection.find_one(
            {
                "email": {
                    "$regex": f"^{re.escape(email)}$",
                    "$options": "i"
                }
            },
            {"_id": 1}
        )

        if existing:

            raise HTTPException(
                status_code=400,
                detail="This restaurant email is already registered."
            )

        pending = otp_collection.find_one({
            "email": email,
            "purpose": "restaurant_signup"
        })

        if not pending or not pending.get("extra_data"):

            raise HTTPException(
                status_code=404,
                detail="Restaurant registration not found. Please register again."
            )

        create_and_send_otp(
            email,
            purpose="restaurant_signup",
            extra_data=pending["extra_data"]
        )

    try:

        await _run_in_auth_queue(
            _lookup_and_resend
        )

    except HTTPException:
        raise

    except ValueError as error:

        raise HTTPException(
            status_code=429,
            detail=str(error)
        )

    except Exception as error:

        print(
            "RESTAURANT RESEND OTP ERROR:",
            str(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to resend restaurant verification OTP."
        )

    return {
        "success": True,
        "message": "A new restaurant verification OTP has been sent."
    }

@router.get("/login-captcha")
async def get_restaurant_login_captcha():
    return await _run_in_auth_queue(
        create_login_captcha
    )
# ==========================================================
# LOGIN RESTAURANT
# ==========================================================



@router.post("/login")
async def login_restaurant(data: RestaurantLogin):

    # 1. VERIFY CAPTCHA
    captcha_valid = await _run_in_auth_queue(
        verify_login_captcha,
        data.captcha_id,
        data.captcha_answer
    )

    if not captcha_valid:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired CAPTCHA. Please try again."
        )

    email = str(data.email).strip().lower()

    # 2. CHECK LOGIN LOCK
    remaining = await _run_in_auth_queue(
        check_login_lock,
        email,
        "restaurant"
    )

    if remaining > 0:
        raise HTTPException(
            status_code=429,
            detail=(
                "Too many failed login attempts. "
                f"Try again in {remaining} seconds."
            )
        )

    # 3. FIND RESTAURANT AND VERIFY PASSWORD
    def _authenticate_restaurant():

        restaurant = restaurants_collection.find_one(
            {
                "email": {
                    "$regex": f"^{re.escape(email)}$",
                    "$options": "i"
                }
            },
            RESTAURANT_LOGIN_PROJECTION
        )

        if not restaurant:
            return None, False

        password_correct = verify_restaurant_password(
            data.password,
            restaurant.get("password", "")
        )

        return restaurant, password_correct

    restaurant, password_correct = await _run_in_auth_queue(
        _authenticate_restaurant
    )

    # 4. VERIFY PASSWORD
    if not restaurant or not password_correct:

        lock_seconds = await _run_in_auth_queue(
            record_failed_login,
            email,
            "restaurant"
        )

        if lock_seconds:
            raise HTTPException(
                status_code=429,
                detail=(
                    "3 failed login attempts. "
                    "Your restaurant login is locked for 2 minutes."
                )
            )

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    # 5. VERIFY EMAIL
    if not is_restaurant_email_verified(restaurant):
        raise HTTPException(
            status_code=403,
            detail="Please verify your restaurant email before logging in."
        )

    # 6. VERIFY ADMIN APPROVAL
    restaurant_status = str(
        restaurant.get("status", "")
    ).strip().lower()

    if restaurant_status not in ("approved", "active"):

        if restaurant_status == "pending":
            message = (
                "Your restaurant is waiting for admin approval."
            )

        elif restaurant_status == "rejected":
            message = (
                "Your restaurant registration has been rejected. "
                "Please contact the administrator."
            )

        else:
            message = "Your restaurant account is not approved."

        raise HTTPException(
            status_code=403,
            detail=message
        )

    # 7. CLEAR FAILED LOGIN ATTEMPTS
    await _run_in_auth_queue(
        clear_login_attempts,
        email,
        "restaurant"
    )

    # 8. GENERATE JWT TOKEN
    restaurant_id = str(restaurant["_id"])

    expiry_minutes = (
        30 * 24 * 60
        if data.remember_me
        else 24 * 60
    )

    token_data = {
        "restaurant_id": restaurant_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(
            minutes=expiry_minutes
        )
    }

    token = jwt.encode(
        token_data,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return {
        "success": True,
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "restaurant_id": restaurant_id,
        "restaurantName": restaurant.get("restaurantName", ""),
        "email": email,
        "next_page": "/restaurant/dashboard"
    }

# ==========================================================
# RESTAURANT DASHBOARD HELPER
# ==========================================================

def _build_restaurant_dashboard_sync(
    restaurant_id: str
) -> dict:

    restaurant = restaurants_collection.find_one(
        {"_id": ObjectId(restaurant_id)},
        RESTAURANT_DASHBOARD_PROJECTION
    )

    if not restaurant:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    all_orders = get_restaurant_orders(
        restaurant_id
    )

    today_orders = [
        order
        for order in all_orders
        if is_today_order(order)
    ]

    completed_statuses = [
        "completed",
        "delivered"
    ]

    cancelled_statuses = [
        "cancelled",
        "rejected"
    ]

    completed_orders = [
        order
        for order in all_orders
        if order["order_status"].lower()
        in completed_statuses
    ]

    pending_orders = [
        order
        for order in all_orders
        if order["order_status"].lower()
        not in completed_statuses + cancelled_statuses
    ]

    today_revenue = sum(
        order["restaurant_total"]
        for order in today_orders
        if order["order_status"].lower()
        not in cancelled_statuses
    )

    food_totals: dict[str, dict] = {}

    for order in all_orders:

        if order["order_status"].lower() in cancelled_statuses:
            continue

        for item in order.get("items", []):

            food_name = item.get("name") or "Food"

            entry = food_totals.setdefault(
                food_name,
                {
                    "name": food_name,
                    "quantity": 0,
                    "revenue": 0.0
                }
            )

            entry["quantity"] += int(
                item.get("quantity", 0) or 0
            )

            entry["revenue"] += float(
                item.get("subtotal", 0) or 0
            )

    popular_food = sorted(
        food_totals.values(),
        key=lambda item: (
            -item["quantity"],
            -item["revenue"]
        )
    )[:5]

    return {
        "restaurant_id": restaurant_id,
        "restaurantName": restaurant.get(
            "restaurantName",
            "Restaurant"
        ),
        "ownerName": restaurant.get("ownerName", ""),
        "email": restaurant.get("email", ""),
        "phone": restaurant.get("phone", ""),
        "address": restaurant.get("address", ""),
        "theme": restaurant.get("theme", {}),
        "logo_url": (
            f"/api/restaurants/{restaurant_id}/image"
        ),
        "todayOrders": len(today_orders),
        "pendingOrders": len(pending_orders),
        "completedOrders": len(completed_orders),
        "todayRevenue": today_revenue,
        "recentOrders": all_orders[:10],
        "popularFood": popular_food
    }


# ==========================================================
# RESTAURANT DASHBOARD
# ==========================================================

@router.get("/{restaurant_id}/dashboard")
async def get_restaurant_dashboard(
    restaurant_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):

    now = time.monotonic()

    cached = _dashboard_cache.get(restaurant_id)

    if cached and now < cached[0]:
        return cached[1]

    payload = await _run_in_auth_queue(
        _build_restaurant_dashboard_sync,
        restaurant_id
    )

    _dashboard_cache[restaurant_id] = (
        time.monotonic() + DASHBOARD_CACHE_TTL_SECONDS,
        payload
    )

    return payload


# ==========================================================
# GET ALL RESTAURANT ORDERS
# ==========================================================

@router.get("/{restaurant_id}/orders")
async def get_restaurant_order_list(
    restaurant_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):

    def _load_orders():

        check_restaurant_exists(restaurant_id)

        return get_restaurant_orders(restaurant_id)

    orders = await _run_in_auth_queue(
        _load_orders
    )

    return {
        "restaurant_id": restaurant_id,
        "total_orders": len(orders),
        "orders": orders
    }


# ==========================================================
# UPDATE RESTAURANT ORDER STATUS
# ==========================================================

@router.put("/{restaurant_id}/orders/{order_id}/status")
async def update_restaurant_order_status(
    restaurant_id: str,
    order_id: str,
    data: OrderStatusUpdate,
    restaurant: dict = Depends(verify_restaurant_path)
):

    if not ObjectId.is_valid(order_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid order ID"
        )

    order_object_id = ObjectId(order_id)

    order = orders_collection.find_one({
        "_id": order_object_id
    })

    if not order:

        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # VERIFY RESTAURANT OWNS THIS ORDER

    restaurant_owns_order = False

    for item in order.get("items", []):

        food_id = str(item.get("food_id", ""))

        if not ObjectId.is_valid(food_id):
            continue

        food = foods_collection.find_one({
            "_id": ObjectId(food_id)
        })

        if (
            food
            and str(food.get("restaurant_id", "")) == restaurant_id
        ):

            restaurant_owns_order = True
            break

    if not restaurant_owns_order:

        raise HTTPException(
            status_code=403,
            detail="This order does not belong to your restaurant"
        )

    # VALIDATE STATUS TRANSITION

    restaurant_statuses = order.get(
        "restaurant_statuses",
        {}
    )

    current_status = restaurant_statuses.get(
        restaurant_id,
        order.get("order_status", "Placed")
    )

    current_status = str(
        current_status
    ).strip().title()

    new_status = data.status.strip().title()

    if current_status == "Pending":
        current_status = "Placed"

    if new_status not in ORDER_STATUS_FLOW:

        raise HTTPException(
            status_code=400,
            detail="Invalid order status"
        )

    allowed_statuses = ORDER_STATUS_FLOW.get(
        current_status,
        []
    )

    if new_status not in allowed_statuses:

        raise HTTPException(
            status_code=400,
            detail=(
                f"Cannot change status from "
                f"{current_status} to {new_status}"
            )
        )

    # GET ALL RESTAURANTS IN THIS ORDER

    order_restaurant_ids = set()

    for item in order.get("items", []):

        food_id = str(item.get("food_id", ""))

        if not ObjectId.is_valid(food_id):
            continue

        food = foods_collection.find_one({
            "_id": ObjectId(food_id)
        })

        if food:

            order_restaurant_ids.add(
                str(food.get("restaurant_id", ""))
            )

    # SAVE RESTAURANT STATUS

    
    # SAVE RESTAURANT STATUS IN BOTH LOCATIONS

    update_fields = {
        f"restaurant_statuses.{restaurant_id}": new_status,
        "restaurant_orders.$[restaurant].order_status": new_status,
        "restaurant_orders.$[restaurant].status": new_status
    }

    if len(order_restaurant_ids) == 1:
        update_fields["order_status"] = new_status

    result = orders_collection.update_one(
        {"_id": order_object_id},
        {"$set": update_fields},
        array_filters=[
            {"restaurant.restaurant_id": restaurant_id}
        ]
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    updated_order = orders_collection.find_one({
        "_id": order_object_id
    })

    saved_status = updated_order.get(
        "restaurant_statuses", {}
    ).get(restaurant_id)

    embedded_status = next(
        (
            item.get("order_status")
            for item in updated_order.get("restaurant_orders", [])
            if str(item.get("restaurant_id", "")) == restaurant_id
        ),
        None
    )

    if saved_status != new_status or embedded_status != new_status:
        raise HTTPException(
            status_code=500,
            detail=(
                f"Status verification failed. "
                f"Restaurant status: {saved_status}, "
                f"Embedded status: {embedded_status}"
            )
        )

    invalidate_restaurant_dashboard_cache(restaurant_id)

    # SEND CUSTOMER NOTIFICATION

    notification_messages = {
        "Accepted": (
            "Order Accepted",
            "The restaurant has accepted your order."
        ),
        "Preparing": (
            "Food Preparation Started",
            "The restaurant has started preparing your food."
        ),
        "Ready": (
            "Your Food Is Ready!",
            "Your order is ready."
        ),
        "Completed": (
            "Order Completed",
            "The restaurant has completed your order."
        ),
        "Rejected": (
            "Order Rejected",
            "Unfortunately, the restaurant has rejected your order."
        )
    }

    notification = notification_messages.get(
        new_status
    )

    if notification and order.get("customer_id"):

        try:

            await create_notification(
                recipient_id=str(order["customer_id"]),
                recipient_role="customer",
                title=notification[0],
                message=(
                    f"{notification[1]} "
                    f"Order: {order.get('order_number', '')}"
                ),
                notification_type="order",
                related_id=order_id
            )

        except Exception as error:

            print(
                "Restaurant order notification error:",
                str(error)
            )

    return {
        "success": True,
        "message": "Order status saved successfully",
        "order_id": order_id,
        "restaurant_id": restaurant_id,
        "previous_status": current_status,
        "new_status": saved_status,
        "overall_status": updated_order.get("order_status")
    }


# ==========================================================
# RESTAURANT CONFIRM DINE-IN COD PAYMENT AND ALLOCATE TABLE
# ==========================================================

@router.post("/{restaurant_id}/orders/{order_id}/confirm-cod-payment")
async def restaurant_confirm_cod_payment(
    restaurant_id: str,
    order_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):
    table_id = None
    table_claimed = False
    order_object_id = None
    order = None

    try:
        if not ObjectId.is_valid(order_id):
            raise HTTPException(
                status_code=400,
                detail="Invalid order ID"
            )

        order_object_id = ObjectId(order_id)

        order = orders_collection.find_one({
            "_id": order_object_id
        })

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        # Verify this restaurant owns at least one item.
        order_restaurant_ids = set()
        restaurant_owns_order = False

        for item in order.get("items", []):
            food_id = str(item.get("food_id", ""))

            if not ObjectId.is_valid(food_id):
                continue

            food = foods_collection.find_one({
                "_id": ObjectId(food_id)
            })

            if not food:
                continue

            food_restaurant_id = str(
                food.get("restaurant_id", "")
            )

            if food_restaurant_id:
                order_restaurant_ids.add(food_restaurant_id)

            if food_restaurant_id == restaurant_id:
                restaurant_owns_order = True

        if not restaurant_owns_order:
            raise HTTPException(
                status_code=403,
                detail="This order does not belong to your restaurant"
            )

        # Only Dine In orders.
        if str(order.get("delivery_type", "")).lower().strip() != "dine_in":
            raise HTTPException(
                status_code=400,
                detail="This action is only for Dine In orders"
            )

        # Only COD orders.
        payment_method = str(
            order.get("payment_method", "")
        ).lower().strip()

        if payment_method not in ["cash on delivery", "cod"]:
            raise HTTPException(
                status_code=400,
                detail="This order is not a Cash on Delivery order"
            )

        # Ensure every restaurant in a shared order has completed its work.
        restaurant_statuses = order.get("restaurant_statuses", {})
        if not isinstance(restaurant_statuses, dict):
            restaurant_statuses = {}

        overall_status = str(
            order.get("order_status", "")
        ).strip().lower()

        for rid in order_restaurant_ids:
            status = str(
                restaurant_statuses.get(rid, overall_status)
            ).strip().lower()

            if status != "completed":
                raise HTTPException(
                    status_code=400,
                    detail="All restaurants must complete their orders before payment confirmation"
                )

        guest_count = order.get("guest_count")

        if guest_count is None:
            guest_count = order.get("number_of_people")

        try:
            guest_count = int(guest_count)
        except (TypeError, ValueError):
            guest_count = 0

        if guest_count < 1 or guest_count > 50:
            raise HTTPException(
                status_code=400,
                detail="Invalid guest count for table allocation"
            )

        # Already paid and allocated.
        if (
            str(order.get("payment_status", "")).lower() == "paid"
            and order.get("table_id")
            and order.get("table_number")
        ):
            return {
                "success": True,
                "message": "Payment is already confirmed and table is assigned",
                "payment_status": "Paid",
                "table_id": str(order["table_id"]),
                "table_number": order["table_number"],
                "table_allocation_status": "Allocated"
            }

        # Atomically confirm payment and acquire the allocation lock.
        # This prevents concurrent requests from resetting the allocation
        # state and assigning different tables to the same order.
        locked_order = orders_collection.find_one_and_update(
            {
                "_id": order_object_id,
                "table_allocation_status": {
                    "$in": [
                        None,
                        "Pending",
                        "NeedsManualAllocation"
                    ]
                },
                "table_id": None
            },
            {
                "$set": {
                    "payment_status": "Paid",
                    "payment_confirmed_at": datetime.now(timezone.utc),
                    "table_allocation_status": "Allocating"
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not locked_order:
            latest_order = orders_collection.find_one({
                "_id": order_object_id
            })

            if latest_order and latest_order.get("table_number"):
                return {
                    "success": True,
                    "message": "Table is already assigned",
                    "payment_status": latest_order.get("payment_status"),
                    "table_id": str(latest_order.get("table_id")),
                    "table_number": latest_order.get("table_number"),
                    "table_allocation_status": latest_order.get(
                        "table_allocation_status"
                    )
                }

            raise HTTPException(
                status_code=409,
                detail="Table allocation is already in progress. Please refresh and try again."
            )

        # Find the smallest available table that fits the guest count.
        available_tables = list(
            tables_collection.find({
                "manual_status": "Available",
                "capacity": {"$gte": guest_count}
            }).sort([
                ("capacity", 1),
                ("table_number_key", 1)
            ]).limit(500)
        )

        customer_id = (
            order.get("customer_id")
            or order.get("user_id")
            or order.get("customer")
        )

        claimed_table = None

        # Claim a table atomically.
        for table in available_tables:
            claimed_table = tables_collection.find_one_and_update(
                {
                    "_id": table["_id"],
                    "manual_status": "Available"
                },
                {
                    "$set": {
                        "manual_status": "Occupied",
                        "reserved_order_number": order.get("order_number"),
                        "reserved_customer_id": (
                            str(customer_id) if customer_id else None
                        ),
                        "occupied_at": datetime.now(timezone.utc)
                    }
                },
                return_document=ReturnDocument.AFTER
            )

            if claimed_table:
                table_id = claimed_table["_id"]
                table_claimed = True
                break

        # Payment is successful even if no suitable table is available.
        if not table_claimed:
            orders_collection.update_one(
                {"_id": order_object_id},
                {
                    "$set": {
                        "payment_status": "Paid",
                        "table_allocation_status": "NeedsManualAllocation"
                    }
                }
            )

            return {
                "success": True,
                "message": "Payment confirmed, but no suitable table is available. Please assign a table manually.",
                "payment_status": "Paid",
                "table_allocation_status": "NeedsManualAllocation",
                "table_number": None
            }

        # Save table allocation in the same order.
        updated_order = orders_collection.find_one_and_update(
            {
                "_id": order_object_id,
                "table_allocation_status": "Allocating"
            },
            {
                "$set": {
                    "table_id": str(table_id),
                    "table_number": claimed_table.get("table_number"),
                    "table_allocation_status": "Allocated",
                    "payment_status": "Paid"
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not updated_order:
            raise Exception("Unable to save table allocation")

        invalidate_restaurant_dashboard_cache(restaurant_id)

        return {
            "success": True,
            "message": "Cash payment confirmed and table allocated successfully",
            "payment_status": "Paid",
            "table_allocation_status": "Allocated",
            "table_id": str(table_id),
            "table_number": updated_order.get("table_number"),
            "guest_count": guest_count
        }

    except HTTPException:
        raise

    except Exception as error:
        print("Restaurant COD payment error:", str(error))

        # Release the table if saving allocation failed.
        if table_claimed and table_id and order:
            tables_collection.update_one(
                {
                    "_id": table_id,
                    "reserved_order_number": order.get("order_number")
                },
                {
                    "$set": {
                        "manual_status": "Available"
                    },
                    "$unset": {
                        "reserved_order_number": "",
                        "reserved_customer_id": "",
                        "occupied_at": ""
                    }
                }
            )

        # Keep payment confirmed, but allow allocation to be retried.
        if order_object_id:
            orders_collection.update_one(
                {
                    "_id": order_object_id,
                    "table_allocation_status": "Allocating"
                },
                {
                    "$set": {
                        "payment_status": "Paid",
                        "table_allocation_status": "NeedsManualAllocation"
                    }
                }
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to confirm payment and allocate table"
        )


# ==========================================================
# RESTAURANT CONFIRM TAKE AWAY COD PAYMENT
# ==========================================================

@router.post("/{restaurant_id}/orders/{order_id}/confirm-takeaway-cod-payment")
async def restaurant_confirm_takeaway_cod_payment(
    restaurant_id: str,
    order_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):
    if not ObjectId.is_valid(order_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid order ID"
        )

    order_object_id = ObjectId(order_id)

    order = orders_collection.find_one({
        "_id": order_object_id
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # Verify that this restaurant owns at least one item.
    order_restaurant_ids = set()
    restaurant_owns_order = False

    for item in order.get("items", []):
        food_id = str(item.get("food_id", ""))

        if not ObjectId.is_valid(food_id):
            continue

        food = foods_collection.find_one({
            "_id": ObjectId(food_id)
        })

        if not food:
            continue

        food_restaurant_id = str(
            food.get("restaurant_id", "")
        )

        if food_restaurant_id:
            order_restaurant_ids.add(food_restaurant_id)

        if food_restaurant_id == restaurant_id:
            restaurant_owns_order = True

    if not restaurant_owns_order:
        raise HTTPException(
            status_code=403,
            detail="This order does not belong to your restaurant"
        )

    # Only Take Away orders.
    delivery_type = str(
        order.get("delivery_type", "")
    ).strip().lower()

    if delivery_type != "take_away":
        raise HTTPException(
            status_code=400,
            detail="This action is only for Take Away orders"
        )

    # Only COD orders.
    payment_method = str(
        order.get("payment_method", "")
    ).strip().lower()

    if payment_method not in ["cash on delivery", "cod"]:
        raise HTTPException(
            status_code=400,
            detail="This order is not a Cash on Delivery order"
        )

    # Every restaurant in a shared order must complete its work.
    restaurant_statuses = order.get(
        "restaurant_statuses",
        {}
    )

    if not isinstance(restaurant_statuses, dict):
        restaurant_statuses = {}

    overall_status = str(
        order.get("order_status", "")
    ).strip().lower()

    for rid in order_restaurant_ids:
        status = str(
            restaurant_statuses.get(rid, overall_status)
        ).strip().lower()

        if status != "completed":
            raise HTTPException(
                status_code=400,
                detail="All restaurants must complete their orders before payment confirmation"
            )

    # Do not confirm payment twice.
    if str(order.get("payment_status", "")).strip().lower() == "paid":
        return {
            "success": True,
            "message": "Take Away cash payment is already confirmed",
            "payment_status": "Paid"
        }

    # Atomically update payment status.
    result = orders_collection.update_one(
        {
            "_id": order_object_id,
            "payment_status": {"$ne": "Paid"}
        },
        {
            "$set": {
                "payment_status": "Paid",
                "payment_confirmed_at": datetime.now(timezone.utc)
            }
        }
    )

    if result.modified_count == 0:
        latest_order = orders_collection.find_one({
            "_id": order_object_id
        })

        if (
            latest_order
            and str(latest_order.get("payment_status", "")).lower() == "paid"
        ):
            return {
                "success": True,
                "message": "Take Away cash payment is already confirmed",
                "payment_status": "Paid"
            }

        raise HTTPException(
            status_code=409,
            detail="Payment could not be confirmed. Please refresh and try again."
        )

    invalidate_restaurant_dashboard_cache(restaurant_id)

    return {
        "success": True,
        "message": "Take Away cash payment confirmed successfully",
        "payment_status": "Paid",
        "order_id": order_id
    }

# ==========================================================
# GET RESTAURANT DETAILS
# ==========================================================

@router.get("/{restaurant_id}")
async def get_restaurant(
    restaurant_id: str,
    lite: bool = Query(False),
    restaurant: dict = Depends(verify_restaurant_path)
):

    projection = (
        RESTAURANT_DASHBOARD_PROJECTION
        if lite
        else None
    )

    restaurant_data = await _run_in_auth_queue(
        restaurants_collection.find_one,
        {"_id": ObjectId(restaurant_id)},
        projection
    )

    if not restaurant_data:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return {
        "restaurant_id": str(restaurant_data["_id"]),
        "restaurantName": restaurant_data["restaurantName"],
        "ownerName": restaurant_data.get("ownerName", ""),
        "email": restaurant_data["email"],
        "phone": restaurant_data["phone"],
        "address": restaurant_data.get("address", ""),
        "logo": (
            f"/api/restaurants/{restaurant_id}/image"
            if lite
            else restaurant_data.get("logo", "")
        ),
        "theme": restaurant_data.get("theme", {})
    }


# ==========================================================
# UPDATE RESTAURANT PROFILE
# ==========================================================

@router.put("/{restaurant_id}")
async def update_restaurant(
    restaurant_id: str,
    data: RestaurantUpdate,
    restaurant: dict = Depends(verify_restaurant_path)
):

    restaurant_object_id = ObjectId(restaurant_id)

    restaurant_data = restaurants_collection.find_one({
        "_id": restaurant_object_id
    })

    if not restaurant_data:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    email = str(data.email).strip().lower()

    existing_email = restaurants_collection.find_one({
        "email": {
            "$regex": f"^{re.escape(email)}$",
            "$options": "i"
        },
        "_id": {"$ne": restaurant_object_id}
    })

    if existing_email:

        raise HTTPException(
            status_code=400,
            detail="This email is already used by another restaurant"
        )

    if len(data.logo or "") > 3 * 1024 * 1024:

        raise HTTPException(
            status_code=400,
            detail="Restaurant logo is too large"
        )

    logo_value = data.logo or ""

    if logo_value.startswith(
        f"/api/restaurants/{restaurant_id}/image"
    ):

        logo_value = restaurant_data.get("logo", "")

    updated_data = {
        "restaurantName": data.restaurantName.strip(),
        "ownerName": data.ownerName.strip(),
        "email": email,
        "phone": data.phone.strip(),
        "address": data.address.strip(),
        "logo": logo_value,
        "theme": data.theme
    }

    restaurants_collection.update_one(
        {"_id": restaurant_object_id},
        {"$set": updated_data}
    )

    invalidate_restaurant_dashboard_cache(
        restaurant_id
    )

    return {
        "message": "Restaurant profile updated successfully",
        "restaurant_id": restaurant_id,
        "restaurantName": updated_data["restaurantName"]
    }


# ==========================================================
# DELETE RESTAURANT ACCOUNT
# ==========================================================

@router.delete("/{restaurant_id}")
async def delete_restaurant(
    restaurant_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):

    restaurant_object_id = ObjectId(restaurant_id)

    restaurant_data = restaurants_collection.find_one({
        "_id": restaurant_object_id
    })

    if not restaurant_data:

        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    related_collections = [
        "foods",
        "food",
        "menus",
        "orders",
        "order_items",
        "orderItems",
        "kitchen",
        "feedback",
        "reviews",
        "reservations"
    ]

    existing_collections = set(
        db.list_collection_names()
    )

    deleted_records = {}

    restaurant_values = [
        restaurant_id,
        restaurant_object_id
    ]

    ownership_filter = {
        "$or": [
            {
                "restaurant_id": {
                    "$in": restaurant_values
                }
            },
            {
                "restaurantId": {
                    "$in": restaurant_values
                }
            },
            {
                "restaurantID": {
                    "$in": restaurant_values
                }
            }
        ]
    }

    for collection_name in related_collections:

        if collection_name not in existing_collections:
            continue

        collection = db[collection_name]

        result = collection.delete_many(
            ownership_filter
        )

        deleted_records[collection_name] = (
            result.deleted_count
        )

    result = restaurants_collection.delete_one({
        "_id": restaurant_object_id
    })

    if result.deleted_count == 0:

        raise HTTPException(
            status_code=500,
            detail="Unable to delete restaurant account"
        )

    invalidate_restaurant_dashboard_cache(
        restaurant_id
    )

    return {
        "message": (
            "Restaurant account and associated records "
            "deleted successfully"
        ),
        "restaurant_id": restaurant_id,
        "deleted_records": deleted_records
    }



# ==========================================================
# GET RESTAURANT LOGO IMAGE
# ==========================================================

@router.get("/{restaurant_id}/image")
async def get_restaurant_image(
    restaurant_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):
    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid restaurant ID"
        )

    restaurant_data = await _run_in_auth_queue(
        restaurants_collection.find_one,
        {"_id": ObjectId(restaurant_id)},
        {"logo": 1}
    )

    if not restaurant_data:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    logo = restaurant_data.get("logo", "")

    if not logo:
        raise HTTPException(
            status_code=404,
            detail="Restaurant logo not found"
        )

    if not isinstance(logo, str) or not logo.startswith("data:image/"):
        raise HTTPException(
            status_code=404,
            detail="Invalid restaurant logo format"
        )

    try:
        header, encoded_image = logo.split(",", 1)

        image_type = header.split(";")[0].replace(
            "data:", ""
        )

        if image_type not in (
            "image/png",
            "image/jpeg",
            "image/jpg",
            "image/webp",
            "image/gif"
        ):
            raise HTTPException(
                status_code=400,
                detail="Unsupported image format"
            )

        image_bytes = base64.b64decode(
            encoded_image,
            validate=True
        )

    except (ValueError, binascii.Error):
        raise HTTPException(
            status_code=400,
            detail="Unable to decode restaurant logo"
        )

    return Response(
        content=image_bytes,
        media_type=image_type,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0"
        }
    )


# ==========================================================
# ADD SHARED TABLE
# ==========================================================

@router.post("/{restaurant_id}/tables")
async def add_shared_table(
    restaurant_id: str,
    data: TableCreate,
    restaurant: dict = Depends(verify_restaurant_path)
):

    table_number = data.table_number.strip()

    if not table_number:

        raise HTTPException(
            status_code=400,
            detail="Table number is required"
        )

    table_number_key = table_number.casefold()

    existing_table = tables_collection.find_one({
        "table_number_key": table_number_key
    })

    if existing_table:

        raise HTTPException(
            status_code=400,
            detail="This table number already exists in the food court"
        )

    created_at = datetime.now(timezone.utc)

    table = {
        "table_number": table_number,
        "table_number_key": table_number_key,
        "capacity": data.capacity,
        "notes": data.notes.strip(),
        "manual_status": "Available",
        "created_at": created_at,
        "last_cleared_at": created_at
    }

    result = tables_collection.insert_one(table)

    return {
        "message": "Shared table added successfully",
        "table_id": str(result.inserted_id),
        "table_number": table_number
    }


# ==========================================================
# GET ALL SHARED TABLES
# ==========================================================

@router.get("/{restaurant_id}/tables")
async def get_shared_tables(
    restaurant_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):

    all_tables = tables_collection.find().sort(
        "table_number_key",
        1
    )

    result = []

    for table in all_tables:

        table_number = table.get(
            "table_number",
            ""
        )

        active_orders = get_table_order_details(
            table_number,
            table.get(
                "last_cleared_at",
                table.get("created_at")
            )
        )

        if active_orders:
            current_status = "Occupied"

        else:
            current_status = table.get(
                "manual_status",
                "Available"
            )

        can_clear = (
            len(active_orders) > 0
            and all(
                order["can_clear"]
                for order in active_orders
            )
        )

        result.append({
            "_id": str(table["_id"]),
            "table_number": table_number,
            "capacity": table.get("capacity", 2),
            "notes": table.get("notes", ""),
            "status": current_status,
            "active_orders": active_orders,
            "can_clear": can_clear
        })

    return {
        "total_tables": len(result),
        "tables": result
    }


# ==========================================================
# UPDATE SHARED TABLE DETAILS
# ==========================================================

@router.put("/{restaurant_id}/tables/{table_id}")
async def update_shared_table(
    restaurant_id: str,
    table_id: str,
    data: TableUpdate,
    restaurant: dict = Depends(verify_restaurant_path)
):

    if not ObjectId.is_valid(table_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid table ID"
        )

    table_object_id = ObjectId(table_id)

    existing_table = tables_collection.find_one({
        "_id": table_object_id
    })

    if not existing_table:

        raise HTTPException(
            status_code=404,
            detail="Table not found"
        )

    table_number = data.table_number.strip()

    if not table_number:

        raise HTTPException(
            status_code=400,
            detail="Table number is required"
        )

    table_number_key = table_number.casefold()

    duplicate_table = tables_collection.find_one({
        "table_number_key": table_number_key,
        "_id": {"$ne": table_object_id}
    })

    if duplicate_table:

        raise HTTPException(
            status_code=400,
            detail="This table number already exists"
        )

    if table_number != existing_table.get("table_number"):

        active_orders = get_table_order_details(
            existing_table.get("table_number", ""),
            existing_table.get(
                "last_cleared_at",
                existing_table.get("created_at")
            )
        )

        if active_orders:

            raise HTTPException(
                status_code=400,
                detail="Cannot change table number while it is occupied"
            )

    tables_collection.update_one(
        {"_id": table_object_id},
        {
            "$set": {
                "table_number": table_number,
                "table_number_key": table_number_key,
                "capacity": data.capacity,
                "notes": data.notes.strip()
            }
        }
    )

    return {
        "message": "Table updated successfully",
        "table_id": table_id
    }


# ==========================================================
# UPDATE MANUAL TABLE STATUS
# ==========================================================

@router.put("/{restaurant_id}/tables/{table_id}/status")
async def update_shared_table_status(
    restaurant_id: str,
    table_id: str,
    data: TableStatusUpdate,
    restaurant: dict = Depends(verify_restaurant_path)
):

    if not ObjectId.is_valid(table_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid table ID"
        )

    table_object_id = ObjectId(table_id)

    table = tables_collection.find_one({
        "_id": table_object_id
    })

    if not table:

        raise HTTPException(
            status_code=404,
            detail="Table not found"
        )

    new_status = data.status.strip().title()

    if new_status not in ALLOWED_TABLE_STATUSES:

        raise HTTPException(
            status_code=400,
            detail="Choose Available, Reserved or Cleaning"
        )

    active_orders = get_table_order_details(
        table.get("table_number", ""),
        table.get(
            "last_cleared_at",
            table.get("created_at")
        )
    )

    if active_orders:

        raise HTTPException(
            status_code=400,
            detail=(
                "This table has orders in its current session. "
                "Clear the table before changing its manual status."
            )
        )

    tables_collection.update_one(
        {"_id": table_object_id},
        {
            "$set": {
                "manual_status": new_status
            }
        }
    )

    return {
        "message": "Table status updated successfully",
        "status": new_status
    }


# ==========================================================
# CLEAR TABLE AFTER CUSTOMER LEAVES
# ==========================================================

@router.put("/{restaurant_id}/tables/{table_id}/clear")
async def clear_shared_table(
    restaurant_id: str,
    table_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):

    if not ObjectId.is_valid(table_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid table ID"
        )

    table_object_id = ObjectId(table_id)

    table = tables_collection.find_one({
        "_id": table_object_id
    })

    if not table:

        raise HTTPException(
            status_code=404,
            detail="Table not found"
        )

    active_orders = get_table_order_details(
        table.get("table_number", ""),
        table.get(
            "last_cleared_at",
            table.get("created_at")
        )
    )

    if not active_orders:

        raise HTTPException(
            status_code=400,
            detail="This table has no occupied orders to clear"
        )

    unfinished_orders = [
        order
        for order in active_orders
        if not order["can_clear"]
    ]

    if unfinished_orders:

        raise HTTPException(
            status_code=400,
            detail=(
                "Cannot clear this table yet. "
                "All restaurant orders must be completed first."
            )
        )

    cleared_time = datetime.now(timezone.utc)

    tables_collection.update_one(
        {"_id": table_object_id},
        {
            "$set": {
                "manual_status": "Available",
                "last_cleared_at": cleared_time
            }
        }
    )

    return {
        "message": "Table cleared successfully",
        "table_number": table.get("table_number", ""),
        "status": "Available"
    }


# ==========================================================
# DELETE SHARED TABLE
# ==========================================================

@router.delete("/{restaurant_id}/tables/{table_id}")
async def delete_shared_table(
    restaurant_id: str,
    table_id: str,
    restaurant: dict = Depends(verify_restaurant_path)
):

    if not ObjectId.is_valid(table_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid table ID"
        )

    table_object_id = ObjectId(table_id)

    table = tables_collection.find_one({
        "_id": table_object_id
    })

    if not table:

        raise HTTPException(
            status_code=404,
            detail="Table not found"
        )

    active_orders = get_table_order_details(
        table.get("table_number", ""),
        table.get(
            "last_cleared_at",
            table.get("created_at")
        )
    )

    if active_orders:

        raise HTTPException(
            status_code=400,
            detail="Cannot delete a table with orders in its current session"
        )

    tables_collection.delete_one({
        "_id": table_object_id
    })

    return {
        "message": "Table deleted successfully",
        "table_id": table_id
    }


# ==========================================================
# DELETE FOOD
# ==========================================================

@router.delete("/foods/{food_id}")
async def delete_food(
    food_id: str,
    restaurant: dict = Depends(get_approved_restaurant)
):

    if not ObjectId.is_valid(food_id):

        raise HTTPException(
            status_code=400,
            detail="Invalid food ID"
        )

    food_object_id = ObjectId(food_id)

    existing_food = foods_collection.find_one({
        "_id": food_object_id
    })

    if not existing_food:

        raise HTTPException(
            status_code=404,
            detail="Food not found"
        )

    # Verify food ownership.
    if str(
        existing_food.get("restaurant_id", "")
    ) != str(restaurant["_id"]):

        raise HTTPException(
            status_code=403,
            detail="You cannot delete another restaurant's food."
        )

    result = foods_collection.delete_one({
        "_id": food_object_id
    })

    if result.deleted_count == 0:

        raise HTTPException(
            status_code=500,
            detail="Unable to delete food"
        )

    invalidate_restaurant_dashboard_cache(
        str(restaurant["_id"])
    )

    return {
        "message": "Food deleted successfully",
        "food_id": food_id
    }