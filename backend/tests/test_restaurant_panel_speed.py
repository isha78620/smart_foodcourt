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
from app.routes.restaurant import ai as rest_ai_routes  # noqa: E402
from app.routes.restaurant import food as rest_food_routes  # noqa: E402

BIG_IMG = "data:image/png;base64," + ("B" * 50000)


class CursorStub:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, field, direction):
        return self

    def skip(self, count):
        self._docs = self._docs[count:]
        return self

    def limit(self, count):
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class CollectionStub:
    def __init__(self, docs):
        self.docs = list(docs)
        self.find_one_calls = 0
        self.find_calls = 0
        self.last_projection = None

    def count_documents(self, query):
        return sum(1 for d in self.docs if self._matches(d, query))

    def _matches(self, doc, query):
        for k, v in (query or {}).items():
            if isinstance(v, dict):
                if "$in" in v:
                    if doc.get(k) not in v["$in"]:
                        return False
                elif "$regex" in v:
                    import re
                    if not re.search(v["$regex"], str(doc.get(k, "")), re.IGNORECASE):
                        return False
            elif doc.get(k) != v:
                return False
        return True

    def find_one(self, query, projection=None):
        self.find_one_calls += 1
        self.last_projection = projection
        for doc in self.docs:
            if self._matches(doc, query):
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
        matched = []
        for doc in self.docs:
            if self._matches(doc, query):
                if projection:
                    item = {"_id": doc["_id"]}
                    for k, v in projection.items():
                        if v and k in doc:
                            item[k] = doc[k]
                    matched.append(item)
                else:
                    matched.append(dict(doc))
        return CursorStub(matched)

    def aggregate(self, pipeline):
        matched = list(self.docs)
        for stage in pipeline:
            if "$match" in stage:
                matched = [d for d in matched if self._matches(d, stage["$match"])]
            elif "$project" in stage:
                projected = []
                for d in matched:
                    item = {"_id": d["_id"]}
                    for k, spec in stage["$project"].items():
                        if spec == 1 and k in d:
                            item[k] = d[k]
                        elif k == "has_image":
                            item[k] = bool(d.get("image") or d.get("images"))
                        elif k == "external_image":
                            raw = str(d.get("image") or "")
                            item[k] = raw if raw.startswith("http") else None
                    projected.append(item)
                matched = projected
            elif "$skip" in stage:
                matched = matched[stage["$skip"]:]
            elif "$limit" in stage:
                matched = matched[:stage["$limit"]]
        return iter(matched)


class DbStub:
    def __init__(self, restaurants, foods):
        self._cols = {"restaurants": restaurants, "foods": foods}

    def __getitem__(self, name):
        return self._cols[name]


class RestaurantPanelSpeedTests(unittest.TestCase):
    def setUp(self):
        rest_food_routes.invalidate_restaurant_foods_cache()

    def test_lite_paginated_foods_excludes_base64_and_caches(self):
        rid = ObjectId()
        restaurants = CollectionStub([{"_id": rid, "restaurantName": "Spice Garden", "logo": BIG_IMG}])
        foods = CollectionStub([
            {
                "_id": ObjectId(),
                "restaurant_id": str(rid),
                "food_name": f"Dish {i}",
                "category": "Main Course",
                "description": "Tasty",
                "price": 150 + i,
                "available": True,
                "image": BIG_IMG,
                "images": [BIG_IMG, BIG_IMG],
            }
            for i in range(5)
        ])
        db_stub = DbStub(restaurants, foods)

        with (
            patch.object(rest_food_routes, "db", db_stub),
            patch.object(rest_food_routes, "foods_collection", foods),
        ):
            client = TestClient(app)
            resp = client.get(f"/api/restaurants/{rid}/foods?lite=true&skip=0&limit=2")
            self.assertEqual(resp.status_code, 200, resp.text)
            data = resp.json()

            self.assertEqual(data["total"], 5)
            self.assertTrue(data["has_more"])
            self.assertEqual(len(data["foods"]), 2)
            self.assertEqual(restaurants.last_projection, {"_id": 1})

            for item in data["foods"]:
                self.assertEqual(item["image"], f"/api/foods/{item['_id']}/image")
                self.assertEqual(item["images"], [f"/api/foods/{item['_id']}/image"])
                self.assertNotIn("data:image/png;base64", str(item))

            resp2 = client.get(f"/api/restaurants/{rid}/foods?lite=true&skip=0&limit=2")
            self.assertEqual(resp2.status_code, 200)
            self.assertEqual(restaurants.find_one_calls, 1)

    def test_table_monitoring_batches_food_queries_without_n_plus_one(self):
        rid = ObjectId()
        fid1, fid2 = ObjectId(), ObjectId()
        restaurants = CollectionStub([{"_id": rid, "restaurantName": "Spice Garden", "logo": BIG_IMG}])
        tables = CollectionStub([
            {"_id": ObjectId(), "table_number": "T1", "table_number_key": "t1", "capacity": 4},
            {"_id": ObjectId(), "table_number": "T2", "table_number_key": "t2", "capacity": 2},
        ])
        foods = CollectionStub([
            {"_id": fid1, "restaurant_id": str(rid), "food_name": "Paneer", "image": BIG_IMG},
            {"_id": fid2, "restaurant_id": str(rid), "food_name": "Naan", "image": BIG_IMG},
        ])
        orders = CollectionStub([
            {
                "_id": ObjectId(),
                "order_number": "ORD-1",
                "customer_name": "Alex",
                "delivery_type": "dine_in",
                "table_number": "T1",
                "order_status": "Preparing",
                "restaurant_statuses": {str(rid): "Preparing"},
                "items": [
                    {"food_id": str(fid1), "name": "Paneer", "quantity": 1},
                    {"food_id": str(fid2), "name": "Naan", "quantity": 2},
                ],
                "created_at": datetime.now(timezone.utc),
            }
        ])

        with (
            patch.object(rest_ai_routes, "restaurants_collection", restaurants),
            patch.object(rest_ai_routes, "tables_collection", tables),
            patch.object(rest_ai_routes, "foods_collection", foods),
            patch.object(rest_ai_routes, "orders_collection", orders),
        ):
            client = TestClient(app)
            resp = client.get(f"/api/ai/table-monitoring/{rid}")
            self.assertEqual(resp.status_code, 200, resp.text)
            payload = resp.json()
            self.assertEqual(payload["occupied_tables"], 1)
            self.assertEqual(foods.find_one_calls, 0)
            self.assertEqual(foods.find_calls, 1)
            self.assertNotIn("image", foods.last_projection)


if __name__ == "__main__":
    unittest.main()
