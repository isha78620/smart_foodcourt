
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends

from app.database import database
from app.security import require_roles


router = APIRouter(
    prefix="/api/admin/analytics",
    tags=["Admin Analytics"]
)

INDIA_TZ = ZoneInfo("Asia/Kolkata")
MAX_ANALYTICS_ORDERS = 20000


# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def get_order_status(order: dict) -> str:
    status = (
        order.get("order_status")
        or order.get("status")
        or ""
    )
    return str(status).strip().lower()


def is_completed(order: dict) -> bool:
    # Check the overall order status.
    if get_order_status(order) in {"completed", "delivered"}:
        return True

    # Check restaurant-specific statuses.
    restaurant_statuses = order.get("restaurant_statuses", {})

    if isinstance(restaurant_statuses, dict) and restaurant_statuses:
        return all(
            str(status).strip().lower() in {"completed", "delivered"}
            for status in restaurant_statuses.values()
        )

    # Check nested restaurant orders.
    restaurant_orders = order.get("restaurant_orders", [])

    if isinstance(restaurant_orders, list) and restaurant_orders:
        return all(
            str(
                restaurant_order.get("order_status")
                or restaurant_order.get("status")
                or ""
            ).strip().lower() in {"completed", "delivered"}
            for restaurant_order in restaurant_orders
            if isinstance(restaurant_order, dict)
        )

    return False


def is_cancelled(order: dict) -> bool:
    return get_order_status(order) in {
        "cancelled",
        "canceled",
        "rejected"
    }


def is_paid(order: dict) -> bool:
    payment_status = str(
        order.get("payment_status")
        or order.get("paymentStatus")
        or ""
    ).strip().lower()

    paid_statuses = {
        "paid",
        "completed",
        "success",
        "successful",
        "captured"
    }

    return (
        payment_status in paid_statuses
        or order.get("payment_collected") is True
    )

# def get_order_status(order: dict) -> str:
#     return str(
#         order.get("order_status")
#         or order.get("status")
#         or ""
#     ).strip().lower()


# def is_cancelled(order: dict) -> bool:
#     return get_order_status(order) in {
#         "cancelled",
#         "canceled",
#         "rejected"
#     }


# def is_paid(order: dict) -> bool:
#     payment_status = str(
#         order.get("payment_status") or ""
#     ).strip().lower()

#     return payment_status in {
#         "paid",
#         "completed",
#         "success",
#         "successful",
#         "captured"
#     }


def get_order_amount(order: dict) -> float:
    amount = (
        order.get("total_price")
        or order.get("totalAmount")
        or order.get("total_amount")
    )

    if amount is not None:
        try:
            return float(amount)
        except (TypeError, ValueError):
            pass

    # Fallback: calculate from item subtotals.
    items = get_order_items(order)

    return sum(
        safe_number(
            item.get("subtotal"),
            safe_number(item.get("price")) *
            safe_number(item.get("quantity", 1))
        )
        for item in items
    )


def safe_number(value, default=0.0) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return default


def get_order_date(order: dict):
    value = (
        order.get("created_at")
        or order.get("createdAt")
        or order.get("order_date")
        or order.get("orderDate")
    )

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

    return value.astimezone(INDIA_TZ)


def get_order_items(order: dict) -> list:
    items = order.get("items")

    if isinstance(items, list) and items:
        return items

    # Support older orders that store items inside restaurant_orders.
    restaurant_orders = order.get("restaurant_orders", [])

    combined_items = []

    if isinstance(restaurant_orders, list):
        for restaurant_order in restaurant_orders:
            if isinstance(restaurant_order, dict):
                nested_items = restaurant_order.get("items", [])

                if isinstance(nested_items, list):
                    combined_items.extend(nested_items)

    return combined_items


async def load_orders() -> list:
    return await database.orders.find({}).to_list(
        length=MAX_ANALYTICS_ORDERS
    )


async def load_deliveries() -> list:
    return await database.deliveries.find({}).to_list(
        length=MAX_ANALYTICS_ORDERS
    )


def is_revenue_order(order: dict) -> bool:
    return is_paid(order) and not is_cancelled(order)


# ---------------------------------------------------------
# 1. ANALYTICS SUMMARY
# GET /api/admin/analytics/summary
# ---------------------------------------------------------

@router.get("/summary")
async def get_analytics_summary(
    admin: dict = Depends(require_roles("admin"))
):
    orders = await load_orders()

    today = datetime.now(INDIA_TZ).date()

    total_orders = len(orders)
    completed_orders = 0
    cancelled_orders = 0
    today_orders = 0
    total_revenue = 0.0
    today_revenue = 0.0

    for order in orders:
        status = get_order_status(order)

        # if status in {"completed", "delivered"}:
        #     completed_orders += 1
        if is_completed(order):
            completed_orders += 1

        if is_cancelled(order):
            cancelled_orders += 1

        order_date = get_order_date(order)

        if order_date and order_date.date() == today:
            today_orders += 1

        if is_revenue_order(order):
            amount = get_order_amount(order)
            total_revenue += amount

            if order_date and order_date.date() == today:
                today_revenue += amount

    return {
        "totalOrders": total_orders,
        "completedOrders": completed_orders,
        "cancelledOrders": cancelled_orders,
        "totalRevenue": round(total_revenue, 2),
        "todayOrders": today_orders,
        "todayRevenue": round(today_revenue, 2)
    }


# ---------------------------------------------------------
# 2. DAILY SALES
# GET /api/admin/analytics/daily-sales
# ---------------------------------------------------------

@router.get("/daily-sales")
async def get_daily_sales(
    admin: dict = Depends(require_roles("admin"))
):
    orders = await load_orders()

    daily_data = {}

    for order in orders:
        order_date = get_order_date(order)

        if not order_date:
            continue

        date_key = order_date.strftime("%Y-%m-%d")

        if date_key not in daily_data:
            daily_data[date_key] = {
                "date": date_key,
                "totalOrders": 0,
                "totalRevenue": 0.0
            }

        daily_data[date_key]["totalOrders"] += 1

        if is_revenue_order(order):
            daily_data[date_key]["totalRevenue"] += (
                get_order_amount(order)
            )

    result = sorted(
        daily_data.values(),
        key=lambda item: item["date"]
    )

    for item in result:
        item["totalRevenue"] = round(
            item["totalRevenue"], 2
        )

    return result


# ---------------------------------------------------------
# 3. POPULAR FOODS
# GET /api/admin/analytics/popular-foods
# ---------------------------------------------------------

@router.get("/popular-foods")
async def get_popular_foods(
    admin: dict = Depends(require_roles("admin"))
):
    orders = await load_orders()

    food_data = {}

    for order in orders:
        if not is_revenue_order(order):
            continue

        items = get_order_items(order)

        for item in items:
            if not isinstance(item, dict):
                continue

            food_name = (
                item.get("name")
                or item.get("foodName")
                or "Unknown Food"
            )

            quantity = safe_number(
                item.get("quantity", 1)
            )

            subtotal = safe_number(
                item.get("subtotal"),
                safe_number(item.get("price")) * quantity
            )

            if food_name not in food_data:
                food_data[food_name] = {
                    "foodName": food_name,
                    "totalQuantity": 0,
                    "totalRevenue": 0.0
                }

            food_data[food_name]["totalQuantity"] += quantity
            food_data[food_name]["totalRevenue"] += subtotal

    result = sorted(
        food_data.values(),
        key=lambda item: item["totalQuantity"],
        reverse=True
    )

    for item in result:
        item["totalRevenue"] = round(
            item["totalRevenue"], 2
        )

    return result


# ---------------------------------------------------------
# 4. DELIVERY SUMMARY
# GET /api/admin/analytics/delivery-summary
# ---------------------------------------------------------

@router.get("/delivery-summary")
async def get_delivery_summary(
    admin: dict = Depends(require_roles("admin"))
):
    deliveries = await load_deliveries()

    summary = {
        "totalDeliveries": len(deliveries),
        "assigned": 0,
        "pickedUp": 0,
        "outForDelivery": 0,
        "delivered": 0
    }

    for delivery in deliveries:
        status = str(
            delivery.get("status") or ""
        ).strip().lower()

        if status == "assigned":
            summary["assigned"] += 1

        elif status == "picked_up":
            summary["pickedUp"] += 1

        elif status == "out_for_delivery":
            summary["outForDelivery"] += 1

        elif status == "delivered":
            summary["delivered"] += 1

    return summary


# ---------------------------------------------------------
# 5. PEAK ORDER TIME
# GET /api/admin/analytics/peak-order-time
# ---------------------------------------------------------

@router.get("/peak-order-time")
async def get_peak_order_time(
    admin: dict = Depends(require_roles("admin"))
):
    orders = await load_orders()

    hourly_data = {}

    for order in orders:
        order_date = get_order_date(order)

        if not order_date:
            continue

        hour = order_date.hour

        if hour not in hourly_data:
            hourly_data[hour] = {
                "hour": f"{hour:02d}:00",
                "totalOrders": 0
            }

        hourly_data[hour]["totalOrders"] += 1

    return sorted(
        hourly_data.values(),
        key=lambda item: item["hour"]
    )


# ---------------------------------------------------------
# 6. MONTHLY SALES
# GET /api/admin/analytics/monthly-sales
# ---------------------------------------------------------

@router.get("/monthly-sales")
async def get_monthly_sales(
    admin: dict = Depends(require_roles("admin"))
):
    orders = await load_orders()

    monthly_data = {}

    for order in orders:
        order_date = get_order_date(order)

        if not order_date:
            continue

        year = order_date.year
        month = order_date.month
        key = f"{year}-{month:02d}"

        if key not in monthly_data:
            monthly_data[key] = {
                "year": year,
                "month": month,
                "totalOrders": 0,
                "totalRevenue": 0.0
            }

        monthly_data[key]["totalOrders"] += 1

        if is_revenue_order(order):
            monthly_data[key]["totalRevenue"] += (
                get_order_amount(order)
            )

    result = sorted(
        monthly_data.values(),
        key=lambda item: (item["year"], item["month"])
    )

    for item in result:
        item["totalRevenue"] = round(
            item["totalRevenue"], 2
        )

    return result


@router.get("/debug-source")
async def debug_analytics_source(
    admin: dict = Depends(require_roles("admin"))
):
    orders = await load_orders()

    status_counts = {}
    payment_counts = {}

    completed_count = 0
    paid_count = 0
    revenue_count = 0
    revenue_total = 0.0
    date_count = 0

    for order in orders:
        status = get_order_status(order) or "missing"

        payment = str(
            order.get("payment_status")
            or order.get("paymentStatus")
            or "missing"
        ).strip().lower()

        status_counts[status] = status_counts.get(status, 0) + 1
        payment_counts[payment] = payment_counts.get(payment, 0) + 1

        if is_completed(order):
            completed_count += 1

        if is_paid(order):
            paid_count += 1

        if is_revenue_order(order):
            revenue_count += 1
            revenue_total += get_order_amount(order)

        if get_order_date(order):
            date_count += 1

    # Keep this OUTSIDE the for loop.
    summary_test = await get_analytics_summary(admin=admin)

    return {
        "database": database.name,
        "total_orders_loaded": len(orders),
        "status_counts": status_counts,
        "payment_status_counts": payment_counts,
        "completed_orders_detected": completed_count,
        "paid_orders_detected": paid_count,
        "revenue_orders_detected": revenue_count,
        "calculated_revenue": round(revenue_total, 2),
        "orders_with_valid_dates": date_count,
        "summary_function_result": summary_test
    }
