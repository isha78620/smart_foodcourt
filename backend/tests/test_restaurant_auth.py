import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import bcrypt
from bson import ObjectId

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.routes.restaurant import restaurant as rest_routes  # noqa: E402


class InMemorySyncCollection:
    def __init__(self):
        self.docs = []
        self.last_projection = None

    def _matches(self, doc, query):
        for key, value in query.items():
            if isinstance(value, dict):
                if "$regex" in value:
                    flags = re.IGNORECASE if value.get("$options") == "i" else 0
                    if not re.search(value["$regex"], str(doc.get(key, "")), flags):
                        return False
                elif "$gt" in value:
                    if not (doc.get(key) and doc[key] > value["$gt"]):
                        return False
                elif "$lt" in value:
                    if not (doc.get(key) is not None and doc[key] < value["$lt"]):
                        return False
                elif "$ne" in value:
                    if doc.get(key) == value["$ne"]:
                        return False
            elif doc.get(key) != value:
                return False
        return True

    def find_one(self, query, projection=None):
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

    def insert_one(self, doc):
        copy = dict(doc)
        copy.setdefault("_id", ObjectId())
        self.docs.append(copy)

        class Result:
            inserted_id = copy["_id"]

        return Result()

    def replace_one(self, query, doc, upsert=False):
        for i, existing in enumerate(self.docs):
            if self._matches(existing, query):
                copy = dict(doc)
                copy["_id"] = existing["_id"]
                self.docs[i] = copy
                return
        if upsert:
            self.insert_one(doc)

    def update_one(self, query, update, upsert=False):
        for doc in self.docs:
            if self._matches(doc, query):
                for k, v in update.get("$set", {}).items():
                    doc[k] = v
                for k, v in update.get("$inc", {}).items():
                    doc[k] = doc.get(k, 0) + v
                return
        if upsert:
            doc = dict(update.get("$setOnInsert", {}))
            for k, v in update.get("$set", {}).items():
                doc[k] = v
            for k, v in update.get("$inc", {}).items():
                doc[k] = doc.get(k, 0) + v
            self.insert_one(doc)

    def delete_one(self, query):
        for i, doc in enumerate(self.docs):
            if self._matches(doc, query):
                self.docs.pop(i)
                return


class InMemoryCaptchaCollection(InMemorySyncCollection):
    async def find_one(self, query, projection=None):
        return super().find_one(query, projection)

    async def insert_one(self, doc):
        return super().insert_one(doc)

    async def update_one(self, query, update):
        return super().update_one(query, update)

    async def delete_one(self, query):
        class Res:
            deleted_count = 0

        for i, doc in enumerate(self.docs):
            if self._matches(doc, query):
                self.docs.pop(i)
                Res.deleted_count = 1
                return Res
        return Res


class FakeAsyncDatabase:
    def __init__(self):
        self.captcha_challenges = InMemoryCaptchaCollection()


class RestaurantAuthTests(unittest.TestCase):
    def setUp(self):
        self.restaurants = InMemorySyncCollection()
        self.otps = InMemorySyncCollection()
        self.login_attempts = InMemorySyncCollection()
        self.fake_async_db = FakeAsyncDatabase()
        self.sent_otps = []

    def _solve_captcha(self, question: str) -> str:
        expr = question.split("=")[0].strip()
        return str(eval(expr))

    def test_register_verify_and_login_with_same_email_and_password(self):
        def fake_send_email(email, otp, purpose="verification"):
            self.sent_otps.append((email, otp, purpose))

        with (
            patch.object(rest_routes, "restaurants_collection", self.restaurants),
            patch.object(rest_routes, "database", self.fake_async_db),
            patch("app.auth_helpers.otp_collection", self.otps),
            patch("app.auth_helpers.login_attempts_collection", self.login_attempts),
            patch("app.auth_helpers.send_email_otp", side_effect=fake_send_email),
        ):
            client = TestClient(app)

            cap = client.get("/api/restaurants/captcha")
            self.assertEqual(cap.status_code, 200)
            cap_data = cap.json()

            reg_payload = {
                "restaurantName": "Test Spice Hub",
                "ownerName": "Jensi Owner",
                "email": "SpiceHub.Test@Example.COM ",
                "phone": "9876543210",
                "password": "MyPassword@123",
                "confirmPassword": "MyPassword@123",
                "address": "12 Food Court Lane",
                "logo": "data:image/png;base64,AAA",
                "captcha_id": cap_data["captcha_id"],
                "captcha_answer": self._solve_captcha(cap_data["captcha_question"]),
            }
            reg = client.post("/api/restaurants/register", json=reg_payload)
            self.assertEqual(reg.status_code, 200, reg.text)
            self.assertEqual(len(self.sent_otps), 1)
            sent_email, sent_otp, purpose = self.sent_otps[0]
            self.assertEqual(sent_email, "spicehub.test@example.com")
            self.assertEqual(purpose, "restaurant_signup")

            ver = client.post(
                "/api/restaurants/verify-email",
                json={"email": "spicehub.test@example.com", "otp": sent_otp},
            )
            self.assertEqual(ver.status_code, 200, ver.text)
            self.assertEqual(len(self.restaurants.docs), 1)
            self.assertTrue(str(self.restaurants.docs[0]["password"]).startswith("$2"))

            lcap = client.get("/api/restaurants/login-captcha")
            self.assertEqual(lcap.status_code, 200)
            lcap_data = lcap.json()

            login = client.post(
                "/api/restaurants/login",
                json={
                    "email": "SpiceHub.Test@Example.COM",
                    "password": "MyPassword@123",
                    "captcha_id": lcap_data["captcha_id"],
                    "captcha_answer": self._solve_captcha(lcap_data["captcha_question"]),
                },
            )
            self.assertEqual(login.status_code, 200, login.text)
            login_data = login.json()
            self.assertTrue(login_data["success"])
            self.assertTrue(login_data["access_token"])
            self.assertEqual(login_data["restaurantName"], "Test Spice Hub")

            self.assertIsNotNone(self.restaurants.last_projection)
            self.assertNotIn("logo", self.restaurants.last_projection)

    def test_login_supports_string_verified_flag_and_rejects_wrong_password(self):
        hashed = bcrypt.hashpw(b"Secret@123", bcrypt.gensalt()).decode("utf-8")
        self.restaurants.insert_one({
            "restaurantName": "Spice Garden",
            "email": "spicegarden@gmail.com",
            "password": hashed,
            "email_verified": "true",
            "status": "Active",
            "logo": "data:image/png;base64,BIGLOGO",
        })

        with (
            patch.object(rest_routes, "restaurants_collection", self.restaurants),
            patch.object(rest_routes, "database", self.fake_async_db),
            patch("app.auth_helpers.login_attempts_collection", self.login_attempts),
        ):
            client = TestClient(app)

            lcap1 = client.get("/api/restaurants/login-captcha").json()
            ok_resp = client.post(
                "/api/restaurants/login",
                json={
                    "email": "spicegarden@gmail.com",
                    "password": "Secret@123",
                    "captcha_id": lcap1["captcha_id"],
                    "captcha_answer": self._solve_captcha(lcap1["captcha_question"]),
                },
            )
            self.assertEqual(ok_resp.status_code, 200, ok_resp.text)

            lcap2 = client.get("/api/restaurants/login-captcha").json()
            bad_resp = client.post(
                "/api/restaurants/login",
                json={
                    "email": "spicegarden@gmail.com",
                    "password": "WrongPassword",
                    "captcha_id": lcap2["captcha_id"],
                    "captcha_answer": self._solve_captcha(lcap2["captcha_question"]),
                },
            )
            self.assertEqual(bad_resp.status_code, 401)


if __name__ == "__main__":
    unittest.main()
