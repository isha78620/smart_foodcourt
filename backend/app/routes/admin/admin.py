# from fastapi import APIRouter
# from app.db_config import db
# from datetime import datetime, timedelta
# from fastapi import APIRouter, HTTPException
# from bson import ObjectId
# from fastapi import Depends
# from app.security import require_roles
# tables_collection = db["tables"]

# router = APIRouter(
#     prefix="/api/admin",
#     tags=["Admin"]
# )

# orders_collection = db["orders"]
# deliveries_collection = db["deliveries"]
# inventory_collection = db["inventory"]
# ingredients_collection = db["ingredients"]
# notifications_collection = db["notifications"]


# # @router.get("/dashboard")
# # def admin_dashboard():

# #     return {
# #         "totalOrders": orders_collection.count_documents({}),
# #         "placedOrders": orders_collection.count_documents({
# #             "status": "placed"
# #         }),
# #         "completedOrders": orders_collection.count_documents({
# #             "status": "completed"
# #         }),
# #         "cancelledOrders": orders_collection.count_documents({
# #             "status": "cancelled"
# #         }),
# #         "totalDeliveries": deliveries_collection.count_documents({}),
# #         "deliveredOrders": deliveries_collection.count_documents({
# #             "status": "delivered"
# #         }),
# #         "totalInventoryItems": inventory_collection.count_documents({}),
# #         "totalIngredients": ingredients_collection.count_documents({})
# #     }


# # ==============================
# # ADMIN - GET ALL ORDERS
# # ==============================


# # ==============================
# # ADMIN - VIEW ALL ORDERS
# # READ ONLY
# # ==============================

# @router.get("/orders/")
# def admin_get_all_orders(
#     status: str = None,
#     admin: dict = Depends(require_roles("admin"))
# ):
#     query = {}

#     if status:
#         query["status"] = status

#     orders = list(
#         orders_collection.find(query).sort("_id", -1)
#     )

#     for order in orders:
#         order["_id"] = str(order["_id"])

#         # Convert any other top-level ObjectId fields
#         for key, value in order.items():
#             if isinstance(value, ObjectId):
#                 order[key] = str(value)

#     return orders

# # ==============================
# # ADMIN - GET ALL DELIVERIES
# # ==============================

# @router.get("/deliveries")
# def admin_get_all_deliveries(status: str = None):
#     try:
#         query = {}

#         if status:
#             query["status"] = status

#         deliveries = list(db["deliveries"].find(query))

#         for delivery in deliveries:
#             delivery["_id"] = str(delivery["_id"])

#         return deliveries

#     except Exception as e:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Failed to fetch deliveries: {str(e)}"
#         )

# # ==============================
# # ADMIN - INVENTORY OVERVIEW
# # ==============================

# @router.get("/inventory-overview")
# def inventory_overview():

#     total_inventory_items = inventory_collection.count_documents({})

#     total_ingredients = ingredients_collection.count_documents({})

#     low_stock_items = list(
#         inventory_collection.find(
#             {
#                 "$expr": {
#                     "$lte": [
#                         "$quantity",
#                         {"$ifNull": ["$minimum_stock", "$minimumStock"]},
#                     ]
#                 }
#             },
#             {
#                 "ingredient_name": 1,
#                 "quantity": 1,
#                 "minimum_stock": 1,
#                 "minimumStock": 1,
#                 "unit": 1,
#             },
#         )
#     )

#     for item in low_stock_items:
#         item["_id"] = str(item["_id"])

#     return {
#         "totalInventoryItems": total_inventory_items,
#         "totalIngredients": total_ingredients,
#         "lowStockCount": len(low_stock_items),
#         "lowStockItems": low_stock_items
#     }

# # ==============================
# # ANALYTICS - ORDER & REVENUE
# # ==============================

# @router.get("/analytics/summary")
# def analytics_summary():

#     # Total orders
#     total_orders = orders_collection.count_documents({})

#     # Completed orders
#     completed_orders = orders_collection.count_documents({
#         "status": "completed"
#     })

#     # Cancelled orders
#     cancelled_orders = orders_collection.count_documents({
#         "status": "cancelled"
#     })

#     # Calculate total revenue from completed orders
#     completed_order_data = list(
#         orders_collection.find(
#             {"status": "completed"},
#             {"totalAmount": 1},
#         )
#     )

#     total_revenue = sum(
#         order.get("totalAmount", 0)
#         for order in completed_order_data
#     )

#     # Today's date
#     today = datetime.now().date()

#     # Get today's orders
#     today_orders = list(
#         orders_collection.find(
#             {
#                 "createdAt": {
#                     "$gte": datetime.combine(today, datetime.min.time()),
#                     "$lt": datetime.combine(
#                         today + timedelta(days=1),
#                         datetime.min.time()
#                     )
#                 }
#             },
#             {"totalAmount": 1, "status": 1},
#         )
#     )

#     today_order_count = len(today_orders)

#     # Today's revenue from completed orders
#     today_revenue = sum(
#         order.get("totalAmount", 0)
#         for order in today_orders
#         if order.get("status") == "completed"
#     )

#     return {
#         "totalOrders": total_orders,
#         "completedOrders": completed_orders,
#         "cancelledOrders": cancelled_orders,
#         "totalRevenue": total_revenue,
#         "todayOrders": today_order_count,
#         "todayRevenue": today_revenue
#     }

# # ==============================
# # ANALYTICS - DAILY SALES
# # ==============================

# @router.get("/analytics/daily-sales")
# def daily_sales():

#     pipeline = [
#         {
#             "$match": {
#                 "status": "completed"
#             }
#         },
#         {
#             "$group": {
#                 "_id": {
#                     "$dateToString": {
#                         "format": "%Y-%m-%d",
#                         "date": "$createdAt"
#                     }
#                 },
#                 "totalOrders": {
#                     "$sum": 1
#                 },
#                 "totalRevenue": {
#                     "$sum": "$totalAmount"
#                 }
#             }
#         },
#         {
#             "$sort": {
#                 "_id": 1
#             }
#         }
#     ]

#     results = list(
#         orders_collection.aggregate(pipeline)
#     )

#     daily_data = []

#     for item in results:
#         daily_data.append({
#             "date": item["_id"],
#             "totalOrders": item["totalOrders"],
#             "totalRevenue": item["totalRevenue"]
#         })

#     return daily_data

# # ==============================
# # ANALYTICS - POPULAR FOODS
# # ==============================

# @router.get("/analytics/popular-foods")
# def popular_foods():

#     pipeline = [
#         {
#             "$match": {
#                 "status": "completed"
#             }
#         },
#         {
#             "$unwind": "$items"
#         },
#         {
#             "$group": {
#                 "_id": "$items.foodName",
#                 "totalQuantity": {
#                     "$sum": "$items.quantity"
#                 },
#                 "totalRevenue": {
#                     "$sum": {
#                         "$multiply": [
#                             "$items.quantity",
#                             "$items.price"
#                         ]
#                     }
#                 }
#             }
#         },
#         {
#             "$sort": {
#                 "totalQuantity": -1
#             }
#         }
#     ]

#     results = list(
#         orders_collection.aggregate(pipeline)
#     )

#     popular_food_data = []

#     for item in results:
#         popular_food_data.append({
#             "foodName": item["_id"],
#             "totalQuantity": item["totalQuantity"],
#             "totalRevenue": item["totalRevenue"]
#         })

#     return popular_food_data

# # ==============================
# # ANALYTICS - DELIVERY SUMMARY
# # ==============================

# @router.get("/analytics/delivery-summary")
# def delivery_summary():

#     total_deliveries = deliveries_collection.count_documents({})

#     assigned = deliveries_collection.count_documents({
#         "status": "assigned"
#     })

#     picked_up = deliveries_collection.count_documents({
#         "status": "picked_up"
#     })

#     out_for_delivery = deliveries_collection.count_documents({
#         "status": "out_for_delivery"
#     })

#     delivered = deliveries_collection.count_documents({
#         "status": "delivered"
#     })

#     return {
#         "totalDeliveries": total_deliveries,
#         "assigned": assigned,
#         "pickedUp": picked_up,
#         "outForDelivery": out_for_delivery,
#         "delivered": delivered
#     }

# # ==============================
# # ANALYTICS - PEAK ORDER TIME
# # ==============================

# @router.get("/analytics/peak-order-time")
# def peak_order_time():

#     pipeline = [
#         {
#             "$project": {
#                 "hour": {
#                     "$hour": "$createdAt"
#                 }
#             }
#         },
#         {
#             "$group": {
#                 "_id": "$hour",
#                 "totalOrders": {
#                     "$sum": 1
#                 }
#             }
#         },
#         {
#             "$sort": {
#                 "totalOrders": -1
#             }
#         }
#     ]

#     results = list(
#         orders_collection.aggregate(pipeline)
#     )

#     peak_data = []

#     for item in results:
#         peak_data.append({
#             "hour": item["_id"],
#             "totalOrders": item["totalOrders"]
#         })

#     return peak_data

# # ==============================
# # ANALYTICS - MONTHLY SALES
# # ==============================

# @router.get("/analytics/monthly-sales")
# def monthly_sales():

#     pipeline = [
#         {
#             "$match": {
#                 "status": "completed"
#             }
#         },
#         {
#             "$group": {
#                 "_id": {
#                     "year": {
#                         "$year": "$createdAt"
#                     },
#                     "month": {
#                         "$month": "$createdAt"
#                     }
#                 },
#                 "totalOrders": {
#                     "$sum": 1
#                 },
#                 "totalRevenue": {
#                     "$sum": "$totalAmount"
#                 }
#             }
#         },
#         {
#             "$sort": {
#                 "_id.year": 1,
#                 "_id.month": 1
#             }
#         }
#     ]

#     results = list(
#         orders_collection.aggregate(pipeline)
#     )

#     monthly_data = []

#     for item in results:
#         monthly_data.append({
#             "year": item["_id"]["year"],
#             "month": item["_id"]["month"],
#             "totalOrders": item["totalOrders"],
#             "totalRevenue": item["totalRevenue"]
#         })

#     return monthly_data


# # ==============================
# # ADMIN - LIVE NOTIFICATIONS
# # ==============================

# @router.get("/notifications")
# def get_notifications():
#     try:
#         notifications = list(
#             notifications_collection
#             .find({})
#             .sort("createdAt", -1)
#             .limit(20)
#         )

#         for notification in notifications:
#             notification["_id"] = str(notification["_id"])

#         unread_count = notifications_collection.count_documents({
#             "read": False
#         })

#         return {
#             "notifications": notifications,
#             "unreadCount": unread_count
#         }

#     except Exception as e:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Failed to fetch notifications: {str(e)}"
#         )


# @router.patch("/notifications/{notification_id}/read")
# def mark_notification_read(notification_id: str):
#     try:
#         result = notifications_collection.update_one(
#             {"_id": ObjectId(notification_id)},
#             {"$set": {"read": True}}
#         )

#         if result.matched_count == 0:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Notification not found"
#             )

#         return {
#             "message": "Notification marked as read"
#         }

#     except Exception:
#         raise HTTPException(
#             status_code=400,
#             detail="Invalid notification ID"
#         )


# @router.patch("/notifications/read-all")
# def mark_all_notifications_read():
#     try:
#         notifications_collection.update_many(
#             {"read": False},
#             {"$set": {"read": True}}
#         )

#         return {
#             "message": "All notifications marked as read"
#         }

#     except Exception as e:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Failed to update notifications: {str(e)}"
#         )


    
# # ==========================================
# # ADMIN - CONFIRM COD PAYMENT & ASSIGN TABLE
# # ==========================================

# @router.post("/orders/{order_id}/confirm-cod-payment")
# def confirm_cod_payment(
#     order_id: str,
#     admin: dict = Depends(require_roles("admin"))
# ):
#     if not ObjectId.is_valid(order_id):
#         raise HTTPException(status_code=400, detail="Invalid order ID")

#     order_object_id = ObjectId(order_id)
#     now = datetime.now(timezone.utc)

#     order = orders_collection.find_one({"_id": order_object_id})

#     if not order:
#         raise HTTPException(status_code=404, detail="Order not found")

#     delivery_type = str(
#         order.get("delivery_type", order.get("orderType", ""))
#     ).lower()

#     if delivery_type not in ["dine_in", "dine-in"]:
#         raise HTTPException(
#             status_code=400,
#             detail="Table allocation is only available for dine-in orders"
#         )

#     payment_method = str(
#         order.get("payment_method", order.get("paymentMethod", ""))
#     ).lower()

#     if "cash" not in payment_method:
#         raise HTTPException(
#             status_code=400,
#             detail="This order is not a Cash on Delivery order"
#         )

#     guest_count = order.get(
#         "guest_count",
#         order.get("number_of_people")
#     )

#     if not isinstance(guest_count, int) or isinstance(guest_count, bool) or not 1 <= guest_count <= 50:
#         raise HTTPException(
#             status_code=400,
#             detail="Valid guest count is required"
#         )

#     existing_table_id = order.get("table_id")
#     existing_table_number = order.get("table_number")

#     # Already paid and allocated: do not allocate another table.
#     if (
#         str(order.get("payment_status", "")).lower() == "paid"
#         and existing_table_id
#         and existing_table_number is not None
#     ):
#         return {
#             "message": "Payment is already confirmed and table is assigned",
#             "payment_status": "Paid",
#             "table_id": str(existing_table_id),
#             "table_number": existing_table_number,
#             "table_allocation_status": "Allocated"
#         }

#     # Check whether another admin is currently allocating this order.
#     if order.get("table_allocation_status") == "Allocating":
#         raise HTTPException(
#             status_code=409,
#             detail="Table allocation is already in progress. Please refresh."
#         )

#     # Confirm payment and acquire allocation lock.
#     lock_result = orders_collection.update_one(
#         {
#             "_id": order_object_id,
#             "table_allocation_status": {
#                 "$ne": "Allocating"
#             }
#         },
#         {
#             "$set": {
#                 "payment_status": "Paid",
#                 "table_allocation_status": "Allocating",
#                 "payment_confirmed_at": now,
#                 "updated_at": now
#             }
#         }
#     )

#     if lock_result.modified_count == 0:
#         latest_order = orders_collection.find_one(
#             {"_id": order_object_id}
#         )

#         if latest_order and latest_order.get("table_allocation_status") == "Allocated":
#             return {
#                 "message": "Payment is already confirmed and table is assigned",
#                 "payment_status": latest_order.get("payment_status"),
#                 "table_id": str(latest_order.get("table_id")),
#                 "table_number": latest_order.get("table_number"),
#                 "table_allocation_status": "Allocated"
#             }

#         raise HTTPException(
#             status_code=409,
#             detail="Unable to start allocation. Please refresh and try again."
#         )

#     claimed_table = None

#     try:
#         # Find the smallest available table that can seat all guests.
#         candidate_tables = list(
#             tables_collection.find({
#                 "manual_status": "Available",
#                 "capacity": {"$gte": guest_count}
#             }).sort([
#                 ("capacity", 1),
#                 ("table_number_key", 1)
#             ])
#         )

#         # Atomically claim the first suitable available table.
#         for candidate in candidate_tables:
#             claimed_table = tables_collection.find_one_and_update(
#                 {
#                     "_id": candidate["_id"],
#                     "manual_status": "Available",
#                     "capacity": {"$gte": guest_count}
#                 },
#                 {
#                     "$set": {
#                         "manual_status": "Occupied",
#                         "reserved_order_number": order.get("order_number"),
#                         "reserved_customer_id": order.get("customer_id"),
#                         "occupied_at": now,
#                         "updated_at": now
#                     }
#                 },
#                 return_document=ReturnDocument.AFTER
#             )

#             if claimed_table:
#                 break

#         # No suitable table is available.
#         if not claimed_table:
#             orders_collection.update_one(
#                 {
#                     "_id": order_object_id,
#                     "table_allocation_status": "Allocating"
#                 },
#                 {
#                     "$set": {
#                         "payment_status": "Paid",
#                         "table_allocation_status": "NeedsManualAllocation",
#                         "updated_at": datetime.now(timezone.utc)
#                     }
#                 }
#             )

#             return {
#                 "message": (
#                     "Payment confirmed, but no suitable table is currently "
#                     "available. Manual table allocation is required."
#                 ),
#                 "payment_status": "Paid",
#                 "table_number": None,
#                 "table_allocation_status": "NeedsManualAllocation"
#             }

#         # Save the allocated table to the order.
#         table_number = claimed_table.get("table_number")

#         result = orders_collection.update_one(
#             {
#                 "_id": order_object_id,
#                 "table_allocation_status": "Allocating"
#             },
#             {
#                 "$set": {
#                     "payment_status": "Paid",
#                     "table_id": str(claimed_table["_id"]),
#                     "table_number": table_number,
#                     "table_allocation_status": "Allocated",
#                     "table_allocated_at": datetime.now(timezone.utc),
#                     "updated_at": datetime.now(timezone.utc)
#                 }
#             }
#         )

#         if result.modified_count == 0:
#             raise RuntimeError("Could not save table allocation to order")

#         return {
#             "message": "Payment confirmed and table assigned successfully",
#             "payment_status": "Paid",
#             "table_id": str(claimed_table["_id"]),
#             "table_number": table_number,
#             "guest_count": guest_count,
#             "table_allocation_status": "Allocated"
#         }

#     except HTTPException:
#         raise

#     except Exception as exc:
#         # Release only the table claimed by this order.
#         if claimed_table:
#             tables_collection.update_one(
#                 {
#                     "_id": claimed_table["_id"],
#                     "manual_status": "Occupied",
#                     "reserved_order_number": order.get("order_number")
#                 },
#                 {
#                     "$set": {
#                         "manual_status": "Available",
#                         "updated_at": datetime.now(timezone.utc)
#                     },
#                     "$unset": {
#                         "reserved_order_number": "",
#                         "reserved_customer_id": "",
#                         "occupied_at": ""
#                     }
#                 }
#             )

#         orders_collection.update_one(
#             {
#                 "_id": order_object_id,
#                 "table_allocation_status": "Allocating"
#             },
#             {
#                 "$set": {
#                     "payment_status": "Paid",
#                     "table_allocation_status": "NeedsManualAllocation",
#                     "updated_at": datetime.now(timezone.utc)
#                 }
#             }
#         )

#         raise HTTPException(
#             status_code=500,
#             detail=f"Table allocation failed: {str(exc)}"
#         )

from fastapi import APIRouter
from app.db_config import db
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException
from bson import ObjectId
from fastapi import Depends
from app.security import require_roles
from app.auth_helpers import send_restaurant_rejection_email

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"]
)

orders_collection = db["orders"]
deliveries_collection = db["deliveries"]
inventory_collection = db["inventory"]
ingredients_collection = db["ingredients"]
notifications_collection = db["notifications"]
restaurants_collection = db["restaurants"]

# ==========================================
# ADMIN - GET PENDING RESTAURANTS
# ==========================================

@router.get("/restaurants/pending")
def get_pending_restaurants(
    admin: dict = Depends(require_roles("admin"))
):
    try:
        restaurants = list(
            restaurants_collection.find(
                {
                    "status": {
                        "$regex": "^pending$",
                        "$options": "i"
                    },
                    "email_verified": True
                },
                {
                    "password": 0
                }
            ).sort("created_at", -1)
        )

        for restaurant in restaurants:
            restaurant["_id"] = str(restaurant["_id"])

        return restaurants

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch pending restaurants: {str(e)}"
        )



# ==========================================
# ADMIN - APPROVE RESTAURANT
# ==========================================

@router.patch("/restaurants/{restaurant_id}/approve")
def approve_restaurant(
    restaurant_id: str,
    admin: dict = Depends(require_roles("admin"))
):
    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid restaurant ID"
        )

    result = restaurants_collection.update_one(
        {
            "_id": ObjectId(restaurant_id),
            "status": {"$regex": "^pending$", "$options": "i"}
        },
        {
            "$set": {
                "status": "Approved",
                "approved_at": datetime.now()
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Pending restaurant not found"
        )

    return {
        "message": "Restaurant approved successfully"
    }


# ==========================================
# ADMIN - REJECT RESTAURANT
# ==========================================


# ==========================================
# ADMIN - REJECT RESTAURANT
# SEND EMAIL AND DELETE FROM DATABASE
# ==========================================

@router.patch("/restaurants/{restaurant_id}/reject")
def reject_restaurant(
    restaurant_id: str,
    data: dict,
    admin: dict = Depends(require_roles("admin"))
):
    if not ObjectId.is_valid(restaurant_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid restaurant ID"
        )

    reason = str(data.get("reason", "")).strip()

    if not reason:
        raise HTTPException(
            status_code=400,
            detail="Rejection reason is required"
        )

    restaurant = restaurants_collection.find_one({
        "_id": ObjectId(restaurant_id),
        "status": {"$regex": "^pending$", "$options": "i"}
    })

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Pending restaurant not found"
        )

    email = restaurant.get("email")
    restaurant_name = restaurant.get(
        "restaurantName",
        "Restaurant"
    )

    if not email:
        raise HTTPException(
            status_code=400,
            detail="Restaurant email address not found"
        )

    # 1. Send rejection email first
    try:
        send_restaurant_rejection_email(
            email=email,
            restaurant_name=restaurant_name,
            reason=reason
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Rejection email could not be sent: {str(e)}"
        )

    # 2. Delete restaurant after successful email
    result = restaurants_collection.delete_one({
        "_id": ObjectId(restaurant_id),
        "status": {"$regex": "^pending$", "$options": "i"}
    })

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=409,
            detail="Email sent, but restaurant could not be deleted. Please refresh."
        )

    return {
        "success": True,
        "message": "Rejection email sent and restaurant deleted successfully"
    }


@router.get("/dashboard")
def admin_dashboard():

    return {
        "totalOrders": orders_collection.count_documents({}),
        "placedOrders": orders_collection.count_documents({
            "status": "placed"
        }),
        "completedOrders": orders_collection.count_documents({
            "status": "completed"
        }),
        "cancelledOrders": orders_collection.count_documents({
            "status": "cancelled"
        }),
        "totalDeliveries": deliveries_collection.count_documents({}),
        "deliveredOrders": deliveries_collection.count_documents({
            "status": "delivered"
        }),
        "totalInventoryItems": inventory_collection.count_documents({}),
        "totalIngredients": ingredients_collection.count_documents({})
    }


# ==============================
# ADMIN - GET ALL ORDERS
# ==============================


# ==============================
# ADMIN - VIEW ALL ORDERS
# READ ONLY
# ==============================

@router.get("/orders/")
def admin_get_all_orders(
    status: str = None,
    admin: dict = Depends(require_roles("admin"))
):
    query = {}

    if status:
        query["status"] = status

    orders = list(
        orders_collection.find(query).sort("_id", -1)
    )

    for order in orders:
        order["_id"] = str(order["_id"])

        # Convert any other top-level ObjectId fields
        for key, value in order.items():
            if isinstance(value, ObjectId):
                order[key] = str(value)

    return orders

# ==============================
# ADMIN - GET ALL DELIVERIES
# ==============================

@router.get("/deliveries")
def admin_get_all_deliveries(status: str = None):
    try:
        query = {}

        if status:
            query["status"] = status

        deliveries = list(db["deliveries"].find(query))

        for delivery in deliveries:
            delivery["_id"] = str(delivery["_id"])

        return deliveries

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch deliveries: {str(e)}"
        )

# ==============================
# ADMIN - INVENTORY OVERVIEW
# ==============================

@router.get("/inventory-overview")
def inventory_overview():

    total_inventory_items = inventory_collection.count_documents({})

    total_ingredients = ingredients_collection.count_documents({})

    low_stock_items = list(
        inventory_collection.find(
            {
                "$expr": {
                    "$lte": [
                        "$quantity",
                        {"$ifNull": ["$minimum_stock", "$minimumStock"]},
                    ]
                }
            },
            {
                "ingredient_name": 1,
                "quantity": 1,
                "minimum_stock": 1,
                "minimumStock": 1,
                "unit": 1,
            },
        )
    )

    for item in low_stock_items:
        item["_id"] = str(item["_id"])

    return {
        "totalInventoryItems": total_inventory_items,
        "totalIngredients": total_ingredients,
        "lowStockCount": len(low_stock_items),
        "lowStockItems": low_stock_items
    }

# ==============================
# ANALYTICS - ORDER & REVENUE
# ==============================

@router.get("/analytics/summary")
def analytics_summary():

    # Total orders
    total_orders = orders_collection.count_documents({})

    # Completed orders
    completed_orders = orders_collection.count_documents({
        "status": "completed"
    })

    # Cancelled orders
    cancelled_orders = orders_collection.count_documents({
        "status": "cancelled"
    })

    # Calculate total revenue from completed orders
    completed_order_data = list(
        orders_collection.find(
            {"status": "completed"},
            {"totalAmount": 1},
        )
    )

    total_revenue = sum(
        order.get("totalAmount", 0)
        for order in completed_order_data
    )

    # Today's date
    today = datetime.now().date()

    # Get today's orders
    today_orders = list(
        orders_collection.find(
            {
                "createdAt": {
                    "$gte": datetime.combine(today, datetime.min.time()),
                    "$lt": datetime.combine(
                        today + timedelta(days=1),
                        datetime.min.time()
                    )
                }
            },
            {"totalAmount": 1, "status": 1},
        )
    )

    today_order_count = len(today_orders)

    # Today's revenue from completed orders
    today_revenue = sum(
        order.get("totalAmount", 0)
        for order in today_orders
        if order.get("status") == "completed"
    )

    return {
        "totalOrders": total_orders,
        "completedOrders": completed_orders,
        "cancelledOrders": cancelled_orders,
        "totalRevenue": total_revenue,
        "todayOrders": today_order_count,
        "todayRevenue": today_revenue
    }

# ==============================
# ANALYTICS - DAILY SALES
# ==============================

@router.get("/analytics/daily-sales")
def daily_sales():

    pipeline = [
        {
            "$match": {
                "status": "completed"
            }
        },
        {
            "$group": {
                "_id": {
                    "$dateToString": {
                        "format": "%Y-%m-%d",
                        "date": "$createdAt"
                    }
                },
                "totalOrders": {
                    "$sum": 1
                },
                "totalRevenue": {
                    "$sum": "$totalAmount"
                }
            }
        },
        {
            "$sort": {
                "_id": 1
            }
        }
    ]

    results = list(
        orders_collection.aggregate(pipeline)
    )

    daily_data = []

    for item in results:
        daily_data.append({
            "date": item["_id"],
            "totalOrders": item["totalOrders"],
            "totalRevenue": item["totalRevenue"]
        })

    return daily_data

# ==============================
# ANALYTICS - POPULAR FOODS
# ==============================

@router.get("/analytics/popular-foods")
def popular_foods():

    pipeline = [
        {
            "$match": {
                "status": "completed"
            }
        },
        {
            "$unwind": "$items"
        },
        {
            "$group": {
                "_id": "$items.foodName",
                "totalQuantity": {
                    "$sum": "$items.quantity"
                },
                "totalRevenue": {
                    "$sum": {
                        "$multiply": [
                            "$items.quantity",
                            "$items.price"
                        ]
                    }
                }
            }
        },
        {
            "$sort": {
                "totalQuantity": -1
            }
        }
    ]

    results = list(
        orders_collection.aggregate(pipeline)
    )

    popular_food_data = []

    for item in results:
        popular_food_data.append({
            "foodName": item["_id"],
            "totalQuantity": item["totalQuantity"],
            "totalRevenue": item["totalRevenue"]
        })

    return popular_food_data

# ==============================
# ANALYTICS - DELIVERY SUMMARY
# ==============================

@router.get("/analytics/delivery-summary")
def delivery_summary():

    total_deliveries = deliveries_collection.count_documents({})

    assigned = deliveries_collection.count_documents({
        "status": "assigned"
    })

    picked_up = deliveries_collection.count_documents({
        "status": "picked_up"
    })

    out_for_delivery = deliveries_collection.count_documents({
        "status": "out_for_delivery"
    })

    delivered = deliveries_collection.count_documents({
        "status": "delivered"
    })

    return {
        "totalDeliveries": total_deliveries,
        "assigned": assigned,
        "pickedUp": picked_up,
        "outForDelivery": out_for_delivery,
        "delivered": delivered
    }

# ==============================
# ANALYTICS - PEAK ORDER TIME
# ==============================

@router.get("/analytics/peak-order-time")
def peak_order_time():

    pipeline = [
        {
            "$project": {
                "hour": {
                    "$hour": "$createdAt"
                }
            }
        },
        {
            "$group": {
                "_id": "$hour",
                "totalOrders": {
                    "$sum": 1
                }
            }
        },
        {
            "$sort": {
                "totalOrders": -1
            }
        }
    ]

    results = list(
        orders_collection.aggregate(pipeline)
    )

    peak_data = []

    for item in results:
        peak_data.append({
            "hour": item["_id"],
            "totalOrders": item["totalOrders"]
        })

    return peak_data

# ==============================
# ANALYTICS - MONTHLY SALES
# ==============================

@router.get("/analytics/monthly-sales")
def monthly_sales():

    pipeline = [
        {
            "$match": {
                "status": "completed"
            }
        },
        {
            "$group": {
                "_id": {
                    "year": {
                        "$year": "$createdAt"
                    },
                    "month": {
                        "$month": "$createdAt"
                    }
                },
                "totalOrders": {
                    "$sum": 1
                },
                "totalRevenue": {
                    "$sum": "$totalAmount"
                }
            }
        },
        {
            "$sort": {
                "_id.year": 1,
                "_id.month": 1
            }
        }
    ]

    results = list(
        orders_collection.aggregate(pipeline)
    )

    monthly_data = []

    for item in results:
        monthly_data.append({
            "year": item["_id"]["year"],
            "month": item["_id"]["month"],
            "totalOrders": item["totalOrders"],
            "totalRevenue": item["totalRevenue"]
        })

    return monthly_data


# ==============================
# ADMIN - LIVE NOTIFICATIONS
# ==============================

@router.get("/notifications")
def get_notifications():
    try:
        notifications = list(
            notifications_collection
            .find({})
            .sort("createdAt", -1)
            .limit(20)
        )

        for notification in notifications:
            notification["_id"] = str(notification["_id"])

        unread_count = notifications_collection.count_documents({
            "read": False
        })

        return {
            "notifications": notifications,
            "unreadCount": unread_count
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch notifications: {str(e)}"
        )


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str):
    try:
        result = notifications_collection.update_one(
            {"_id": ObjectId(notification_id)},
            {"$set": {"read": True}}
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Notification not found"
            )

        return {
            "message": "Notification marked as read"
        }

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid notification ID"
        )


@router.patch("/notifications/read-all")
def mark_all_notifications_read():
    try:
        notifications_collection.update_many(
            {"read": False},
            {"$set": {"read": True}}
        )

        return {
            "message": "All notifications marked as read"
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update notifications: {str(e)}"
        )