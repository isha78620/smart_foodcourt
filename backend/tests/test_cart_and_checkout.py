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
from app.routes.customer import cart as cart_routes  # noqa: E402
from app.routes.customer import orders as orders_routes  # noqa: E402
from app.routes.customer import payu as payu_routes  # noqa: E402
from app.security import get_current_customer  # noqa: E402

SAMPLE_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00"
    b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)
BIG_DATA_URI = "data:image/png;base64," + base64.b64encode(SAMPLE_PNG_BYTES * 50).decode("ascii")


class AsyncCursorStub:
    def __init__(self, docs):
        self._docs = docs

    async def to_list(self, length=None):
        return list(self._docs[:length] if length is not None else self._docs)


class AsyncCollectionStub:
    def __init__(self, docs):
        self.docs = docs
        self.find_calls = 0
        self.aggregate_calls = 0
        self.last_projection = None

    def _matches(self, doc, query):
        for key, value in query.items():
            if isinstance(value, dict) and "$in" in value:
                if doc.get(key) not in value["$in"]:
                    return False
            elif doc.get(key) != value:
                return False
        return True

    async def find_one(self, query, projection=None):
        self.last_projection = projection
        for doc in self.docs:
            if self._matches(doc, query):
                return dict(doc)
        return None

    def find(self, query, projection=None):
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
        return AsyncCursorStub(matched)

    async def aggregate(self, pipeline):
        self.aggregate_calls += 1
        docs = list(self.docs)
        for stage in pipeline:
            if "$match" in stage:
                docs = [d for d in docs if self._matches(d, stage["$match"])]
        projected = []
        for doc in docs:
            raw_img = doc.get("image") or ""
            row = {k: v for k, v in doc.items() if k not in ("image", "image_url", "food_image")}
            row["has_image"] = isinstance(raw_img, str) and raw_img.startswith("data:image/")
            row["external_image"] = None
            projected.append(row)
        return AsyncCursorStub(projected)

    async def insert_one(self, doc):
        new_doc = dict(doc)
        new_doc.setdefault("_id", ObjectId())
        self.docs.append(new_doc)

        class Res:
            inserted_id = new_doc["_id"]

        return Res()

    async def delete_one(self, query):
        for idx, doc in enumerate(self.docs):
            if self._matches(doc, query):
                self.docs.pop(idx)
                return

    async def update_one(self, query, update, upsert=False):
        for doc in self.docs:
            if self._matches(doc, query):
                if "$set" in update:
                    for k, v in update["$set"].items():
                        doc[k] = v
                return
        if upsert:
            doc = dict(query)
            if "$set" in update:
                doc.update(update["$set"])
            self.docs.append(doc)


class FakeAsyncDB:
    def __init__(self, carts, foods, restaurants):
        self.carts = AsyncCollectionStub(carts)
        self.foods = AsyncCollectionStub(foods)
        self.restaurants = AsyncCollectionStub(restaurants)
        self.orders = AsyncCollectionStub([])
        self.payments = AsyncCollectionStub([])
        self.tables = AsyncCollectionStub([])
        self.notifications = AsyncCollectionStub([])


class CartAndCheckoutPerformanceTests(unittest.TestCase):
    """Verifies batched cart/order/payment queries omit multi-MB base64 blobs."""

    def setUp(self):
        self.customer_id = ObjectId()
        self.restaurant_id = ObjectId()
        self.food1_id = ObjectId()
        self.food2_id = ObjectId()

        self.customer_doc = {
            "_id": self.customer_id,
            "name": "Jensi Customer",
            "email": "jensi@example.com",
            "phone": "9876543210",
            "role": "customer",
        }

        self.fake_db = FakeAsyncDB(
            carts=[
                {
                    "customer_id": str(self.customer_id),
                    "items": [
                        {"cart_item_id": "ci-1", "food_id": str(self.food1_id), "quantity": 2, "customizations": [], "special_instructions": ""},
                        {"cart_item_id": "ci-2", "food_id": str(self.food2_id), "quantity": 1, "customizations": [], "special_instructions": ""},
                    ],
                }
            ],
            foods=[
                {
                    "_id": self.food1_id,
                    "food_name": "Paneer Pizza",
                    "category": "Pizza",
                    "price": 240,
                    "image": BIG_DATA_URI,
                    "restaurant_id": str(self.restaurant_id),
                    "availability": True,
                },
                {
                    "_id": self.food2_id,
                    "food_name": "Cold Coffee",
                    "category": "Beverage",
                    "price": 90,
                    "image": BIG_DATA_URI,
                    "restaurant_id": str(self.restaurant_id),
                    "availability": True,
                },
            ],
            restaurants=[
                {
                    "_id": self.restaurant_id,
                    "restaurantName": "Pizza Fiesta",
                    "logo": BIG_DATA_URI,
                }
            ],
        )

        app.dependency_overrides[get_current_customer] = lambda: self.customer_doc

    def tearDown(self):
        app.dependency_overrides.pop(get_current_customer, None)

    def test_cart_and_checkout_omit_base64_and_batch_queries(self):
        with (
            patch.object(cart_routes, "database", self.fake_db),
            patch.object(orders_routes, "database", self.fake_db),
            patch.object(orders_routes, "create_notification", return_value=None),
            patch.object(payu_routes, "database", self.fake_db),
            patch.object(payu_routes, "PAYU_KEY", "testkey"),
            patch.object(payu_routes, "PAYU_SALT", "testsalt"),
        ):
            client = TestClient(app)

            # 1. /api/cart/?lite=true uses 1 batched aggregate and returns lightweight image URLs.
            res_cart = client.get("/api/cart/?lite=true")
            self.assertEqual(res_cart.status_code, 200)
            cart_data = res_cart.json()
            self.assertEqual(self.fake_db.foods.aggregate_calls, 1)
            self.assertEqual(cart_data["total_items"], 3)
            self.assertEqual(cart_data["total_price"], 570.0)
            self.assertEqual(cart_data["items"][0]["image"], f"/api/foods/{self.food1_id}/image")
            self.assertNotIn("data:image/", str(cart_data))

            # 2. Checkout uses /api/cart/?lite=true&include_images=false (no images at all).
            res_checkout_cart = client.get("/api/cart/?lite=true&include_images=false")
            self.assertEqual(res_checkout_cart.status_code, 200)
            self.assertEqual(res_checkout_cart.json()["items"][0]["image"], "")
            self.assertIsNotNone(self.fake_db.foods.last_projection)
            self.assertNotIn("image", self.fake_db.foods.last_projection)

            # 3. PayU initiate uses 1 batched food query without images.
            before_find_calls = self.fake_db.foods.find_calls
            res_payu = client.post(
                "/api/payu/initiate",
                json={"delivery_type": "take_away"},
            )
            self.assertEqual(res_payu.status_code, 200)
            self.assertEqual(self.fake_db.foods.find_calls - before_find_calls, 1)
            self.assertIn("payment_url", res_payu.json())
            self.assertEqual(res_payu.json()["params"]["amount"], "570.00")

            # 4. Place order (COD) batches food + restaurant lookups without base64 blobs.
            before_find_calls = self.fake_db.foods.find_calls
            res_order = client.post(
                "/api/orders/place",
                json={"payment_method": "Cash on Delivery", "delivery_type": "take_away"},
            )
            self.assertEqual(res_order.status_code, 200)
            self.assertEqual(self.fake_db.foods.find_calls - before_find_calls, 1)
            self.assertEqual(self.fake_db.restaurants.find_calls, 1)
            self.assertNotIn("logo", self.fake_db.restaurants.last_projection)

    def test_add_to_cart_supports_lite_mode_and_customization_aliases(self):
        with patch.object(cart_routes, "database", self.fake_db):
            client = TestClient(app)

            # Menu-style customized add using ?lite=true and "name"/"Pizza Size" alias
            res_add = client.post(
                "/api/cart/items?lite=true",
                json={
                    "food_id": str(self.food1_id),
                    "quantity": 1,
                    "customizations": [
                        {"name": "Pizza Size", "option": "Medium"},
                        {"group": "Cheese", "option": "Extra Cheese"},
                    ],
                },
            )
            self.assertEqual(res_add.status_code, 200)
            data = res_add.json()
            self.assertNotIn("data:image/", str(data))
            self.assertEqual(data["total_items"], 4)
            # Pizza base 240 + Medium 60 + Extra Cheese 35 = 335
            customized_item = data["items"][-1]
            self.assertEqual(customized_item["price"], 335.0)

    def test_pymongo_auth_failure_returns_json_detail(self):
        from pymongo.errors import OperationFailure

        class FailingCarts:
            async def find_one(self, *_args, **_kwargs):
                raise OperationFailure("bad auth : authentication failed", code=8000)

        failing_db = FakeAsyncDB(carts=[], foods=[], restaurants=[])
        failing_db.carts = FailingCarts()

        with patch.object(cart_routes, "database", failing_db):
            client = TestClient(app, raise_server_exceptions=False)
            res = client.get("/api/cart/?lite=true")
            self.assertEqual(res.status_code, 503)
            self.assertIn("Database authentication failed", res.json()["detail"])


if __name__ == "__main__":
    unittest.main()
