
# from bson import ObjectId
# from fastapi import APIRouter, Depends, HTTPException

# from app.database import database
# from app.security import require_roles


# router = APIRouter(
#     prefix="/api/admin/orders",
#     tags=["Admin Orders"]
# )


# # ==========================================
# # SERIALIZE ORDER
# # ==========================================

# def serialize_order(order):
#     order["order_id"] = str(order.pop("_id"))
#     return order


# # ==========================================
# # GET RESTAURANT IDS FROM ORDER
# # ==========================================


# def get_id_string(value):
#     if isinstance(value, dict):
#         value = value.get("_id") or value.get("id")

#     if value is None:
#         return None

#     value = str(value)

#     if ObjectId.is_valid(value):
#         return value

#     return None


# async def attach_restaurant_names(orders):

#     all_restaurant_ids = set()
#     food_ids = set()

#     # Collect restaurant IDs and food IDs from orders
#     for order in orders:

#         for field in ["restaurant_id", "restaurantId"]:
#             restaurant_id = get_id_string(order.get(field))
#             if restaurant_id:
#                 all_restaurant_ids.add(restaurant_id)

#         statuses = order.get("restaurant_statuses", {})

#         if isinstance(statuses, dict):
#             for restaurant_id in statuses.keys():
#                 restaurant_id = get_id_string(restaurant_id)
#                 if restaurant_id:
#                     all_restaurant_ids.add(restaurant_id)

#         for item in order.get("items", []):
#             food_id = get_id_string(item.get("food_id"))
#             if food_id:
#                 food_ids.add(food_id)

#     # Look up food documents for older orders
#     food_map = {}

#     if food_ids:
#         food_object_ids = [
#             ObjectId(food_id) for food_id in food_ids
#         ]

#         foods = await database.foods.find(
#             {"_id": {"$in": food_object_ids}},
#             {
#                 "_id": 1,
#                 "restaurant_id": 1,
#                 "restaurantId": 1,
#                 "restaurant_name": 1,
#                 "restaurantName": 1,
#             },
#         ).to_list(length=2000)

#         for food in foods:
#             food_map[str(food["_id"])] = food

#     # Collect restaurant IDs from food documents
#     for food in food_map.values():

#         restaurant_id = (
#             get_id_string(food.get("restaurant_id"))
#             or get_id_string(food.get("restaurantId"))
#         )

#         if restaurant_id:
#             all_restaurant_ids.add(restaurant_id)

#     # Look up restaurant documents
#     restaurant_map = {}

#     if all_restaurant_ids:

#         restaurant_object_ids = [
#             ObjectId(restaurant_id)
#             for restaurant_id in all_restaurant_ids
#         ]

#         restaurants = await database.restaurants.find(
#             {"_id": {"$in": restaurant_object_ids}},
#             {
#                 "_id": 1,
#                 "name": 1,
#                 "restaurant_name": 1,
#                 "restaurantName": 1,
#                 "title": 1,
#             },
#         ).to_list(length=1000)

#         for restaurant in restaurants:

#             restaurant_id = str(restaurant["_id"])

#             restaurant_name = (
#                 restaurant.get("name")
#                 or restaurant.get("restaurant_name")
#                 or restaurant.get("restaurantName")
#                 or restaurant.get("title")
#                 or "Restaurant"
#             )

#             restaurant_map[restaurant_id] = restaurant_name

#     # Attach restaurant names to individual items and orders
#     for order in orders:

#         names = []

#         for item in order.get("items", []):

#             food_id = get_id_string(item.get("food_id"))
#             food = food_map.get(food_id) if food_id else None

#             restaurant_id = (
#                 get_id_string(item.get("restaurant_id"))
#                 or get_id_string(item.get("restaurantId"))
#             )

#             if not restaurant_id and food:
#                 restaurant_id = (
#                     get_id_string(food.get("restaurant_id"))
#                     or get_id_string(food.get("restaurantId"))
#                 )

#             restaurant_name = None

#             if restaurant_id:
#                 restaurant_name = restaurant_map.get(restaurant_id)

#             if not restaurant_name and food:
#                 restaurant_name = (
#                     food.get("restaurant_name")
#                     or food.get("restaurantName")
#                 )

#             if not restaurant_name:
#                 restaurant_name = (
#                     item.get("restaurant_name")
#                     or item.get("restaurantName")
#                 )

#             if restaurant_name:
#                 item["restaurant_name"] = restaurant_name
#                 names.append(restaurant_name)

#             if restaurant_id:
#                 item["restaurant_id"] = restaurant_id

#         # Include any order-level restaurant IDs
#         for field in ["restaurant_id", "restaurantId"]:
#             restaurant_id = get_id_string(order.get(field))

#             if restaurant_id and restaurant_map.get(restaurant_id):
#                 names.append(restaurant_map[restaurant_id])

#         statuses = order.get("restaurant_statuses", {})

#         if isinstance(statuses, dict):
#             for restaurant_id in statuses.keys():
#                 restaurant_id = get_id_string(restaurant_id)

#                 if restaurant_id and restaurant_map.get(restaurant_id):
#                     names.append(restaurant_map[restaurant_id])

#         names = list(dict.fromkeys(names))

#         order["restaurant_name"] = (
#             ", ".join(names)
#             if names
#             else "Restaurant details unavailable"
#         )

#     return orders

# # ==========================================
# # GET ALL CUSTOMER ORDERS
# # ADMIN CAN VIEW AND MONITOR ALL ORDERS
# # ==========================================

# @router.get("/")
# async def get_all_orders(
#     admin: dict = Depends(require_roles("admin"))
# ):
#     try:

#         orders = await database.orders.find(
#             {}
#         ).sort(
#             [
#                 ("created_at", -1),
#                 ("createdAt", -1)
#             ]
#         ).to_list(length=1000)

#         # Add restaurant names
#         orders = await attach_restaurant_names(orders)

#         serialized_orders = [
#             serialize_order(order)
#             for order in orders
#         ]

#         return {
#             "success": True,
#             "total_orders": len(serialized_orders),
#             "orders": serialized_orders
#         }

#     except Exception as e:

#         print("Admin orders error:", str(e))

#         raise HTTPException(
#             status_code=500,
#             detail="Unable to fetch orders"
#         )


# # ==========================================
# # GET ONE ORDER DETAILS
# # ==========================================

# @router.get("/{order_id}")
# async def get_order_details(
#     order_id: str,
#     admin: dict = Depends(require_roles("admin"))
# ):
#     try:

#         if not ObjectId.is_valid(order_id):
#             raise HTTPException(
#                 status_code=400,
#                 detail="Invalid order ID"
#             )

#         order = await database.orders.find_one({
#             "_id": ObjectId(order_id)
#         })

#         if not order:
#             raise HTTPException(
#                 status_code=404,
#                 detail="Order not found"
#             )

#         # Add restaurant name
#         enriched_orders = await attach_restaurant_names([order])

#         return {
#             "success": True,
#             "order": serialize_order(enriched_orders[0])
#         }

#     except HTTPException:
#         raise

#     except Exception as e:

#         print("Admin order details error:", str(e))

#         raise HTTPException(
#             status_code=500,
#             detail="Unable to fetch order details"
#         )




from bson import ObjectId
from pymongo import ReturnDocument
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.security import require_roles


router = APIRouter(
    prefix="/api/admin/orders",
    tags=["Admin Orders"]
)


# ==========================================
# SERIALIZE ORDER
# ==========================================

def serialize_order(order):
    order["order_id"] = str(order.pop("_id"))
    return order


# ==========================================
# GET RESTAURANT IDS FROM ORDER
# ==========================================

def get_id_string(value):
    if isinstance(value, dict):
        value = value.get("_id") or value.get("id")

    if value is None:
        return None

    value = str(value)

    if ObjectId.is_valid(value):
        return value

    return None


async def attach_restaurant_names(orders):

    all_restaurant_ids = set()
    food_ids = set()

    for order in orders:

        for field in ["restaurant_id", "restaurantId"]:
            restaurant_id = get_id_string(order.get(field))
            if restaurant_id:
                all_restaurant_ids.add(restaurant_id)

        statuses = order.get("restaurant_statuses", {})

        if isinstance(statuses, dict):
            for restaurant_id in statuses.keys():
                restaurant_id = get_id_string(restaurant_id)
                if restaurant_id:
                    all_restaurant_ids.add(restaurant_id)

        for item in order.get("items", []):
            food_id = get_id_string(item.get("food_id"))
            if food_id:
                food_ids.add(food_id)

    # Look up food documents
    food_map = {}

    if food_ids:
        food_object_ids = [
            ObjectId(food_id) for food_id in food_ids
        ]

        foods = await database.foods.find(
            {"_id": {"$in": food_object_ids}},
            {
                "_id": 1,
                "restaurant_id": 1,
                "restaurantId": 1,
                "restaurant_name": 1,
                "restaurantName": 1,
            },
        ).to_list(length=2000)

        for food in foods:
            food_map[str(food["_id"])] = food

    # Collect restaurant IDs from food documents
    for food in food_map.values():

        restaurant_id = (
            get_id_string(food.get("restaurant_id"))
            or get_id_string(food.get("restaurantId"))
        )

        if restaurant_id:
            all_restaurant_ids.add(restaurant_id)

    # Look up restaurants
    restaurant_map = {}

    if all_restaurant_ids:

        restaurant_object_ids = [
            ObjectId(restaurant_id)
            for restaurant_id in all_restaurant_ids
        ]

        restaurants = await database.restaurants.find(
            {"_id": {"$in": restaurant_object_ids}},
            {
                "_id": 1,
                "name": 1,
                "restaurant_name": 1,
                "restaurantName": 1,
                "title": 1,
            },
        ).to_list(length=1000)

        for restaurant in restaurants:

            restaurant_id = str(restaurant["_id"])

            restaurant_name = (
                restaurant.get("name")
                or restaurant.get("restaurant_name")
                or restaurant.get("restaurantName")
                or restaurant.get("title")
                or "Restaurant"
            )

            restaurant_map[restaurant_id] = restaurant_name

    # Attach restaurant names to orders and items
    for order in orders:

        names = []

        for item in order.get("items", []):

            food_id = get_id_string(item.get("food_id"))
            food = food_map.get(food_id) if food_id else None

            restaurant_id = (
                get_id_string(item.get("restaurant_id"))
                or get_id_string(item.get("restaurantId"))
            )

            if not restaurant_id and food:
                restaurant_id = (
                    get_id_string(food.get("restaurant_id"))
                    or get_id_string(food.get("restaurantId"))
                )

            restaurant_name = None

            if restaurant_id:
                restaurant_name = restaurant_map.get(restaurant_id)

            if not restaurant_name and food:
                restaurant_name = (
                    food.get("restaurant_name")
                    or food.get("restaurantName")
                )

            if not restaurant_name:
                restaurant_name = (
                    item.get("restaurant_name")
                    or item.get("restaurantName")
                )

            if restaurant_name:
                item["restaurant_name"] = restaurant_name
                names.append(restaurant_name)

            if restaurant_id:
                item["restaurant_id"] = restaurant_id

        for field in ["restaurant_id", "restaurantId"]:
            restaurant_id = get_id_string(order.get(field))

            if restaurant_id and restaurant_map.get(restaurant_id):
                names.append(restaurant_map[restaurant_id])

        statuses = order.get("restaurant_statuses", {})

        if isinstance(statuses, dict):
            for restaurant_id in statuses.keys():
                restaurant_id = get_id_string(restaurant_id)

                if restaurant_id and restaurant_map.get(restaurant_id):
                    names.append(restaurant_map[restaurant_id])

        names = list(dict.fromkeys(names))

        order["restaurant_name"] = (
            ", ".join(names)
            if names
            else "Restaurant details unavailable"
        )

    return orders


# ==========================================
# GET ALL CUSTOMER ORDERS
# ==========================================

@router.get("/")
async def get_all_orders(
    admin: dict = Depends(require_roles("admin"))
):
    try:

        orders = await database.orders.find(
            {}
        ).sort(
            [
                ("created_at", -1),
                ("createdAt", -1)
            ]
        ).to_list(length=1000)

        orders = await attach_restaurant_names(orders)

        serialized_orders = [
            serialize_order(order)
            for order in orders
        ]

        return {
            "success": True,
            "total_orders": len(serialized_orders),
            "orders": serialized_orders
        }

    except Exception as e:

        print("Admin orders error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch orders"
        )


# ==========================================
# GET ONE ORDER DETAILS
# ==========================================

@router.get("/{order_id}")
async def get_order_details(
    order_id: str,
    admin: dict = Depends(require_roles("admin"))
):
    try:

        if not ObjectId.is_valid(order_id):
            raise HTTPException(
                status_code=400,
                detail="Invalid order ID"
            )

        order = await database.orders.find_one({
            "_id": ObjectId(order_id)
        })

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        enriched_orders = await attach_restaurant_names([order])

        return {
            "success": True,
            "order": serialize_order(enriched_orders[0])
        }

    except HTTPException:
        raise

    except Exception as e:

        print("Admin order details error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch order details"
        )


# ==========================================
# CONFIRM COD PAYMENT AND ALLOCATE TABLE
# ==========================================

@router.post("/{order_id}/confirm-cod-payment")
async def confirm_cod_payment(
    order_id: str,
    admin: dict = Depends(require_roles("admin"))
):
    table_id = None
    order_object_id = None
    table_claimed = False

    try:

        # Validate order ID
        if not ObjectId.is_valid(order_id):
            raise HTTPException(
                status_code=400,
                detail="Invalid order ID"
            )

        order_object_id = ObjectId(order_id)

        # Find order
        order = await database.orders.find_one({
            "_id": order_object_id
        })

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        # Only dine-in orders are supported by this action
        delivery_type = str(
            order.get("delivery_type", "")
        ).lower().strip()

        if delivery_type != "dine_in":
            raise HTTPException(
                status_code=400,
                detail="This action is only for dine-in orders"
            )

        # Only COD orders are supported
        payment_method = str(
            order.get("payment_method", "")
        ).lower().strip()

        if payment_method not in [
            "cash on delivery",
            "cod"
        ]:
            raise HTTPException(
                status_code=400,
                detail="This order is not a Cash on Delivery order"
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

        # If a table is already assigned, return existing allocation
        if (
            order.get("table_id")
            and order.get("table_number")
            and str(order.get("payment_status", "")).lower() == "paid"
        ):
            return {
                "success": True,
                "message": "Payment was already confirmed and table is assigned",
                "payment_status": "Paid",
                "table_id": str(order.get("table_id")),
                "table_number": order.get("table_number"),
                "table_allocation_status": "Allocated"
            }

        # Confirm payment
        await database.orders.update_one(
            {"_id": order_object_id},
            {
                "$set": {
                    "payment_status": "Paid",
                    "payment_confirmed_at": datetime.now(timezone.utc),
                    "table_allocation_status": "Pending"
                }
            }
        )

        # Lock allocation for this order to prevent duplicate allocation
        locked_order = await database.orders.find_one_and_update(
            {
                "_id": order_object_id,
                "payment_status": "Paid",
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
                    "table_allocation_status": "Allocating"
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not locked_order:

            latest_order = await database.orders.find_one({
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

        # Find available shared tables that fit the guest count.
        # Smallest suitable table is selected first.
        available_tables = await database.tables.find(
            {
                "manual_status": "Available",
                "capacity": {"$gte": guest_count}
            }
        ).sort(
            [
                ("capacity", 1),
                ("table_number_key", 1)
            ]
        ).to_list(length=500)

        customer_id = (
            order.get("customer_id")
            or order.get("user_id")
            or order.get("customer")
        )

        # Try to claim a suitable table atomically
        for table in available_tables:

            claimed_table = await database.tables.find_one_and_update(
                {
                    "_id": table["_id"],
                    "manual_status": "Available"
                },
                {
                    "$set": {
                        "manual_status": "Occupied",
                        "reserved_order_number": order.get("order_number"),
                        "reserved_customer_id": str(customer_id) if customer_id else None,
                        "occupied_at": __import__("datetime").datetime.utcnow()
                    }
                },
                return_document=ReturnDocument.AFTER
            )

            if claimed_table:
                table_id = claimed_table["_id"]
                table_claimed = True
                break

        # No available table
        if not table_claimed:

            await database.orders.update_one(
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
                "message": "Payment confirmed, but no suitable table is currently available",
                "payment_status": "Paid",
                "table_allocation_status": "NeedsManualAllocation",
                "table_number": None
            }

        # Save allocated table details in the order
        updated_order = await database.orders.find_one_and_update(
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

            # Release table if saving the order fails
            await database.tables.update_one(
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

            raise HTTPException(
                status_code=500,
                detail="Unable to save table allocation"
            )

        return {
            "success": True,
            "message": "COD payment confirmed and table allocated successfully",
            "payment_status": "Paid",
            "table_allocation_status": "Allocated",
            "table_id": str(table_id),
            "table_number": updated_order.get("table_number"),
            "guest_count": guest_count
        }

    except HTTPException:
        raise

    except Exception as e:

        print("COD payment and table allocation error:", str(e))

        # Release a claimed table if an unexpected error occurs
        if table_claimed and table_id and order_object_id:

            try:
                original_order = await database.orders.find_one({
                    "_id": order_object_id
                })

                await database.tables.update_one(
                    {
                        "_id": table_id,
                        "reserved_order_number": (
                            original_order.get("order_number")
                            if original_order
                            else None
                        )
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

            except Exception as release_error:
                print("Table release error:", str(release_error))

        # Keep payment confirmed, but make allocation retryable
        if order_object_id:

            try:
                await database.orders.update_one(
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

            except Exception as update_error:
                print("Order allocation status update error:", str(update_error))

        raise HTTPException(
            status_code=500,
            detail="Unable to confirm payment and allocate table"
        )
