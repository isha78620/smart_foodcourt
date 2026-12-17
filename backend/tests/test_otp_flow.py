import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app import auth_helpers, registration  # noqa: E402
from app.main import app  # noqa: E402


class InMemoryCollection:
    """Minimal in-memory Mongo collection stub for OTP and registration tests."""

    def __init__(self):
        self.docs = []
        self._next_id = 1

    @staticmethod
    def _matches(doc, query):
        for key, value in query.items():
            if isinstance(value, dict) and "$lt" in value:
                if doc.get(key, 0) >= value["$lt"]:
                    return False
            elif doc.get(key) != value:
                return False
        return True

    def find_one(self, query):
        for doc in self.docs:
            if self._matches(doc, query):
                return dict(doc)
        return None

    def replace_one(self, query, replacement, upsert=False):
        for index, doc in enumerate(self.docs):
            if self._matches(doc, query):
                new_doc = dict(replacement)
                new_doc.setdefault("_id", doc["_id"])
                self.docs[index] = new_doc
                return
        if upsert:
            new_doc = dict(replacement)
            new_doc.setdefault("_id", self._next_id)
            self._next_id += 1
            self.docs.append(new_doc)

    def update_one(self, query, update):
        for doc in self.docs:
            if self._matches(doc, query):
                if "$inc" in update:
                    for key, delta in update["$inc"].items():
                        doc[key] = doc.get(key, 0) + delta
                if "$set" in update:
                    for key, value in update["$set"].items():
                        doc[key] = value
                return

    def delete_one(self, query):
        for index, doc in enumerate(self.docs):
            if self._matches(doc, query):
                self.docs.pop(index)
                return


class OTPFlowTests(unittest.TestCase):
    """Verifies customer signup OTP generation, expiry/resend preservation, and verification."""

    def setUp(self):
        self.otp_store = InMemoryCollection()
        self.sent_emails = []

        def fake_send_email(email, otp, purpose="verification"):
            self.sent_emails.append({"email": email, "otp": otp, "purpose": purpose})

        self.otp_patch = patch.object(auth_helpers, "otp_collection", self.otp_store)
        self.reg_otp_patch = patch.object(registration, "otp_collection", self.otp_store)
        self.mail_patch = patch.object(auth_helpers, "send_email_otp", side_effect=fake_send_email)

        self.otp_patch.start()
        self.reg_otp_patch.start()
        self.mail_patch.start()

    def tearDown(self):
        self.mail_patch.stop()
        self.reg_otp_patch.stop()
        self.otp_patch.stop()

    def test_register_verify_and_resend_customer_otp(self):
        users_db = MagicMock()
        users_db.users.find_one = AsyncMock(return_value=None)
        users_db.users.insert_one = AsyncMock(return_value=MagicMock(inserted_id="user_123"))

        with patch.object(registration, "database", users_db):
            client = TestClient(app)

            # 1. Register new customer -> triggers OTP email & saves pending extra_data.
            reg_res = client.post(
                "/customer/register",
                json={
                    "name": "Test Customer",
                    "email": "newcustomer@example.com",
                    "password": "Password123!",
                    "confirm_password": "Password123!",
                    "phone": "9876543210",
                    "terms_accepted": True,
                    "privacy_accepted": True,
                },
            )
            self.assertEqual(reg_res.status_code, 200)
            self.assertTrue(reg_res.json()["verification_required"])
            self.assertEqual(len(self.sent_emails), 1)
            first_otp = self.sent_emails[0]["otp"]

            # 2. Resend immediately within cooldown -> returns 429 Too Many Requests.
            too_soon = client.post(
                "/customer/resend-verification",
                json={"email": "newcustomer@example.com"},
            )
            self.assertEqual(too_soon.status_code, 429)

            # 3. Simulate OTP expiration (> 5 minutes) and verify attempt:
            #    must reject OTP WITHOUT wiping pending registration extra_data.
            self.otp_store.docs[0]["expires_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)
            self.otp_store.docs[0]["created_at"] = datetime.now(timezone.utc) - timedelta(seconds=360)

            expired_res = client.post(
                "/customer/verify-email",
                json={"email": "newcustomer@example.com", "otp": first_otp},
            )
            self.assertEqual(expired_res.status_code, 400)
            self.assertIsNotNone(self.otp_store.find_one({"email": "newcustomer@example.com", "purpose": "signup"}))

            # 4. Resend OTP after cooldown succeeds because extra_data was preserved.
            resend_res = client.post(
                "/customer/resend-verification",
                json={"email": "newcustomer@example.com"},
            )
            self.assertEqual(resend_res.status_code, 200)
            self.assertEqual(len(self.sent_emails), 2)
            second_otp = self.sent_emails[1]["otp"]

            # 5. Old invalidated OTP fails; new OTP succeeds and creates user.
            old_otp_res = client.post(
                "/customer/verify-email",
                json={"email": "newcustomer@example.com", "otp": first_otp},
            )
            if first_otp != second_otp:
                self.assertEqual(old_otp_res.status_code, 400)

                verify_res = client.post(
                    "/customer/verify-email",
                    json={"email": "newcustomer@example.com", "otp": second_otp},
                )
            else:
                verify_res = old_otp_res

            self.assertEqual(verify_res.status_code, 200)
            self.assertEqual(verify_res.json()["user_id"], "user_123")
            users_db.users.insert_one.assert_awaited_once()
            self.assertEqual(len(self.otp_store.docs), 0)

    def test_otp_expiry_is_five_minutes(self):
        self.assertEqual(auth_helpers.OTP_EXPIRY_SECONDS, 300)


if __name__ == "__main__":
    unittest.main()
