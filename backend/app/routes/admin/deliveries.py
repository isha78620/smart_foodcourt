from fastapi import APIRouter, HTTPException, Depends
from app.db_config import db
from app.security import require_roles
from bson import ObjectId
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional
from app.routes.notifications import create_notification

router = APIRouter(
    prefix="/api/deliveries",
    tags=["Delivery"]
)

orders_collection = db["orders"]
deliveries_collection = db["deliveries"]
users_collection = db["users"]


# ---------------------------------------------------------
# REQUEST MODELS
# ---------------------------------------------------------

class LocationUpdate(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: Optional[float] = Field(default=None, ge=0)


class DeliveryAssignment(BaseModel):
    partner_id: str


# ---------------------------------------------------------
# OBJECT ID VALIDATION
# ---------------------------------------------------------

def get_object_id(value: str, label: str):
    if not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {label}"
        )

    return ObjectId(value)


# ---------------------------------------------------------
# CHECK RESTAURANT COMPLETION
# ---------------------------------------------------------

def check_restaurant_completion(order: dict):
    restaurant_statuses = order.get("restaurant_statuses", {})
    restaurant_orders = order.get("restaurant_orders", [])

    if not isinstance(restaurant_statuses, dict) or not restaurant_statuses:
        raise HTTPException(
            status_code=400,
            detail="Restaurant completion status not found"
        )

    if not isinstance(restaurant_orders, list) or not restaurant_orders:
        raise HTTPException(
            status_code=400,
            detail="Restaurant order details not found"
        )

    all_statuses_completed = all(
        str(status).strip().lower() == "completed"
        for status in restaurant_statuses.values()
    )

    all_restaurant_orders_completed = all(
        isinstance(restaurant_order, dict)
        and str(
            restaurant_order.get("order_status", "")
        ).strip().lower() == "completed"
        for restaurant_order in restaurant_orders
    )

    if not all_statuses_completed or not all_restaurant_orders_completed:
        raise HTTPException(
            status_code=400,
            detail=(
                "Delivery partner can only be assigned "
                "after all restaurants complete the order"
            )
        )


# ---------------------------------------------------------
# CLEAN DELIVERY RESPONSE
# ---------------------------------------------------------


def clean_delivery(delivery: dict):
    delivery = dict(delivery)

    order_id = delivery.get("orderId")

    if order_id and ObjectId.is_valid(str(order_id)):
        order = orders_collection.find_one({
            "_id": ObjectId(str(order_id))
        })

        if order:
            delivery["orderId"] = str(order["_id"])

            delivery["orderNumber"] = (
                order.get("order_number")
                or order.get("orderNumber")
                or ""
            )

            delivery["customerName"] = (
                order.get("customer_name")
                or order.get("customerName")
                or "Customer"
            )

            delivery["deliveryAddress"] = (
                order.get("delivery_address")
                or order.get("deliveryAddress")
                or "Address not available"
            )

            delivery["totalAmount"] = (
                order.get("total_price")
                or order.get("totalAmount")
                or order.get("total_amount")
                or 0
            )

            # COD PAYMENT INFORMATION
            delivery["paymentMethod"] = (
                order.get("payment_method")
                or order.get("paymentMethod")
                or ""
            )

            delivery["paymentStatus"] = (
                order.get("payment_status")
                or order.get("paymentStatus")
                or "Pending"
            )

    delivery["_id"] = str(delivery["_id"])

    delivery["demoMode"] = delivery.get("demoMode", False)
    delivery["demoStartedAt"] = delivery.get("demoStartedAt")
    delivery["demoDurationSeconds"] = delivery.get(
        "demoDurationSeconds", 60
    )

    return delivery


# ---------------------------------------------------------
# GET RELATED ORDER
# ---------------------------------------------------------

def get_order_for_delivery(delivery: dict):
    order_id = delivery.get("orderId")

    if not order_id or not ObjectId.is_valid(str(order_id)):
        raise HTTPException(
            status_code=404,
            detail="Related order not found"
        )

    order = orders_collection.find_one({
        "_id": ObjectId(str(order_id))
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Related order not found"
        )

    return order


# ---------------------------------------------------------
# CHECK CUSTOMER ORDER OWNERSHIP
# ---------------------------------------------------------

def is_order_owner(order: dict, user: dict):
    customer_id = (
        order.get("customer_id")
        or order.get("customerId")
    )

    return (
        customer_id is not None
        and str(customer_id) == str(user.get("_id"))
    )


# ---------------------------------------------------------
# SEND CUSTOMER NOTIFICATION
# ---------------------------------------------------------

async def notify_customer(
    order: dict,
    title: str,
    message: str,
    order_id: str
):
    customer_id = (
        order.get("customer_id")
        or order.get("customerId")
    )

    if customer_id:
        try:
            await create_notification(
                recipient_id=str(customer_id),
                recipient_role="customer",
                title=title,
                message=message,
                notification_type="delivery",
                related_id=order_id
            )
        except Exception as error:
            print("Delivery notification error:", str(error))


# ---------------------------------------------------------
# ADMIN: VIEW ALL DELIVERIES
# ---------------------------------------------------------

@router.get("/")
def get_all_deliveries(
    current_user: dict = Depends(require_roles("admin"))
):
    deliveries = list(deliveries_collection.find({}))

    return [
        clean_delivery(item)
        for item in deliveries
    ]


# ---------------------------------------------------------
# DELIVERY PARTNER: VIEW THEIR ASSIGNED DELIVERIES
# ---------------------------------------------------------

@router.get("/my")
def get_my_deliveries(
    current_user: dict = Depends(require_roles("delivery"))
):
    partner_id = str(current_user["_id"])

    deliveries = list(
        deliveries_collection.find({
            "deliveryPartnerId": partner_id
        })
    )

    return [
        clean_delivery(item)
        for item in deliveries
    ]


# ---------------------------------------------------------
# ADMIN: ASSIGN DELIVERY PARTNER
# ---------------------------------------------------------

@router.post("/assign/{order_id}")
async def assign_delivery(
    order_id: str,
    assignment: DeliveryAssignment,
    current_user: dict = Depends(require_roles("admin"))
):
    order_object_id = get_object_id(
        order_id,
        "order ID"
    )

    order = orders_collection.find_one({
        "_id": order_object_id
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    delivery_type = (
        order.get("delivery_type")
        or order.get("orderType")
        or order.get("deliveryType")
        or ""
    )

    if str(delivery_type).strip().lower() != "delivery":
        raise HTTPException(
            status_code=400,
            detail="This is not a delivery order"
        )

    # Do not assign until every restaurant has completed its part.
    check_restaurant_completion(order)

    partner_object_id = get_object_id(
        assignment.partner_id,
        "delivery partner ID"
    )

    partner = users_collection.find_one({
        "_id": partner_object_id,
        "role": "delivery"
    })

    if not partner:
        raise HTTPException(
            status_code=404,
            detail="Delivery partner not found"
        )

    partner_id = str(partner["_id"])

    delivery_data = {
        "orderId": str(order_object_id),
        "deliveryPartnerId": partner_id,
        "deliveryPerson": partner.get("name", ""),
        "phone": partner.get("phone", ""),
        "status": "assigned",
        "locationSharing": False,
        "demoMode": False,
        "assignedAt": datetime.now(),
        "updatedAt": datetime.now()
    }

    existing = deliveries_collection.find_one({
        "orderId": str(order_object_id)
    })

    if existing:
        if existing.get("status") in [
            "picked_up",
            "out_for_delivery",
            "delivered"
        ]:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This delivery has already been "
                    "accepted or completed"
                )
            )

        deliveries_collection.update_one(
            {"_id": existing["_id"]},
            {"$set": delivery_data}
        )

        delivery_id = str(existing["_id"])

    else:
        result = deliveries_collection.insert_one(
            delivery_data
        )

        delivery_id = str(result.inserted_id)

    await notify_customer(
        order,
        "Delivery Person Assigned!",
        (
            "A delivery person has been assigned to your order "
            f"{order.get('order_number') or order.get('orderNumber') or order_id}."
        ),
        str(order_object_id)
    )

    return {
        "message": "Delivery person assigned successfully",
        "deliveryId": delivery_id,
        "deliveryPartner": partner.get("name", "")
    }


# ---------------------------------------------------------
# DELIVERY PARTNER: UPDATE DELIVERY STATUS
# ---------------------------------------------------------


# ---------------------------------------------------------
# DELIVERY PARTNER: UPDATE DELIVERY STATUS
# ---------------------------------------------------------

@router.patch("/{delivery_id}/status")
async def update_delivery_status(
    delivery_id: str,
    status: str,
    current_user: dict = Depends(require_roles("delivery"))
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    if str(delivery.get("deliveryPartnerId")) != str(current_user["_id"]):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    # VALIDATE DELIVERY STATUS TRANSITION
    transitions = {
        "assigned": "picked_up",
        "picked_up": "out_for_delivery",
        "out_for_delivery": "delivered"
    }

    expected_status = transitions.get(
        delivery.get("status")
    )

    if status != expected_status:
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid status change. Next status must be: "
                f"{expected_status or 'none'}"
            )
        )

    # CHECK ONE-MINUTE DEMO BEFORE DELIVERING
    if status == "delivered" and delivery.get("demoMode"):
        demo_started_at = delivery.get("demoStartedAt")

        if not demo_started_at:
            raise HTTPException(
                status_code=400,
                detail="Demo start time is missing. Restart demo mode."
            )

        elapsed_seconds = (
            datetime.now() - demo_started_at
        ).total_seconds()

        demo_duration = int(
            delivery.get("demoDurationSeconds", 60)
        )

        if elapsed_seconds < demo_duration:
            remaining = max(
                1,
                int(demo_duration - elapsed_seconds + 0.999)
            )

            raise HTTPException(
                status_code=400,
                detail=(
                    f"Please wait {remaining} more seconds "
                    "until the delivery demo finishes."
                )
            )

    # UPDATE DELIVERY
    update_data = {
        "status": status,
        "updatedAt": datetime.now()
    }

    if status == "delivered":
        update_data["locationSharing"] = False

    deliveries_collection.update_one(
        {"_id": delivery_object_id},
        {"$set": update_data}
    )

    # GET RELATED CUSTOMER ORDER
    order = get_order_for_delivery(delivery)

    # UPDATE MAIN ORDER ONLY AFTER DELIVERY IS COMPLETED
    if status == "delivered":
        orders_collection.update_one(
            {
                "_id": ObjectId(str(delivery.get("orderId")))
            },
            {
                "$set": {
                    "order_status": "Delivered",
                    "deliveredAt": datetime.now(),
                    "updatedAt": datetime.now()
                }
            }
        )

        order["order_status"] = "Delivered"

    # CUSTOMER NOTIFICATION MESSAGES
    messages = {
        "picked_up": (
            "Order Picked Up!",
            "Your order has been picked up by the delivery person."
        ),

        "out_for_delivery": (
            "Out for Delivery!",
            "Your order is on its way."
        ),

        "delivered": (
            "Order Delivered Successfully!",
            "Your order has been delivered. Enjoy your meal!"
        )
    }

    title, message = messages[status]

    await notify_customer(
        order,
        title,
        message,
        str(delivery.get("orderId"))
    )

    return {
        "message": "Delivery status updated successfully",
        "deliveryId": delivery_id,
        "status": status
    }


# ---------------------------------------------------------
# DELIVERY PARTNER: COLLECT CASH ON DELIVERY PAYMENT
# ---------------------------------------------------------

@router.patch("/{delivery_id}/collect-payment")
async def collect_cod_payment(
    delivery_id: str,
    current_user: dict = Depends(require_roles("delivery"))
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    # Only the assigned delivery partner can collect payment.
    if str(delivery.get("deliveryPartnerId")) != str(current_user["_id"]):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    # Payment can only be collected after delivery.
    if delivery.get("status") != "delivered":
        raise HTTPException(
            status_code=400,
            detail="Mark the order as delivered before collecting payment"
        )

    order = get_order_for_delivery(delivery)

    # Check payment method.
    payment_method = str(
        order.get("payment_method")
        or order.get("paymentMethod")
        or ""
    ).strip().lower().replace("_", " ").replace("-", " ")

    cod_methods = [
        "cod",
        "cash",
        "cash on delivery"
    ]

    if payment_method not in cod_methods:
        raise HTTPException(
            status_code=400,
            detail="This order is not a Cash on Delivery order"
        )

    # Prevent duplicate payment collection.
    payment_status = str(
        order.get("payment_status")
        or order.get("paymentStatus")
        or "Pending"
    ).strip().lower()

    if payment_status == "paid":
        raise HTTPException(
            status_code=400,
            detail="Payment has already been collected"
        )

    now = datetime.now()

    # Update only if payment has not already been collected.
    result = orders_collection.update_one(
        {
            "_id": order["_id"],
            "payment_status": {"$ne": "Paid"},
            "paymentStatus": {"$ne": "Paid"}
        },
        {
            "$set": {
                "payment_status": "Paid",
                "paymentStatus": "Paid",
                "payment_collected": True,
                "payment_collected_at": now,
                "payment_collected_by": str(current_user["_id"]),
                "updatedAt": now
            }
        }
    )

    if result.modified_count == 0:
        latest_order = orders_collection.find_one({
            "_id": order["_id"]
        })

        latest_status = str(
            (latest_order or {}).get("payment_status")
            or (latest_order or {}).get("paymentStatus")
            or ""
        ).lower()

        if latest_status == "paid":
            raise HTTPException(
                status_code=400,
                detail="Payment has already been collected"
            )

        raise HTTPException(
            status_code=409,
            detail="Payment could not be updated. Please try again."
        )

    # Save collection details in delivery record.
    deliveries_collection.update_one(
        {
            "_id": delivery_object_id,
            "status": "delivered"
        },
        {
            "$set": {
                "paymentCollected": True,
                "paymentStatus": "Paid",
                "paymentCollectedAt": now,
                "paymentCollectedBy": str(current_user["_id"]),
                "updatedAt": now
            }
        }
    )

    order["payment_status"] = "Paid"

    await notify_customer(
        order,
        "Payment Received!",
        "Your Cash on Delivery payment has been collected successfully. Thank you!",
        str(order["_id"])
    )

    return {
        "success": True,
        "message": "Cash payment collected successfully",
        "deliveryId": delivery_id,
        "paymentMethod": "Cash on Delivery",
        "paymentStatus": "Paid"
    }

# ---------------------------------------------------------
# DELIVERY PARTNER: START GPS SHARING
# ---------------------------------------------------------

@router.patch("/{delivery_id}/location-sharing/start")
def start_location_sharing(
    delivery_id: str,
    current_user: dict = Depends(require_roles("delivery"))
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    if str(delivery.get("deliveryPartnerId")) != str(current_user["_id"]):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    if delivery.get("status") != "out_for_delivery":
        raise HTTPException(
            status_code=400,
            detail="Start delivery before sharing GPS"
        )

    if delivery.get("demoMode"):
        raise HTTPException(
            status_code=400,
            detail="Stop demo mode before starting live GPS sharing"
        )

    deliveries_collection.update_one(
        {"_id": delivery_object_id},
        {
            "$set": {
                "locationSharing": True,
                "locationSharingStartedAt": datetime.now()
            }
        }
    )

    return {
        "message": "Live location sharing started",
        "locationSharing": True
    }


# ---------------------------------------------------------
# DELIVERY PARTNER: START ONE-MINUTE DEMO MODE
# ---------------------------------------------------------

@router.patch("/{delivery_id}/demo/start")
def start_delivery_demo(
    delivery_id: str,
    current_user: dict = Depends(require_roles("delivery"))
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    if str(delivery.get("deliveryPartnerId")) != str(current_user["_id"]):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    if delivery.get("status") != "out_for_delivery":
        raise HTTPException(
            status_code=400,
            detail="Start delivery before starting demo mode"
        )

    if delivery.get("demoMode"):
        raise HTTPException(
            status_code=400,
            detail="The one-minute demo has already been started"
        )

    now = datetime.now()

    deliveries_collection.update_one(
        {"_id": delivery_object_id},
        {
            "$set": {
                "demoMode": True,
                "demoStartedAt": now,
                "demoDurationSeconds": 60,
                "locationSharing": False,
                "locationSharingStoppedAt": now,
                "updatedAt": now
            }
        }
    )

    return {
        "message": "One-minute delivery demo started",
        "demoMode": True,
        "demoStartedAt": now.isoformat(),
        "demoDurationSeconds": 60
    }


# ---------------------------------------------------------
# DELIVERY PARTNER: UPDATE GPS LOCATION
# ---------------------------------------------------------

@router.put("/{delivery_id}/location")
def update_delivery_location(
    delivery_id: str,
    location: LocationUpdate,
    current_user: dict = Depends(require_roles("delivery"))
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    if str(delivery.get("deliveryPartnerId")) != str(current_user["_id"]):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    if delivery.get("status") != "out_for_delivery":
        raise HTTPException(
            status_code=400,
            detail="GPS sharing is allowed only during delivery"
        )

    if delivery.get("demoMode"):
        raise HTTPException(
            status_code=400,
            detail="Live GPS updates are disabled while demo mode is active"
        )

    if not delivery.get("locationSharing", False):
        raise HTTPException(
            status_code=400,
            detail="Location sharing is currently stopped"
        )

    update_data = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "locationUpdatedAt": datetime.now(),
        "locationSharing": True
    }

    if location.accuracy is not None:
        update_data["locationAccuracy"] = location.accuracy

    deliveries_collection.update_one(
        {"_id": delivery_object_id},
        {"$set": update_data}
    )

    return {
        "message": "Location updated successfully",
        "latitude": location.latitude,
        "longitude": location.longitude
    }


# ---------------------------------------------------------
# DELIVERY PARTNER: STOP GPS SHARING
# ---------------------------------------------------------

@router.patch("/{delivery_id}/location-sharing")
def stop_location_sharing(
    delivery_id: str,
    current_user: dict = Depends(require_roles("delivery"))
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    if str(delivery.get("deliveryPartnerId")) != str(current_user["_id"]):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    deliveries_collection.update_one(
        {"_id": delivery_object_id},
        {
            "$set": {
                "locationSharing": False,
                "locationSharingStoppedAt": datetime.now()
            }
        }
    )

    return {
        "message": "Live location sharing stopped",
        "locationSharing": False
    }


# ---------------------------------------------------------
# ADMIN OR CUSTOMER: VIEW LATEST DELIVERY LOCATION
# ---------------------------------------------------------


@router.get("/{delivery_id}/location")
def get_delivery_location(
    delivery_id: str,
    current_user: dict = Depends(
        require_roles("admin", "customer")
    )
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    # Fetch associated order
    order = get_order_for_delivery(delivery)

    # Verify customer ownership
    if current_user.get("role") == "customer":
        if not is_order_owner(order, current_user):
            raise HTTPException(
                status_code=403,
                detail="You cannot view this delivery location"
            )

    # Find customer delivery address
    delivery_address = (
        delivery.get("deliveryAddress")
        or delivery.get("delivery_address")
    )

    if not delivery_address and order:
        delivery_address = (
            order.get("deliveryAddress")
            or order.get("delivery_address")
            or order.get("shipping_address")
            or order.get("customer_address")
            or order.get("address")
        )

    # Demo information
    demo_started_at = delivery.get("demoStartedAt")

    return {
        "deliveryId": delivery_id,
        "orderId": delivery.get("orderId"),

        "latitude": delivery.get("latitude"),
        "longitude": delivery.get("longitude"),

        "locationUpdatedAt": delivery.get("locationUpdatedAt"),
        "locationSharing": delivery.get(
            "locationSharing", False
        ),

        "status": delivery.get("status"),

        "deliveryAddress": delivery_address,

        "demoMode": delivery.get("demoMode", False),

        "demoStartedAt": (
            demo_started_at.isoformat()
            if isinstance(demo_started_at, datetime)
            else demo_started_at
        ),

        "demoDurationSeconds": delivery.get(
            "demoDurationSeconds", 60
        )
    }

# ---------------------------------------------------------
# CUSTOMER: VIEW DELIVERY FOR THEIR OWN ORDER
# ADMIN: VIEW ANY ORDER'S DELIVERY
# ---------------------------------------------------------

@router.get("/by-order/{order_id}")
def get_delivery_by_order(
    order_id: str,
    current_user: dict = Depends(
        require_roles("admin", "customer")
    )
):
    delivery = deliveries_collection.find_one({
        "orderId": order_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found for this order"
        )

    if current_user.get("role") == "customer":
        order = get_order_for_delivery(delivery)

        if not is_order_owner(order, current_user):
            raise HTTPException(
                status_code=403,
                detail="You cannot view this order's delivery"
            )

    return clean_delivery(delivery)


# ---------------------------------------------------------
# ADMIN OR ASSIGNED PARTNER: VIEW SINGLE DELIVERY
# ---------------------------------------------------------

@router.get("/{delivery_id}")
def get_delivery(
    delivery_id: str,
    current_user: dict = Depends(
        require_roles("admin", "delivery")
    )
):
    delivery_object_id = get_object_id(
        delivery_id,
        "delivery ID"
    )

    delivery = deliveries_collection.find_one({
        "_id": delivery_object_id
    })

    if not delivery:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found"
        )

    if (
        current_user.get("role") == "delivery"
        and str(delivery.get("deliveryPartnerId")) != str(current_user["_id"])
    ):
        raise HTTPException(
            status_code=403,
            detail="You are not assigned to this delivery"
        )

    return clean_delivery(delivery)
