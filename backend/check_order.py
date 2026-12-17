
import asyncio
from app.database import database, client

async def main():
    print("Database:", database.name)

    print("\nTotal orders:", await database.orders.count_documents({}))

    for order_number in [
        "SFC-D754AB6D57",
        "SFC-BFCF3069C2"
    ]:
        order = await database.orders.find_one(
            {"order_number": order_number},
            {
                "_id": 0,
                "order_number": 1,
                "created_at": 1,
                "payment_status": 1,
                "total_price": 1
            }
        )

        print(f"\n{order_number}:")
        print(order)

    await client.close()

asyncio.run(main())
