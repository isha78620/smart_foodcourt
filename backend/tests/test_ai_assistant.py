import base64
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from bson import ObjectId

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.routes.customer import ai_assistant as ai_routes  # noqa: E402

SAMPLE_IMAGE = "data:image/png;base64," + base64.b64encode(b"IMG" * 400).decode("ascii")


class FoodsCollectionStub:
    def __init__(self, docs):
        self.docs = docs
        self.find_calls = 0
        self.last_projection = None

    def find(self, query=None, projection=None):
        self.find_calls += 1
        self.last_projection = projection
        result = []
        for doc in self.docs:
            if projection:
                item = {"_id": doc["_id"]}
                for key, include in projection.items():
                    if include and key in doc:
                        item[key] = doc[key]
                result.append(item)
            else:
                result.append(dict(doc))
        return iter(result)


class FakeDb:
    def __init__(self, docs):
        self.foods = FoodsCollectionStub(docs)


class AIAssistantTests(unittest.TestCase):
    def setUp(self):
        ai_routes._menu_cache["expires_at"] = 0.0
        ai_routes._menu_cache["items"] = []

    def test_chat_uses_projection_excluding_images_and_falls_back_when_ollama_down(self):
        fake_docs = [
            {
                "_id": ObjectId(),
                "name": "Spicy Peri Peri Paneer Wrap",
                "description": "Spicy veg wrap with peri peri sauce",
                "category": "Snacks",
                "price": 160,
                "spice_level": "high",
                "available": True,
                "image": SAMPLE_IMAGE,
            },
            {
                "_id": ObjectId(),
                "name": "Spicy Chicken Wings",
                "description": "Hot spicy chicken wings",
                "category": "Starter",
                "price": 180,
                "spice_level": "high",
                "available": True,
                "image": SAMPLE_IMAGE,
            },
            {
                "_id": ObjectId(),
                "name": "Chocolate Brownie",
                "description": "Warm chocolate dessert",
                "category": "Dessert",
                "price": 120,
                "spice_level": None,
                "available": True,
                "image": SAMPLE_IMAGE,
            },
            {
                "_id": ObjectId(),
                "name": "Mango Lassi",
                "description": "Chilled sweet drink",
                "category": "Beverage",
                "price": 90,
                "spice_level": None,
                "available": True,
                "image": SAMPLE_IMAGE,
            },
        ]
        fake_db = FakeDb(fake_docs)

        async def _raise_connect_error(*args, **kwargs):
            raise httpx.ConnectError("Ollama offline")

        with (
            patch.object(ai_routes, "db", fake_db),
            patch.object(httpx.AsyncClient, "post", side_effect=_raise_connect_error),
        ):
            client = TestClient(app)
            resp = client.post(
                "/api/ai-assistant/chat",
                json={"message": "Spicy veg under 200"},
            )

        self.assertEqual(resp.status_code, 200, resp.text)
        data = resp.json()
        self.assertEqual(fake_db.foods.find_calls, 1)
        self.assertIsNotNone(fake_db.foods.last_projection)
        self.assertNotIn("image", fake_db.foods.last_projection)

        names = [item["name"] for item in data["recommendations"]]
        self.assertIn("Spicy Peri Peri Paneer Wrap", names)
        self.assertNotIn("Spicy Chicken Wings", names)
        self.assertNotIn("Chocolate Brownie", names)
        self.assertNotIn("Mango Lassi", names)
        for item in data["recommendations"]:
            self.assertNotIn("image", item)

        # Second call within TTL uses cached projected menu without another DB scan.
        with (
            patch.object(ai_routes, "db", fake_db),
            patch.object(httpx.AsyncClient, "post", side_effect=_raise_connect_error),
        ):
            resp2 = client.post(
                "/api/ai-assistant/chat",
                json={"message": "Popular desserts"},
            )

        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(fake_db.foods.find_calls, 1)
        self.assertEqual([i["name"] for i in resp2.json()["recommendations"]], ["Chocolate Brownie"])

    def test_chat_rejects_non_food_queries_without_touching_db(self):
        fake_db = FakeDb([])
        with patch.object(ai_routes, "db", fake_db):
            client = TestClient(app)
            resp = client.post(
                "/api/ai-assistant/chat",
                json={"message": "Show me shoes and laptops"},
            )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["recommendations"], [])
        self.assertEqual(fake_db.foods.find_calls, 0)


if __name__ == "__main__":
    unittest.main()
