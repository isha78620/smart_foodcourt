
import uuid
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from typing import Optional, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.database import database
from app.security import get_current_customer

from app.routes.customer.cart import (
    validate_customizations,
    calculate_customization_price,
    fetch_foods_map,
)


router = APIRouter(
    prefix="/api/payu",
    tags=["Dummy Payments"]
)


# =====================================================
# MODELS
# =====================================================

class DeliveryAddress(BaseModel):
    house_number: str
    street: str
    area: str
    landmark: Optional[str] = ""
    city: str
    state: str
    pincode: str


class PaymentRequest(BaseModel):
    delivery_type: str
    payment_method: Literal["upi", "card", "net_banking"] = "upi"
    guest_count: Optional[int] = Field(default=None, ge=1, le=50)
    delivery_address: Optional[DeliveryAddress] = None


class DummyPaymentResult(BaseModel):
    txnid: str
    outcome: Literal["success", "failure"]


# =====================================================
# COMMON HELPERS
# =====================================================

def now_utc():
    return datetime.now(timezone.utc)


def payment_method_label(method: str) -> str:
    labels = {
        "upi": "Dummy UPI",
        "card": "Dummy Debit/Credit Card",
        "net_banking": "Dummy Net Banking",
    }
    return labels.get(method, "Dummy Online Payment")


def get_food_price(food):
    raw_price = food.get("price", 0)

    try:
        if isinstance(raw_price, str):
            raw_price = (
                raw_price.replace("₹", "")
                .replace(",", "")
                .strip()
            )

        price = Decimal(str(raw_price))

        if not price.is_finite() or price < 0:
            raise ValueError()

        return price

    except (InvalidOperation, ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid food price in database."
        )


def validate_delivery_details(request):
    if request.delivery_type not in [
        "dine_in",
        "take_away",
        "delivery",
    ]:
        raise HTTPException(
            status_code=400,
            detail="Invalid delivery type."
        )

    if request.delivery_type == "dine_in":
        if request.guest_count is None:
            raise HTTPException(
                status_code=400,
                detail="Guest count is required for dine-in."
            )

    if request.delivery_type == "delivery":
        address = request.delivery_address

        if not address:
            raise HTTPException(
                status_code=400,
                detail="Delivery address is required."
            )

        required_fields = [
            address.house_number,
            address.street,
            address.area,
            address.city,
            address.state,
            address.pincode,
        ]

        if any(
            not value or not value.strip()
            for value in required_fields
        ):
            raise HTTPException(
                status_code=400,
                detail="Complete all required address fields."
            )

        if (
            not address.pincode.isdigit()
            or len(address.pincode) != 6
        ):
            raise HTTPException(
                status_code=400,
                detail="Pincode must contain exactly 6 digits."
            )


# =====================================================
# CREATE ORDER FROM SUCCESSFUL DUMMY PAYMENT
# =====================================================

async def create_order_from_payment(payment):
    txnid = payment["txnid"]

    # Prevent duplicate order creation
    existing_order = await database.orders.find_one({
        "dummy_payment_txnid": txnid
    })

    if existing_order:
        return {
            "order_id": str(existing_order["_id"]),
            "order_number": existing_order.get("order_number"),
            "total": float(existing_order.get("total_price", 0)),
        }

    customer_id = payment["customer_id"]

    # Existing unpaid order payment
    if payment.get("payment_type") == "existing_order":
        order_id = payment.get("order_id")

        if not order_id or not ObjectId.is_valid(order_id):
            raise HTTPException(
                status_code=400,
                detail="Existing order reference is invalid."
            )

        result = await database.orders.update_one(
            {
                "_id": ObjectId(order_id),
                "customer_id": customer_id,
                "delivery_type": "take_away",
                "order_status": {
                    "$regex": "^completed$",
                    "$options": "i",
                },
                "payment_status": {
                    "$ne": "Paid",
                },
            },
            {
                "$set": {
                    "payment_status": "Paid",
                    "payment_method": payment_method_label(
                        payment.get("payment_method", "upi")
                    ),
                    "dummy_payment": True,
                    "dummy_payment_txnid": txnid,
                    "paid_at": now_utc(),
                }
            }
        )

        if result.modified_count != 1:
            order = await database.orders.find_one({
                "_id": ObjectId(order_id),
                "customer_id": customer_id,
            })

            if order and str(
                order.get("payment_status", "")
            ).lower() == "paid":
                return {
                    "order_id": str(order["_id"]),
                    "order_number": order.get("order_number"),
                    "total": float(order.get("total_price", 0)),
                }

            raise HTTPException(
                status_code=409,
                detail="Unable to update the existing order payment."
            )

        order = await database.orders.find_one({
            "_id": ObjectId(order_id)
        })

        return {
            "order_id": order_id,
            "order_number": order.get("order_number") if order else None,
            "total": float(order.get("total_price", 0)) if order else 0,
        }

    # New cart order
    items = payment.get("items", [])

    if not items:
        raise HTTPException(
            status_code=400,
            detail="No order items found."
        )

    restaurant_groups = {}

    for item in items:
        restaurant_id = str(item.get("restaurant_id") or "")
        restaurant_name = item.get(
            "restaurant_name",
            "Restaurant"
        )

        group_key = restaurant_id or restaurant_name

        if group_key not in restaurant_groups:
            restaurant_groups[group_key] = {
                "restaurant_id": restaurant_id or None,
                "restaurant_name": restaurant_name,
                "items": [],
                "status": "Placed",
            }

        restaurant_groups[group_key]["items"].append(item)

    restaurant_orders = list(restaurant_groups.values())

    if len(restaurant_orders) == 1:
        parent_restaurant_id = restaurant_orders[0]["restaurant_id"]
        parent_restaurant_name = restaurant_orders[0]["restaurant_name"]
    else:
        parent_restaurant_id = None
        parent_restaurant_name = "Multiple Restaurants"

    now = now_utc()
    order_number = "SFC-" + uuid.uuid4().hex[:10].upper()

    order = {
        "order_number": order_number,
        "customer_id": customer_id,
        "customer_name": payment.get("customer_name", "Customer"),
        "customer_email": payment.get("customer_email", ""),
        "phone": payment.get("phone", ""),
        "alternate_phone": "",

        "delivery_type": payment["delivery_type"],
        "delivery_address": payment.get("delivery_address"),

        "guest_count": (
            payment.get("guest_count")
            if payment["delivery_type"] == "dine_in"
            else None
        ),

        "table_id": None,
        "table_number": None,
        "table_allocation_status": (
            "Pending"
            if payment["delivery_type"] == "dine_in"
            else None
        ),

        "restaurant_id": parent_restaurant_id,
        "restaurant_name": parent_restaurant_name,
        "restaurant_orders": restaurant_orders,
        "restaurant_statuses": {
            str(group["restaurant_id"] or group["restaurant_name"]): "Placed"
            for group in restaurant_orders
        },

        "items": items,
        "total_items": sum(
            int(item.get("quantity", 0))
            for item in items
        ),
        "total_price": float(Decimal(str(payment["amount"]))),

        "payment_method": payment_method_label(
            payment.get("payment_method", "upi")
        ),
        "payment_status": "Paid",
        "dummy_payment": True,
        "dummy_payment_txnid": txnid,

        "order_status": "Placed",
        "created_at": now,
        "paid_at": now,
    }

    result = await database.orders.insert_one(order)

    return {
        "order_id": str(result.inserted_id),
        "order_number": order_number,
        "total": float(Decimal(str(payment["amount"]))),
    }


# =====================================================
# TEST ENDPOINT
# =====================================================

@router.get("/test")
async def dummy_payment_test():
    return {
        "success": True,
        "mode": "dummy",
        "message": "Smart FoodCourt dummy payment system is ready.",
        "methods": [
            "upi",
            "card",
            "net_banking",
        ],
    }


# =====================================================
# INITIATE PAYMENT FOR EXISTING UNPAID ORDER
# =====================================================

@router.post("/initiate-existing-order/{order_id}")
async def initiate_existing_order_payment(
    order_id: str,
    customer=Depends(get_current_customer),
):
    if not ObjectId.is_valid(order_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid order ID."
        )

    customer_id = str(customer["_id"])

    order = await database.orders.find_one({
        "_id": ObjectId(order_id),
        "customer_id": customer_id,
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if str(order.get("delivery_type", "")).lower() != "take_away":
        raise HTTPException(
            status_code=400,
            detail="Pay Now is available only for Take Away orders."
        )

    if str(order.get("order_status", "")).lower() != "completed":
        raise HTTPException(
            status_code=400,
            detail="You can pay only after the restaurant completes your order."
        )

    if str(order.get("payment_status", "")).lower() == "paid":
        raise HTTPException(
            status_code=400,
            detail="This order is already paid."
        )

    try:
        amount_value = Decimal(str(order.get("total_price", "")))

        if not amount_value.is_finite() or amount_value <= 0:
            raise ValueError()

        amount = f"{amount_value:.2f}"

    except (InvalidOperation, ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid order payment amount."
        )

        txnid = uuid.uuid4().hex

    await database.payments.insert_one({
        "txnid": txnid,
        "payment_type": "existing_order",
        "order_id": order_id,
        "customer_id": customer_id,
        "customer_name": customer.get("name", "Customer"),
        "customer_email": customer.get("email", ""),
        "phone": customer.get("phone", ""),
        "amount": amount,
        "payment_method": "upi",
        "payment_status": "Pending",
        "order_status": "Pending Payment",
        "dummy_payment": True,
        "created_at": now_utc(),
    })

    return {
        "success": True,
        "mode": "dummy",
        "txnid": txnid,
        "amount": float(amount_value),
        "payment_methods": [
            {"value": "upi", "label": "UPI"},
            {"value": "card", "label": "Debit / Credit Card"},
            {"value": "net_banking", "label": "Net Banking"},
        ],
        "message": "Dummy payment session created.",
    }


# =====================================================
# INITIATE CART PAYMENT
# =====================================================

@router.post("/initiate")
async def initiate_payment(
    request: PaymentRequest,
    customer=Depends(get_current_customer),
):
    validate_delivery_details(request)

    customer_id = str(customer["_id"])

    cart = await database.carts.find_one({
        "customer_id": customer_id
    })

    if not cart or not cart.get("items"):
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    total = Decimal("0.00")
    order_items = []

    foods_map = await fetch_foods_map(
        [
            str(item.get("food_id"))
            for item in cart["items"]
        ],
        include_images=False,
    )

    for item in cart["items"]:
        food_id = item.get("food_id")
        food = foods_map.get(str(food_id))

        if not food:
            raise HTTPException(
                status_code=404,
                detail="Food item not found."
            )

        if (
            food.get("available") is False
            or food.get("availability") is False
        ):
            raise HTTPException(
                status_code=400,
                detail=f"{food.get('name', 'A food item')} is unavailable."
            )

        try:
            quantity = int(item.get("quantity", 1))
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="Invalid item quantity."
            )

        if quantity < 1 or quantity > 99:
            raise HTTPException(
                status_code=400,
                detail="Invalid item quantity."
            )

        customizations = validate_customizations(
            food,
            item.get("customizations", [])
        )

        base_price = get_food_price(food)

        customization_total = Decimal(
            str(calculate_customization_price(customizations))
        )

        unit_price = base_price + customization_total
        subtotal = unit_price * quantity

        total += subtotal

        order_items.append({
            "food_id": str(food["_id"]),
            "name": (
                food.get("name")
                or food.get("food_name", "Food")
            ),
            "category": food.get("category", ""),
            "restaurant_id": str(food.get("restaurant_id", "")),
            "restaurant_name": food.get(
                "restaurant_name",
                "Restaurant"
            ),
            "quantity": quantity,
            "base_price": float(base_price),
            "customizations": customizations,
            "customization_total": float(customization_total),
            "price": float(unit_price),
            "subtotal": float(subtotal),
            "special_instructions": item.get(
                "special_instructions",
                ""
            ),
        })

    if total <= 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid payment amount."
        )

    amount = f"{total:.2f}"
    txnid = uuid.uuid4().hex

    address = None
    if request.delivery_address:
        address = (
            request.delivery_address.model_dump()
            if hasattr(request.delivery_address, "model_dump")
            else request.delivery_address.dict()
        )

    await database.payments.insert_one({
        "txnid": txnid,
        "payment_type": "cart_order",
        "customer_id": customer_id,
        "customer_name": customer.get("name", "Customer"),
        "customer_email": customer.get("email", ""),
        "phone": customer.get("phone", ""),
        "amount": amount,
        "delivery_type": request.delivery_type,
        "guest_count": (
            request.guest_count
            if request.delivery_type == "dine_in"
            else None
        ),
        "delivery_address": address,
        "items": order_items,
        "payment_method": request.payment_method,
        "payment_status": "Pending",
        "order_status": "Pending Payment",
        "dummy_payment": True,
        "created_at": now_utc(),
    })

    return {
        "success": True,
        "mode": "dummy",
        "txnid": txnid,
        "amount": float(total),
        "payment_method": request.payment_method,
        "payment_methods": [
            {"value": "upi", "label": "UPI"},
            {"value": "card", "label": "Debit / Credit Card"},
            {"value": "net_banking", "label": "Net Banking"},
        ],
        "message": "Dummy payment session created.",
    }


# =====================================================
# COMPLETE DUMMY PAYMENT
# =====================================================

@router.post("/dummy/complete")
async def complete_dummy_payment(
    request: DummyPaymentResult,
    customer=Depends(get_current_customer),
):
    customer_id = str(customer["_id"])

    payment = await database.payments.find_one({
        "txnid": request.txnid,
        "customer_id": customer_id,
        "dummy_payment": True,
    })

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Dummy payment session not found."
        )

    if payment.get("payment_status") == "Paid":
        existing_order = await database.orders.find_one({
            "dummy_payment_txnid": request.txnid
        })

        if existing_order:
            return {
                "success": True,
                "payment_status": "Paid",
                "message": "Payment and order are already confirmed.",
                "order_id": str(existing_order["_id"]),
                "order_number": existing_order.get("order_number"),
                "total": float(existing_order.get("total_price", 0)),
            }

        if payment.get("payment_type") == "existing_order":
            order = await database.orders.find_one({
                "_id": ObjectId(payment["order_id"]),
                "customer_id": customer_id,
            })

            return {
                "success": True,
                "payment_status": "Paid",
                "message": "This order is already paid.",
                "order_id": payment["order_id"],
                "order_number": order.get("order_number") if order else None,
            }

    if payment.get("payment_status") not in [
        "Pending",
        "Failed",
    ]:
        raise HTTPException(
            status_code=409,
            detail="This payment is already being processed."
        )

    # Simulated failure: keep cart and do not create an order
    if request.outcome == "failure":
        await database.payments.update_one(
            {
                "txnid": request.txnid,
                "customer_id": customer_id,
                "payment_status": {
                    "$in": ["Pending", "Failed"]
                },
            },
            {
                "$set": {
                    "payment_status": "Failed",
                    "order_status": "Payment Failed",
                    "failed_at": now_utc(),
                }
            }
        )

        return {
            "success": False,
            "payment_status": "Failed",
            "message": "Dummy payment failed. Your cart has been kept. Please try again.",
        }

    # Claim the pending payment so duplicate requests cannot create two orders
    claim = await database.payments.update_one(
        {
            "txnid": request.txnid,
            "customer_id": customer_id,
            "payment_status": {
                "$in": ["Pending", "Failed"]
            },
        },
        {
            "$set": {
                "payment_status": "Processing",
                "processing_at": now_utc(),
            }
        }
    )

    if claim.modified_count != 1:
        existing_order = await database.orders.find_one({
            "dummy_payment_txnid": request.txnid
        })

        if existing_order:
            return {
                "success": True,
                "payment_status": "Paid",
                "message": "Payment and order are already confirmed.",
                "order_id": str(existing_order["_id"]),
                "order_number": existing_order.get("order_number"),
                "total": float(existing_order.get("total_price", 0)),
            }

        raise HTTPException(
            status_code=409,
            detail="Payment is already being processed. Please try again."
        )

    try:
        order_result = await create_order_from_payment(payment)

        await database.payments.update_one(
            {"txnid": request.txnid},
            {
                "$set": {
                    "payment_status": "Paid",
                    "order_status": "Placed",
                    "order_id": order_result["order_id"],
                    "order_number": order_result.get("order_number"),
                    "paid_at": now_utc(),
                }
            }
        )

        # Clear cart only after successful order creation
        if payment.get("payment_type") == "cart_order":
            await database.carts.delete_one({
                "customer_id": customer_id
            })

        return {
            "success": True,
            "payment_status": "Paid",
            "mode": "dummy",
            "message": "Dummy payment successful. Your order is confirmed.",
            **order_result,
        }

    except Exception:
        # Allow retry if order creation did not complete
        existing_order = await database.orders.find_one({
            "dummy_payment_txnid": request.txnid
        })

        if existing_order:
            await database.payments.update_one(
                {"txnid": request.txnid},
                {
                    "$set": {
                        "payment_status": "Paid",
                        "order_status": "Placed",
                        "order_id": str(existing_order["_id"]),
                        "order_number": existing_order.get("order_number"),
                        "paid_at": now_utc(),
                    }
                }
            )

            if payment.get("payment_type") == "cart_order":
                await database.carts.delete_one({
                    "customer_id": customer_id
                })

            return {
                "success": True,
                "payment_status": "Paid",
                "message": "Payment and order are already confirmed.",
                "order_id": str(existing_order["_id"]),
                "order_number": existing_order.get("order_number"),
                "total": float(existing_order.get("total_price", 0)),
            }

        await database.payments.update_one(
            {
                "txnid": request.txnid,
                "payment_status": "Processing",
            },
            {
                "$set": {
                    "payment_status": "Pending",
                    "order_status": "Pending Payment",
                }
            }
        )
        raise
