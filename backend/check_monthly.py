
import asyncio
from app.routes.admin.analytics import get_monthly_sales
from app.database import client

async def main():
    result = await get_monthly_sales(admin={})

    print("ACTUAL MONTHLY SALES ENDPOINT RESULT:")
    for item in result:
        print(item)

    await client.close()

asyncio.run(main())
