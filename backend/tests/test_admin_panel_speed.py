import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from bson import ObjectId

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.routes.admin import dashboard as admin_dash_routes  # noqa: E402
from app.routes.admin import orders as admin_orders_routes  # noqa: E402
from app.security import get_current_user  # noqa: E402

BIG_IMG = "data:image/png;base64," + ("X" * 40000)


class AsyncCursorStub:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, *args, **kwargs):
        return self

    async def to_list(self, length=None):
        return list(self._docs[:length] if length is not None else self._docs)


class AsyncColStub:
    def __init__(self, docs):
        self.docs = list(docs)
        self.last_projection = None

    async def count_documents(self, query):
        return len(self.docs)

    def find(self, query=None, projection=None):
        self.last_projection = projection
        out = []
        for d in self.docs:
            if projection:
                item = {"_id": d["_id"]}
                for k, v in projection.items():
                    if v and k in d:
                        item[k] = d[k]
                out.append(item)
            else:
                out.append(dict(d))
        return AsyncCursorStub(out)


class FakeAsyncDb:
    def __init__(self, orders=None, deliveries=None, inventory=None, ingredients=None, foods=None, restaurants=None):
        self.orders = AsyncColStub(orders or [])
        self.deliveries = AsyncColStub(deliveries or [])
        self.inventory = AsyncColStub(inventory or [])
        self.ingredients = AsyncColStub(ingredients or [])
        self.foods = AsyncColStub(foods or [])
        self.restaurants = AsyncColStub(restaurants or [])


class AdminPanelSpeedTests(unittest.TestCase):
    def setUp(self):
        admin_dash_routes._admin_dashboard_cache["data"] = None
        admin_dash_routes._admin_dashboard_cache["expires_at"] = 0.0
        app.dependency_overrides[get_current_user] = lambda: {
            "_id": ObjectId(),
            "role": "admin",
            "email": "admin@test.com",
        }

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_admin_orders_projects_foods_and_restaurants_without_images(self):
        rid = ObjectId()
        fid = ObjectId()
        fake_db = FakeAsyncDb(
            orders=[{
                "_id": ObjectId(),
                "order_number": "SFC-99",
                "items": [{"food_id": str(fid), "name": "Burger", "quantity": 1}],
                "order_status": "Placed",
            }],
            foods=[{
                "_id": fid,
                "restaurant_id": str(rid),
                "image": BIG_IMG,
                "images": [BIG_IMG],
            }],
            restaurants=[{
                "_id": rid,
                "restaurantName": "Burger Place",
                "logo": BIG_IMG,
                "image": BIG_IMG,
            }],
        )

        with patch.object(admin_orders_routes, "database", fake_db):
            client = TestClient(app)
            resp = client.get("/api/admin/orders/")

        self.assertEqual(resp.status_code, 200, resp.text)
        data = resp.json()
        self.assertEqual(data["orders"][0]["restaurant_name"], "Burger Place")
        self.assertNotIn("image", fake_db.foods.last_projection)
        self.assertNotIn("images", fake_db.foods.last_projection)
        self.assertNotIn("logo", fake_db.restaurants.last_projection)
        self.assertNotIn("image", fake_db.restaurants.last_projection)

    def test_admin_dashboard_projects_inventory_and_caches(self):
        fake_db = FakeAsyncDb(
            inventory=[{
                "_id": ObjectId(),
                "ingredient_name": "Tomato",
                "quantity": 5,
                "minimum_stock": 10,
                "unit": "kg",
                "extra_blob": BIG_IMG,
            }]
        )

        with patch.object(admin_dash_routes, "database", fake_db):
            client = TestClient(app)
            resp = client.get("/api/admin/dashboard/")

        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["inventoryStock"][0]["minimumStock"], 10.0)
        self.assertIsNotNone(fake_db.inventory.last_projection)
        self.assertNotIn("extra_blob", fake_db.inventory.last_projection)


if __name__ == "__main__":
    unittest.main()
