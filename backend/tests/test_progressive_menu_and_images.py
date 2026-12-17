import base64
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
from app.routes.customer import food as food_routes  # noqa: E402
from app.routes.customer import restaurant as restaurant_routes  # noqa: E402

SAMPLE_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00"
    b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)
SAMPLE_DATA_URI = "data:image/png;base64," + base64.b64encode(SAMPLE_PNG_BYTES).decode("ascii")


class FakeCollection:
    """In-memory collection supporting count_documents, find, find_one, and lite aggregate."""

    def __init__(self, docs):
        self.docs = docs

    def _filter(self, query):
        if not query:
            return list(self.docs)
        if "$or" in query:
            matched = []
            for doc in self.docs:
                for clause in query["$or"]:
                    field, cond = next(iter(clause.items()))
                    values = cond.get("$in", []) if isinstance(cond, dict) else [cond]
                    if doc.get(field) in values:
                        matched.append(doc)
                        break
            return matched
        return [d for d in self.docs if all(d.get(k) == v for k, v in query.items())]

    def count_documents(self, query):
        return len(self._filter(query))

    def find_one(self, query, projection=None):
        matches = self._filter(query)
        return dict(matches[0]) if matches else None

    def find(self, query=None, projection=None):
        docs = self._filter(query or {})

        class Cursor(list):
            def skip(self, n):
                return Cursor(self[n:])

            def limit(self, n):
                return Cursor(self[:n])

        return Cursor(docs)

    def aggregate(self, pipeline):
        docs = list(self.docs)
        skip_n = 0
        limit_n = None
        for stage in pipeline:
            if "$match" in stage:
                docs = self._filter(stage["$match"])
            elif "$skip" in stage:
                skip_n = stage["$skip"]
            elif "$limit" in stage:
                limit_n = stage["$limit"]

        docs = docs[skip_n:] if limit_n is None else docs[skip_n : skip_n + limit_n]

        projected = []
        for d in docs:
            raw_img = d.get("image") or d.get("logo") or ""
            external = raw_img if isinstance(raw_img, str) and raw_img.startswith(("http://", "https://", "/static/")) else None
            row = {k: v for k, v in d.items() if k not in ("image", "logo", "password")}
            row["has_image"] = isinstance(raw_img, str) and raw_img.startswith("data:image/")
            row["external_image"] = external
            projected.append(row)
        return projected


class FakeDB:
    def __init__(self, restaurants, foods):
        self.restaurants = FakeCollection(restaurants)
        self.foods = FakeCollection(foods)


class ProgressiveMenuAndImageTests(unittest.TestCase):
    """Verifies paginated/lite payloads, binary image caching, and restaurant_id filtering."""

    def setUp(self):
        self.r1_id = ObjectId()
        self.r2_id = ObjectId()
        self.r3_id = ObjectId()
        self.r4_id = ObjectId()
        self.f1_id = ObjectId()
        self.f2_id = ObjectId()

        self.fake_db = FakeDB(
            restaurants=[
                {"_id": self.r1_id, "restaurantName": "First Bistro", "logo": SAMPLE_DATA_URI, "status": "Active", "rating": 4.9},
                {"_id": self.r2_id, "restaurantName": "Second Grill", "logo": SAMPLE_DATA_URI, "status": "Active", "rating": 4.7},
                {"_id": self.r3_id, "restaurantName": "Third Cafe", "logo": "", "status": "Active", "rating": 4.5},
                {"_id": self.r4_id, "restaurantName": "Fourth Diner", "logo": SAMPLE_DATA_URI, "status": "Active", "rating": 4.2},
            ],
            foods=[
                {
                    "_id": self.f1_id,
                    "food_name": "Paneer Pizza",
                    "category": "Pizza",
                    "price": 250,
                    "image": SAMPLE_DATA_URI,
                    "restaurant_id": str(self.r1_id),
                    "availability": True,
                },
                {
                    "_id": self.f2_id,
                    "food_name": "Veg Burger",
                    "category": "Burger",
                    "price": 150,
                    "image": SAMPLE_DATA_URI,
                    "restaurant_id": str(self.r2_id),
                    "availability": True,
                },
                {
                    "_id": ObjectId(),
                    "food_name": "Invalid Placeholder Dish",
                    "category": "Main Course",
                    "price": 120,
                    "image": "food.png",
                    "restaurant_id": str(self.r1_id),
                    "availability": True,
                },
            ],
        )

    def test_lite_pagination_and_binary_images(self):
        with (
            patch.object(restaurant_routes, "db", self.fake_db),
            patch.object(food_routes, "db", self.fake_db),
        ):
            client = TestClient(app)

            # 1. Progressive batching returns only requested slice without huge base64 blobs.
            r_batch_1 = client.get("/api/restaurants/?skip=0&limit=3&lite=true")
            self.assertEqual(r_batch_1.status_code, 200)
            b1_data = r_batch_1.json()
            self.assertEqual(b1_data["total"], 3)
            self.assertEqual(b1_data["total_all"], 4)
            self.assertTrue(b1_data["has_more"])
            self.assertEqual(b1_data["restaurants"][0]["image"], f"/api/restaurants/{self.r1_id}/image")
            self.assertNotIn("data:image/", str(b1_data))

            # 2. Second batch fetches remaining restaurant(s).
            r_batch_2 = client.get("/api/restaurants/?skip=3&limit=3&lite=true")
            self.assertEqual(r_batch_2.status_code, 200)
            b2_data = r_batch_2.json()
            self.assertEqual(b2_data["total"], 1)
            self.assertFalse(b2_data["has_more"])

            # 3. Filtering foods by restaurant_id returns only that restaurant's menu & both ID keys,
            #    and ignores invalid relative filenames like "food.png".
            r_menu = client.get(f"/api/foods/?restaurant_id={self.r1_id}&lite=true")
            self.assertEqual(r_menu.status_code, 200)
            menu_data = r_menu.json()
            self.assertEqual(menu_data["total"], 2)
            self.assertEqual(menu_data["foods"][0]["name"], "Paneer Pizza")
            self.assertEqual(menu_data["foods"][0]["restaurant_id"], str(self.r1_id))
            self.assertEqual(menu_data["foods"][0]["restaurantId"], str(self.r1_id))
            self.assertEqual(menu_data["foods"][0]["image"], f"/api/foods/{self.f1_id}/image")
            self.assertIsNone(menu_data["foods"][1]["image"])

            # 4. Binary image endpoints decode base64 into cached image/png bytes.
            r_img = client.get(f"/api/restaurants/{self.r1_id}/image")
            self.assertEqual(r_img.status_code, 200)
            self.assertEqual(r_img.headers["content-type"], "image/png")
            self.assertEqual(r_img.content, SAMPLE_PNG_BYTES)

            f_img = client.get(f"/api/foods/{self.f1_id}/image")
            self.assertEqual(f_img.status_code, 200)
            self.assertEqual(f_img.headers["content-type"], "image/png")
            self.assertEqual(f_img.content, SAMPLE_PNG_BYTES)


if __name__ == "__main__":
    unittest.main()
