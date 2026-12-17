
import asyncio
from collections import defaultdict

from app.database import database, client
from app.routes.admin.analytics import (
    get_order_date,
    is_revenue_order,
    get_order_amount
)

async def main():
    orders = await database.orders.find({}).to_list(length=20000)

    monthly_data = defaultdict(lambda: {
        "totalOrders": 0,
        "totalRevenue": 0.0
    })

    daily_data = defaultdict(lambda: {
        "totalOrders": 0,
        "totalRevenue": 0.0
    })

    for order in orders:
        order_date = get_order_date(order)

        if not order_date:
            continue

        month_key = order_date.strftime("%Y-%m")
        day_key = order_date.strftime("%Y-%m-%d")

        monthly_data[month_key]["totalOrders"] += 1
        daily_data[day_key]["totalOrders"] += 1

        if is_revenue_order(order):
            amount = get_order_amount(order)
            monthly_data[month_key]["totalRevenue"] += amount
            daily_data[day_key]["totalRevenue"] += amount

    print("TOTAL ORDERS:", len(orders))
    print("\nMONTHLY ANALYTICS:")

    for month, data in sorted(monthly_data.items()):
        print(month, data)

    print("\nDAILY ANALYTICS:")

    for day, data in sorted(daily_data.items()):
        print(day, data)

    await client.close()

asyncio.run(main())
