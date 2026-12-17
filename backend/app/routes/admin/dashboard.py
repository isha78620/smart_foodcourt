
# import asyncio
# import time
# from fastapi import APIRouter, Depends, HTTPException
# from app.database import database
# from app.security import require_roles

# router = APIRouter(
#     prefix="/api/admin/dashboard",
#     tags=["Admin Dashboard"]
# )

# _admin_dashboard_cache: dict = {"expires_at": 0.0, "data": None}
# ADMIN_DASHBOARD_CACHE_TTL_SECONDS = 8.0


# @router.get("")
# async def get_admin_dashboard(
#     admin: dict = Depends(require_roles("admin"))
# ):
#     now = time.monotonic()
#     if _admin_dashboard_cache["data"] is not None and now < _admin_dashboard_cache["expires_at"]:
#         return _admin_dashboard_cache["data"]

#     try:
#         (
#             total_orders,
#             placed_orders,
#             completed_orders,
#             cancelled_orders,
#             total_deliveries,
#             delivered_orders,
#             total_inventory_items,
#             total_ingredients,
#             inventory_items,
#         ) = await asyncio.gather(
#             database.orders.count_documents({}),
#             database.orders.count_documents({
#                 "$or": [
#                     {"order_status": {"$in": ["Placed", "placed"]}},
#                     {"status": {"$in": ["Placed", "placed"]}}
#                 ]
#             }),
#             database.orders.count_documents({
#                 "$or": [
#                     {"order_status": {"$in": ["Completed", "Delivered", "completed", "delivered"]}},
#                     {"status": {"$in": ["Completed", "Delivered", "completed", "delivered"]}}
#                 ]
#             }),
#             database.orders.count_documents({
#                 "$or": [
#                     {"order_status": {"$in": ["Cancelled", "Canceled", "Rejected", "cancelled", "canceled", "rejected"]}},
#                     {"status": {"$in": ["Cancelled", "Canceled", "Rejected", "cancelled", "canceled", "rejected"]}}
#                 ]
#             }),
#             database.deliveries.count_documents({}),
#             database.deliveries.count_documents({
#                 "$or": [
#                     {"delivery_status": {"$in": ["Delivered", "delivered"]}},
#                     {"status": {"$in": ["Delivered", "delivered"]}}
#                 ]
#             }),
#             database.inventory.count_documents({}),
#             database.ingredients.count_documents({}),
#             database.inventory.find(
#                 {},
#                 {"ingredient_name": 1, "quantity": 1, "minimum_stock": 1, "minimumStock": 1, "unit": 1},
#             ).to_list(length=1000),
#         )

#         inventory_stock = [
#             {
#                 "name": item.get("ingredient_name", "Unknown"),
#                 "quantity": float(item.get("quantity", 0) or 0),
#                 "minimumStock": float(item.get("minimum_stock", item.get("minimumStock", 0)) or 0),
#                 "unit": item.get("unit", "")
#             }
#             for item in inventory_items
#         ]

#         payload = {
#             "success": True,
#             "totalOrders": total_orders,
#             "placedOrders": placed_orders,
#             "completedOrders": completed_orders,
#             "cancelledOrders": cancelled_orders,
#             "totalDeliveries": total_deliveries,
#             "deliveredOrders": delivered_orders,
#             "totalInventoryItems": total_inventory_items,
#             "totalIngredients": total_ingredients,
#             "inventoryStock": inventory_stock
#         }
#         _admin_dashboard_cache["data"] = payload
#         _admin_dashboard_cache["expires_at"] = now + ADMIN_DASHBOARD_CACHE_TTL_SECONDS
#         return payload

#     except Exception as e:
#         print("Admin dashboard error:", str(e))
#         raise HTTPException(
#             status_code=500,
#             detail="Unable to load dashboard statistics"
#         )


import asyncio
import time
from fastapi import APIRouter, Depends, HTTPException
from app.database import database
from app.security import require_roles

router = APIRouter(
    prefix="/api/admin/dashboard",
    tags=["Admin Dashboard"]
)

_admin_dashboard_cache: dict = {"expires_at": 0.0, "data": None}
ADMIN_DASHBOARD_CACHE_TTL_SECONDS = 8.0


@router.get("/")
async def get_admin_dashboard(
    admin: dict = Depends(require_roles("admin"))
):
    now = time.monotonic()
    if _admin_dashboard_cache["data"] is not None and now < _admin_dashboard_cache["expires_at"]:
        return _admin_dashboard_cache["data"]

    try:
        (
            total_orders,
            placed_orders,
            completed_orders,
            cancelled_orders,
            total_deliveries,
            delivered_orders,
            total_inventory_items,
            total_ingredients,
            inventory_items,
        ) = await asyncio.gather(
            database.orders.count_documents({}),
            database.orders.count_documents({
                "$or": [
                    {"order_status": {"$in": ["Placed", "placed"]}},
                    {"status": {"$in": ["Placed", "placed"]}}
                ]
            }),
            database.orders.count_documents({
                "$or": [
                    {"order_status": {"$in": ["Completed", "Delivered", "completed", "delivered"]}},
                    {"status": {"$in": ["Completed", "Delivered", "completed", "delivered"]}}
                ]
            }),
            database.orders.count_documents({
                "$or": [
                    {"order_status": {"$in": ["Cancelled", "Canceled", "Rejected", "cancelled", "canceled", "rejected"]}},
                    {"status": {"$in": ["Cancelled", "Canceled", "Rejected", "cancelled", "canceled", "rejected"]}}
                ]
            }),
            database.deliveries.count_documents({}),
            database.deliveries.count_documents({
                "$or": [
                    {"delivery_status": {"$in": ["Delivered", "delivered"]}},
                    {"status": {"$in": ["Delivered", "delivered"]}}
                ]
            }),
            database.inventory.count_documents({}),
            database.ingredients.count_documents({}),
            database.inventory.find(
                {},
                {"ingredient_name": 1, "quantity": 1, "minimum_stock": 1, "minimumStock": 1, "unit": 1},
            ).to_list(length=1000),
        )

        inventory_stock = [
            {
                "name": item.get("ingredient_name", "Unknown"),
                "quantity": float(item.get("quantity", 0) or 0),
                "minimumStock": float(item.get("minimum_stock", item.get("minimumStock", 0)) or 0),
                "unit": item.get("unit", "")
            }
            for item in inventory_items
        ]

        payload = {
            "success": True,
            "totalOrders": total_orders,
            "placedOrders": placed_orders,
            "completedOrders": completed_orders,
            "cancelledOrders": cancelled_orders,
            "totalDeliveries": total_deliveries,
            "deliveredOrders": delivered_orders,
            "totalInventoryItems": total_inventory_items,
            "totalIngredients": total_ingredients,
            "inventoryStock": inventory_stock
        }
        _admin_dashboard_cache["data"] = payload
        _admin_dashboard_cache["expires_at"] = now + ADMIN_DASHBOARD_CACHE_TTL_SECONDS
        return payload

    except Exception as e:
        print("Admin dashboard error:", str(e))
        raise HTTPException(
            status_code=500,
            detail="Unable to load dashboard statistics"
        )