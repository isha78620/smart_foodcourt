import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from bson import ObjectId

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.routes.restaurant import restaurant as rest_routes  # noqa: E402

BIG_LOGO = "data:image/png;base64," + ("A" * 50000)


class CursorStub:
    def __init__(self, docs):
        self._docs = docs

    def sort(self, field, direction):
        return self

    def __iter__(self):
        return iter(self._docs)


class CollectionStub:
    def __init__(self, docs):
        self.docs = docs
        self.find_one_calls = 0
        self.find_calls = 0
        self.last_projection = None

    def find_one(self, query, projection=None):
        self.find_one_calls += 1
        self.last_projection = projection
        for doc in self.docs:
            if "_id" in query and doc.get("_id") != query["_id"]:
                continue
            if projection:
                item = {"_id": doc["_id"]}
                for k, v in projection.items():
                    if v and k in doc:
                        item[k] = doc[k]
                return item
            return dict(doc)
        return None

    def find(self, query=None, projection=None):
        self.find_calls += 1
        self.last_projection = projection
        out = []
        for doc in self.docs:
            if projection:
                item = {"_id": doc["_id"]}
                for k, v in projection.items():
                    if v and k in doc:
                        item[k] = doc[k]
                out.append(item)
            else:
                out.append(dict(doc))
        return CursorStub(out)

    def update_one(self, query, update):
        for doc in self.docs:
            if doc.get("_id") == query.get("_id"):
                for k, v in update.get("$set", {}).items():
                    doc[k] = v


class RestaurantDashboardTests(unittest.TestCase):
    def setUp(self):
        rest_routes._dashboard_cache.clear()

    def test_dashboard_omits_logo_uses_projections_and_caches(self):
        rid = ObjectId()
        fid = ObjectId()
        restaurants = CollectionStub([{
            "_id": rid,
            "restaurantName": "Fast Hub",
            "ownerName": "Jensi",
            "email": "fasthub@example.com",
            "phone": "9999999999",
            "address": "1 Main Street",
            "logo": BIG_LOGO,
            "theme": {"themeName": "ocean"},
        }])
        foods = CollectionStub([{
            "_id": fid,
            "restaurant_id": str(rid),
            "food_name": "Paneer Wrap",
        }])
        orders = CollectionStub([{
            "_id": ObjectId(),
            "order_number": "SFC-1001",
            "customer_id": str(ObjectId()),
            "customer_name": "Customer A",
            "items": [{"food_id": str(fid), "name": "Paneer Wrap", "quantity": 3, "price": 120, "subtotal": 360}],
            "order_status": "Placed",
            "restaurant_statuses": {str(rid): "Placed"},
            "created_at": datetime.now(timezone.utc),
        }])

        with (
            patch.object(rest_routes, "restaurants_collection", restaurants),
            patch.object(rest_routes, "foods_collection", foods),
            patch.object(rest_routes, "orders_collection", orders),
        ):
            client = TestClient(app)

            resp = client.get(f"/api/restaurants/{rid}/dashboard")
            self.assertEqual(resp.status_code, 200, resp.text)
            data = resp.json()

            self.assertEqual(data["restaurantName"], "Fast Hub")
            self.assertEqual(data["address"], "1 Main Street")
            self.assertEqual(data["theme"], {"themeName": "ocean"})
            self.assertEqual(data["logo_url"], f"/api/restaurants/{rid}/image")
            self.assertEqual(data["todayOrders"], 1)
            self.assertEqual(data["pendingOrders"], 1)
            self.assertEqual(data["todayRevenue"], 360.0)
            self.assertEqual(data["popularFood"][0]["name"], "Paneer Wrap")
            self.assertEqual(data["popularFood"][0]["quantity"], 3)

            self.assertIsNotNone(restaurants.last_projection)
            self.assertNotIn("logo", restaurants.last_projection)
            self.assertIsNotNone(orders.last_projection)

            resp2 = client.get(f"/api/restaurants/{rid}/dashboard")
            self.assertEqual(resp2.status_code, 200)
            self.assertEqual(restaurants.find_one_calls, 1)
            self.assertEqual(orders.find_calls, 1)

            lite_resp = client.get(f"/api/restaurants/{rid}?lite=true")
            self.assertEqual(lite_resp.status_code, 200)
            self.assertEqual(lite_resp.json()["logo"], f"/api/restaurants/{rid}/image")


if __name__ == "__main__":
    unittest.main()
