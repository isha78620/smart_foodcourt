from datetime import datetime, timezone
from uuid import uuid4
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.routes.notifications import create_notification
from app.database import database
from app.security import get_current_customer
from app.routes.customer.cart import (
    validate_customizations,
    calculate_customization_price,
    fetch_foods_map,
    _build_food_lookup_candidates,
)


router = APIRouter(
    prefix="/api/orders",
    tags=["Customer Orders"]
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


class PlaceOrderRequest(BaseModel):
    payment_method: str = "Cash on Delivery"
    delivery_type: str = "delivery"
    table_number: Optional[str] = None
    guest_count: Optional[int] = Field(default=None, ge=1, le=50)
    delivery_address: Optional[DeliveryAddress] = None


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def get_food_price(food: dict) -> float:
    raw_price = food.get("price", 0)

    if isinstance(raw_price, str):
        raw_price = raw_price.replace("₹", "").replace(",", "").strip()

    try:
        price = float(raw_price)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="A food item has an invalid price."
        )

    if price < 0:
        raise HTTPException(
            status_code=400,
            detail="A food item has an invalid price."
        )

    return price


def serialize_order(order: dict) -> dict:
    order["order_id"] = str(order.pop("_id"))
    return order


# =====================================================
# GET AVAILABLE TABLES
# Legacy endpoint retained for compatibility.
# Customer checkout does not reserve or select a table.
# =====================================================

@router.get("/available-tables")
async def get_available_tables(
    customer: dict = Depends(get_current_customer)
):
    cursor = database.tables.find(
        {
            "manual_status": {
                "$regex": "^available$",
                "$options": "i"
            }
        },
        {
            "table_number": 1,
            "capacity": 1
        }
    ).sort("table_number_key", 1)

    tables = []

    async for table in cursor:
        tables.append({
            "table_id": str(table["_id"]),
            "table_number": table.get("table_number", ""),
            "capacity": table.get("capacity", 0)
        })

    return {
        "success": True,
        "total_tables": len(tables),
        "tables": tables
    }


# =====================================================
# PLACE ORDER
# =====================================================

@router.post("/place")
async def place_order(
    request: PlaceOrderRequest,
    customer: dict = Depends(get_current_customer)
):

    # -------------------------------------------------
    # PAYMENT VALIDATION
    # -------------------------------------------------

    allowed_payment_methods = [
    "Cash on Delivery"
]
    if request.payment_method not in allowed_payment_methods:
        raise HTTPException(
            status_code=400,
            detail="Please select a valid payment method."
        )

    # -------------------------------------------------
    # ORDER TYPE VALIDATION
    # -------------------------------------------------

    allowed_delivery_types = [
        "dine_in",
        "take_away",
        "delivery"
    ]

    if request.delivery_type not in allowed_delivery_types:
        raise HTTPException(
            status_code=400,
            detail="Please select a valid order type."
        )

    # -------------------------------------------------
    # DINE-IN VALIDATION
    # Table allocation happens after admin confirms COD.
    # -------------------------------------------------

    if request.delivery_type == "dine_in":

         if not request.guest_count:
            raise HTTPException(
                status_code=400,
                detail="Please enter the number of guests."
            )

    # -------------------------------------------------
    # DELIVERY ADDRESS VALIDATION
    # -------------------------------------------------

    address = {}

    if request.delivery_type == "delivery":

        if not request.delivery_address:
            raise HTTPException(
                status_code=400,
                detail="Please enter your delivery address."
            )

        address = request.delivery_address.model_dump()

        required_fields = [
            "house_number",
            "street",
            "area",
            "city",
            "state",
            "pincode"
        ]

        for field in required_fields:
            if not str(address.get(field, "")).strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"Please enter your {field.replace('_', ' ')}."
                )

        pincode = address["pincode"].strip()

        if not pincode.isdigit() or len(pincode) != 6:
            raise HTTPException(
                status_code=400,
                detail="Please enter a valid 6-digit pincode."
            )

        address = {
            key: value.strip() if isinstance(value, str) else value
            for key, value in address.items()
        }

    # -------------------------------------------------
    # CUSTOMER AND CART
    # -------------------------------------------------

    customer_id = str(customer["_id"])

    cart = await database.carts.find_one(
        {"customer_id": customer_id}
    )

    if not cart or not cart.get("items"):
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    # -------------------------------------------------
    # VALIDATE CART ITEMS AND FETCH FOOD DATA
    # -------------------------------------------------

    order_items = []
    total_price = 0.0
    restaurant_groups = {}

    foods_map = await fetch_foods_map(
        [str(item["food_id"]) for item in cart["items"]],
        include_images=False,
    )

    # -------------------------------------------------
    # FETCH RESTAURANT INFORMATION IN ONE BATCH
    # -------------------------------------------------

    restaurant_ids_needed = []

    for cart_item in cart["items"]:

        food = foods_map.get(str(cart_item["food_id"]))

        if food:
            rid = (
                food.get("restaurant_id")
                or food.get("restaurantId")
            )

            if isinstance(rid, dict):
                rid = rid.get("_id") or rid.get("id")

            if rid:
                restaurant_ids_needed.append(str(rid))

    restaurants_map = {}

    if restaurant_ids_needed:

        r_candidates = _build_food_lookup_candidates(
            restaurant_ids_needed
        )

        r_cursor = database.restaurants.find(
            {"_id": {"$in": r_candidates}},
            {
                "name": 1,
                "restaurant_name": 1,
                "restaurantName": 1
            },
        )

        for r_doc in await r_cursor.to_list(
            length=len(r_candidates)
        ):
            restaurants_map[str(r_doc["_id"])] = r_doc

    # -------------------------------------------------
    # PROCESS EACH CART ITEM
    # -------------------------------------------------

    for cart_item in cart["items"]:

        food = foods_map.get(str(cart_item["food_id"]))

        if not food:
            raise HTTPException(
                status_code=400,
                detail="A food item in your cart no longer exists."
            )

        if (
            food.get("available") is False
            or food.get("availability") is False
        ):
            raise HTTPException(
                status_code=400,
                detail=f"{food.get('name', 'A food item')} is currently unavailable."
            )

        try:
            quantity = int(cart_item["quantity"])
        except (ValueError, TypeError, KeyError):
            raise HTTPException(
                status_code=400,
                detail="Invalid item quantity in cart."
            )

        if quantity < 1 or quantity > 99:
            raise HTTPException(
                status_code=400,
                detail="Invalid item quantity in cart."
            )

        base_price = get_food_price(food)

        raw_customizations = cart_item.get(
            "customizations", []
        )

        if not isinstance(raw_customizations, list):
            raise HTTPException(
                status_code=400,
                detail="Invalid customization data in cart."
            )

        customizations = validate_customizations(
            food,
            raw_customizations
        )

        customization_total = calculate_customization_price(
            customizations
        )

        unit_price = base_price + customization_total
        subtotal = unit_price * quantity

        # GET RESTAURANT INFORMATION

        restaurant_id = (
            food.get("restaurant_id")
            or food.get("restaurantId")
        )

        if isinstance(restaurant_id, dict):
            restaurant_id = (
                restaurant_id.get("_id")
                or restaurant_id.get("id")
            )

        restaurant_id = (
            str(restaurant_id)
            if restaurant_id
            else None
        )

        if not restaurant_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{food.get('name', 'A food item')} "
                    "is not linked to a restaurant."
                )
            )

        restaurant_name = (
            food.get("restaurant_name")
            or food.get("restaurantName")
            or ""
        )

        restaurant = restaurants_map.get(restaurant_id)

        if restaurant:
            restaurant_name = (
                restaurant.get("name")
                or restaurant.get("restaurant_name")
                or restaurant.get("restaurantName")
                or restaurant_name
            )

        # CREATE ORDER ITEM

        order_item = {
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant_name,
            "cart_item_id": cart_item.get(
                "cart_item_id",
                cart_item["food_id"]
            ),
            "food_id": str(food["_id"]),
            "name": food.get("name") or food.get(
                "food_name", "Food"
            ),
            "category": food.get("category", ""),
            "base_price": base_price,
            "customization_total": customization_total,
            "price": unit_price,
            "quantity": quantity,
            "customizations": customizations,
            "special_instructions": cart_item.get(
                "special_instructions", ""
            ),
            "subtotal": subtotal
        }

        order_items.append(order_item)
        total_price += subtotal

        # GROUP ITEMS BY RESTAURANT

        if restaurant_id not in restaurant_groups:
            restaurant_groups[restaurant_id] = {
                "restaurant_id": restaurant_id,
                "restaurant_name": restaurant_name,
                "items": [],
                "total_items": 0,
                "total_price": 0.0,
                "order_status": "Placed"
            }

        restaurant_groups[restaurant_id]["items"].append(
            order_item
        )

        restaurant_groups[restaurant_id]["total_items"] += quantity

        restaurant_groups[restaurant_id]["total_price"] += subtotal

    # -------------------------------------------------
    # CHECK THAT ORDER CONTAINS ITEMS
    # -------------------------------------------------

    if not order_items:
        raise HTTPException(
            status_code=400,
            detail="Your cart does not contain valid food items."
        )

    # -------------------------------------------------
    # CREATE RESTAURANT GROUP DATA
    # -------------------------------------------------

    restaurant_orders = list(restaurant_groups.values())

    restaurant_statuses = {
        restaurant_id: "Placed"
        for restaurant_id in restaurant_groups
    }

    if len(restaurant_orders) == 1:

        parent_restaurant_id = restaurant_orders[0]["restaurant_id"]
        parent_restaurant_name = restaurant_orders[0]["restaurant_name"]

    else:

        parent_restaurant_id = None
        parent_restaurant_name = "Multiple Restaurants"

    # -------------------------------------------------
    # CREATE ORDER DATA
    # -------------------------------------------------

    order_number = f"SFC-{uuid4().hex[:10].upper()}"

    is_dine_in = request.delivery_type == "dine_in"

    order = {
        "restaurant_id": parent_restaurant_id,
        "restaurant_name": parent_restaurant_name,

        "restaurant_orders": restaurant_orders,
        "restaurant_statuses": restaurant_statuses,

        "order_number": order_number,
        "customer_id": customer_id,
        "customer_name": customer.get("name", ""),
        "customer_email": customer.get("email", ""),
        "phone": customer.get("phone", ""),
        "alternate_phone": customer.get("alternate_phone", ""),

        "delivery_type": request.delivery_type,
        "delivery_address": address,

        # Table is assigned only after admin confirms payment.
        "guest_count": request.guest_count if is_dine_in else None,
        "table_id": None,
        "table_number": None,

        "table_allocation_status": (
            "Pending" if is_dine_in else None
        ),

        "items": order_items,

        "total_items": sum(
            item["quantity"] for item in order_items
        ),

        "total_price": round(total_price, 2),

        "payment_method": request.payment_method,
        "payment_status": "Pending",
        "order_status": "Placed",

        "created_at": datetime.now(timezone.utc)
    }

    # -------------------------------------------------
    # SAVE ORDER TO MONGODB
    # -------------------------------------------------

    try:
        result = await database.orders.insert_one(order)

    except Exception as e:
        print("ORDER INSERT ERROR:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to save your order. Please try again."
        )

    order_id = str(result.inserted_id)

    # -------------------------------------------------
    # CLEAR CART ONLY AFTER SUCCESSFUL ORDER INSERT
    # -------------------------------------------------

    await database.carts.update_one(
        {"customer_id": customer_id},
        {"$set": {"items": []}}
    )

    # -------------------------------------------------
    # CUSTOMER ORDER NOTIFICATION
    # -------------------------------------------------

    try:
        await create_notification(
            recipient_id=customer_id,
            recipient_role="customer",
            title="Order Placed Successfully!",
            message=f"Your order {order_number} has been placed successfully.",
            notification_type="order",
            related_id=order_id
        )

    except Exception as e:
        print("Customer order notification error:", str(e))

    # -------------------------------------------------
    # NOTIFY EACH RESTAURANT
    # -------------------------------------------------

    for restaurant_id, group in restaurant_groups.items():

        try:
            await create_notification(
                recipient_id=restaurant_id,
                recipient_role="restaurant",
                title="New Order Received!",
                message=(
                    f"You have received a new order {order_number}. "
                    f"Your items total: ₹{group['total_price']:.2f}."
                ),
                notification_type="new_order",
                related_id=order_id
            )

        except Exception as e:
            print(
                f"Restaurant notification error ({restaurant_id}):",
                str(e)
            )

    # -------------------------------------------------
    # RESPONSE
    # -------------------------------------------------

    return {
        "success": True,
        "message": "Your order has been placed successfully!",
        "order_id": order_id,
        "order_number": order_number,
        "total_price": round(total_price, 2),
        "total_items": sum(
            item["quantity"] for item in order_items
        ),
        "restaurant_count": len(restaurant_orders),
        "restaurant_orders": restaurant_orders,
        "order_status": "Placed",
        "payment_method": request.payment_method,
        "delivery_type": request.delivery_type,
        "guest_count": request.guest_count if is_dine_in else None,
        "table_number": None,
        "table_allocation_status": (
            "Pending" if is_dine_in else None
        ),
        "payment_status": "Pending"
    }


# =====================================================
# GET ALL ORDERS OF LOGGED-IN CUSTOMER
# =====================================================

@router.get("/my-orders")
async def get_my_orders(
    customer: dict = Depends(get_current_customer)
):

    customer_id = str(customer["_id"])

    cursor = database.orders.find(
        {"customer_id": customer_id}
    ).sort("created_at", -1)

    orders = []

    async for order in cursor:
        orders.append(serialize_order(order))

    return {
        "success": True,
        "total_orders": len(orders),
        "orders": orders
    }


# =====================================================
# DEMO DELIVERY COMPLETION DISABLED
# =====================================================

@router.post("/{order_id}/demo-complete")
async def complete_demo_delivery(
    order_id: str,
    customer: dict = Depends(get_current_customer)
):
    raise HTTPException(
        status_code=410,
        detail=(
            "Demo delivery completion is disabled. "
            "Only the assigned delivery partner can complete delivery."
        )
    )


# =====================================================
# DEMO PAYMENT FOR COMPLETED TAKE AWAY ORDERS
# =====================================================

@router.post("/{order_id}/demo-pay")
async def demo_pay_order(
    order_id: str,
    customer: dict = Depends(get_current_customer)
):
    if not ObjectId.is_valid(order_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid order ID."
        )

    customer_id = str(customer["_id"])

    order_filter = {
        "_id": ObjectId(order_id),
        "customer_id": customer_id
    }

    order = await database.orders.find_one(order_filter)

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if order.get("payment_method") != "Pay Online":
        raise HTTPException(
            status_code=400,
            detail="This order was not placed using online payment."
        )

    if str(order.get("payment_status", "")).lower() == "paid":
        return {
            "success": True,
            "message": "This order is already paid.",
            "payment_status": "Paid"
        }

    if str(order.get("payment_status", "")).lower() != "pending":
        raise HTTPException(
            status_code=400,
            detail="This order is not eligible for payment."
        )

    now = datetime.now(timezone.utc)

    result = await database.orders.update_one(
        {
            **order_filter,
            "payment_method": "Pay Online",
            "payment_status": "Pending"
        },
        {
            "$set": {
                "payment_status": "Paid",
                "paid_at": now,
                "payment_transaction_id": (
                    f"DEMO-{uuid4().hex[:12].upper()}"
                )
            }
        }
    )

    if result.modified_count == 0:
        latest_order = await database.orders.find_one(order_filter)

        if latest_order and str(
            latest_order.get("payment_status", "")
        ).lower() == "paid":
            return {
                "success": True,
                "message": "This order is already paid.",
                "payment_status": "Paid"
            }

        raise HTTPException(
            status_code=409,
            detail="Payment could not be completed. Please try again."
        )

    try:
        await create_notification(
            recipient_id=customer_id,
            recipient_role="customer",
            title="Payment Successful!",
            message=(
                f"Your demo payment of ₹{order.get('total_price', 0)} "
                f"for order {order.get('order_number', '')} was successful."
            ),
            notification_type="payment",
            related_id=order_id
        )
    except Exception as e:
        print("Demo payment notification error:", str(e))

    return {
        "success": True,
        "message": "Demo payment successful!",
        "order_id": order_id,
        "payment_status": "Paid",
        "payment_transaction_id": (
            f"DEMO-{uuid4().hex[:12].upper()}"
        )
    }
# =====================================================
# GET SINGLE ORDER DETAILS
# =====================================================

@router.get("/{order_id}")
async def get_order_details(
    order_id: str,
    customer: dict = Depends(get_current_customer)
):

    if not ObjectId.is_valid(order_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid order ID."
        )

    customer_id = str(customer["_id"])

    order = await database.orders.find_one({
        "_id": ObjectId(order_id),
        "customer_id": customer_id
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return {
        "success": True,
        "order": serialize_order(order)
    }
