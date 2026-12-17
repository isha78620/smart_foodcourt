
# # import os
# # import smtplib
# # import secrets
# # import hashlib
# # import ssl
# # from pathlib import Path
# # from datetime import datetime, timedelta, timezone
# # from email.message import EmailMessage
# # from dotenv import load_dotenv

# # from app.db_config import db


# # # ==========================================
# # # ENVIRONMENT CONFIGURATION
# # # ==========================================

# # BASE_DIR = Path(__file__).resolve().parent.parent
# # ENV_FILE = BASE_DIR / ".env"

# # load_dotenv(dotenv_path=ENV_FILE)


# # # ==========================================
# # # DATABASE COLLECTIONS
# # # ==========================================

# # otp_collection = db["auth_otps"]
# # login_attempts_collection = db["login_attempts"]


# # # ==========================================
# # # SECURITY SETTINGS
# # # ==========================================

# # LOCK_AFTER_ATTEMPTS = 3
# # LOCK_DURATION_SECONDS = 120

# # OTP_EXPIRY_SECONDS = 300
# # OTP_RESEND_SECONDS = 60
# # OTP_MAX_ATTEMPTS = 5


# # # ==========================================
# # # TIME AND HASH HELPERS
# # # ==========================================

# # def now_utc():
# #     return datetime.now(timezone.utc)


# # def normalize_email(email):
# #     return str(email).strip().lower()


# # def normalize_datetime(value):
# #     if value and value.tzinfo is None:
# #         return value.replace(tzinfo=timezone.utc)
# #     return value


# # def hash_otp(otp):
# #     return hashlib.sha256(
# #         str(otp).strip().encode("utf-8")
# #     ).hexdigest()


# # # ==========================================
# # # SEND EMAIL
# # # ==========================================


# # def send_email_otp(email, otp, purpose="verification"):

# #     gmail_address = os.getenv("GMAIL_ADDRESS")
# #     gmail_password = os.getenv("GMAIL_APP_PASSWORD")

# #     if not gmail_address or not gmail_password:
# #         raise RuntimeError(
# #             "Gmail SMTP settings are missing in backend .env"
# #         )

# #     if purpose == "password_reset":
# #         heading = "Password Reset"
# #         description = (
# #             "Use this OTP to reset your Smart FoodCourt password."
# #         )

# #     elif purpose == "signup":
# #         heading = "Account Email Verification"
# #         description = (
# #             "Use this OTP to verify your Smart FoodCourt account."
# #         )

# #     elif purpose == "restaurant_signup":
# #         heading = "Restaurant Email Verification"
# #         description = (
# #             "Use this OTP to verify your Smart FoodCourt restaurant account."
# #         )

# #     else:
# #         heading = "Email Verification"
# #         description = (
# #             "Use this OTP to verify your Smart FoodCourt email address."
# #         )

# #     message = EmailMessage()
# #     message["Subject"] = "Smart FoodCourt - " + heading
# #     message["From"] = gmail_address
# #     message["To"] = normalize_email(email)

# #     message.set_content(
# #         "Hello,\n\n"
# #         + heading
# #         + "\n\n"
# #         + description
# #         + "\n\n"
# #         + "Your OTP is: "
# #         + otp
# #         + "\n\n"
# #         + "This OTP expires in 5 minutes.\n"
# #         + "Do not share this OTP with anyone.\n\n"
# #         + "Smart FoodCourt\n"
# #         + "Eat Smart - Live Better."
# #     )

# #     context = ssl.create_default_context()

# #     with smtplib.SMTP(
# #         "smtp.gmail.com", 587, timeout=30
# #     ) as server:
# #         server.ehlo()
# #         server.starttls(context=context)
# #         server.ehlo()

# #         server.login(gmail_address, gmail_password)
# #         server.send_message(message)

# # # ==========================================
# # # CREATE AND SEND OTP
# # # ==========================================

# # def create_and_send_otp(
# #     email,
# #     purpose="verification",
# #     extra_data=None
# # ):

# #     email = normalize_email(email)
# #     now = now_utc()

# #     existing = otp_collection.find_one({
# #         "email": email,
# #         "purpose": purpose
# #     })

# #     if existing:
# #         created_at = normalize_datetime(
# #             existing.get("created_at")
# #         )

# #         if created_at:
# #             elapsed = (now - created_at).total_seconds()

# #             if elapsed < OTP_RESEND_SECONDS:
# #                 remaining = max(
# #                     1,
# #                     int(OTP_RESEND_SECONDS - elapsed)
# #                 )

# #                 raise ValueError(
# #                     "Please wait "
# #                     + str(remaining)
# #                     + " seconds before requesting another OTP."
# #                 )

# #     otp = str(secrets.randbelow(900000) + 100000)

# #     document = {
# #         "email": email,
# #         "purpose": purpose,
# #         "otp_hash": hash_otp(otp),
# #         "created_at": now,
# #         "expires_at": now + timedelta(
# #             seconds=OTP_EXPIRY_SECONDS
# #         ),
# #         "attempts": 0,
# #         "extra_data": extra_data or {}
# #     }

# #     # Save OTP before sending email.
# #     otp_collection.replace_one(
# #         {
# #             "email": email,
# #             "purpose": purpose
# #         },
# #         document,
# #         upsert=True
# #     )

# #     try:
# #         send_email_otp(email, otp, purpose)

# #     except Exception:
# #         otp_collection.delete_one({
# #             "email": email,
# #             "purpose": purpose
# #         })
# #         raise

# #     return True


# # # ==========================================
# # # VERIFY AND CONSUME OTP
# # # ==========================================

# # def _invalidate_or_delete_otp(record):
# #     """Preserve pending signup extra_data on expiry/lockout so Resend OTP still works."""
# #     if record.get("extra_data"):
# #         otp_collection.update_one(
# #             {"_id": record["_id"]},
# #             {"$set": {"otp_hash": "", "attempts": OTP_MAX_ATTEMPTS}},
# #         )
# #     else:
# #         otp_collection.delete_one({"_id": record["_id"]})


# # def verify_and_consume_otp(
# #     email,
# #     otp,
# #     purpose="verification"
# # ):

# #     email = normalize_email(email)
# #     now = now_utc()

# #     record = otp_collection.find_one({
# #         "email": email,
# #         "purpose": purpose
# #     })

# #     if not record:
# #         return None

# #     expires_at = normalize_datetime(
# #         record.get("expires_at")
# #     )

# #     if not expires_at or now >= expires_at:
# #         _invalidate_or_delete_otp(record)
# #         return None

# #     attempts = int(record.get("attempts", 0))

# #     if attempts >= OTP_MAX_ATTEMPTS or not record.get("otp_hash"):
# #         _invalidate_or_delete_otp(record)
# #         return None

# #     supplied_hash = hash_otp(otp)
# #     stored_hash = record.get("otp_hash", "")

# #     if not secrets.compare_digest(
# #         stored_hash,
# #         supplied_hash
# #     ):

# #         otp_collection.update_one(
# #             {
# #                 "_id": record["_id"],
# #                 "attempts": {"$lt": OTP_MAX_ATTEMPTS}
# #             },
# #             {
# #                 "$inc": {
# #                     "attempts": 1
# #                 }
# #             }
# #         )

# #         latest = otp_collection.find_one({
# #             "_id": record["_id"]
# #         })

# #         if latest and latest.get("attempts", 0) >= OTP_MAX_ATTEMPTS:
# #             _invalidate_or_delete_otp(latest)

# #         return None

# #     # Consume OTP so it cannot be reused.
# #     otp_collection.delete_one({
# #         "_id": record["_id"]
# #     })

# #     return record.get("extra_data", {})


# # # ==========================================
# # # CHECK LOGIN LOCK
# # # ==========================================

# # def check_login_lock(email, account_type="customer"):

# #     email = normalize_email(email)
# #     now = now_utc()

# #     record = login_attempts_collection.find_one({
# #         "email": email,
# #         "account_type": account_type
# #     })

# #     if not record:
# #         return 0

# #     locked_until = normalize_datetime(
# #         record.get("locked_until")
# #     )

# #     if not locked_until:
# #         return 0

# #     remaining = int(
# #         (locked_until - now).total_seconds()
# #     )

# #     if remaining > 0:
# #         return remaining

# #     # Lock expired. Reset the failed attempts.
# #     login_attempts_collection.delete_one({
# #         "_id": record["_id"]
# #     })

# #     return 0


# # # ==========================================
# # # RECORD FAILED LOGIN
# # # ==========================================

# # def record_failed_login(email, account_type="customer"):

# #     email = normalize_email(email)
# #     now = now_utc()

# #     record = login_attempts_collection.find_one({
# #         "email": email,
# #         "account_type": account_type
# #     })

# #     if record and record.get("locked_until"):

# #         remaining = check_login_lock(
# #             email,
# #             account_type
# #         )

# #         if remaining > 0:
# #             return remaining

# #     login_attempts_collection.update_one(
# #         {
# #             "email": email,
# #             "account_type": account_type
# #         },
# #         {
# #             "$inc": {
# #                 "failed_attempts": 1
# #             },
# #             "$setOnInsert": {
# #                 "email": email,
# #                 "account_type": account_type
# #             }
# #         },
# #         upsert=True
# #     )

# #     updated = login_attempts_collection.find_one({
# #         "email": email,
# #         "account_type": account_type
# #     })

# #     if (
# #         updated
# #         and updated.get("failed_attempts", 0) >= LOCK_AFTER_ATTEMPTS
# #     ):

# #         locked_until = now + timedelta(
# #             seconds=LOCK_DURATION_SECONDS
# #         )

# #         login_attempts_collection.update_one(
# #             {
# #                 "_id": updated["_id"]
# #             },
# #             {
# #                 "$set": {
# #                     "locked_until": locked_until
# #                 }
# #             }
# #         )

# #         return LOCK_DURATION_SECONDS

# #     return 0


# # # ==========================================
# # # CLEAR LOGIN ATTEMPTS AFTER SUCCESS
# # # ==========================================

# # def clear_login_attempts(email, account_type="customer"):

# #     login_attempts_collection.delete_one({
# #         "email": normalize_email(email),
# #         "account_type": account_type
# #     })


# import os
# import smtplib
# import secrets
# import hashlib
# import ssl

# from pathlib import Path
# from datetime import datetime, timedelta, timezone
# from email.message import EmailMessage
# from dotenv import load_dotenv

# from app.db_config import db


# # ==========================================
# # ENVIRONMENT CONFIGURATION
# # ==========================================

# BASE_DIR = Path(__file__).resolve().parent.parent
# ENV_FILE = BASE_DIR / ".env"

# load_dotenv(dotenv_path=ENV_FILE)


# # ==========================================
# # DATABASE COLLECTIONS
# # ==========================================

# otp_collection = db["auth_otps"]
# login_attempts_collection = db["login_attempts"]
# captcha_collection = db["login_captchas"]


# # ==========================================
# # SECURITY SETTINGS
# # ==========================================

# LOCK_AFTER_ATTEMPTS = 3
# LOCK_DURATION_SECONDS = 120

# OTP_EXPIRY_SECONDS = 300
# OTP_RESEND_SECONDS = 60
# OTP_MAX_ATTEMPTS = 5

# CAPTCHA_EXPIRY_SECONDS = 300


# # ==========================================
# # TIME AND HASH HELPERS
# # ==========================================

# def now_utc():
#     return datetime.now(timezone.utc)


# def normalize_email(email):
#     return str(email).strip().lower()


# def normalize_datetime(value):
#     if value and value.tzinfo is None:
#         return value.replace(tzinfo=timezone.utc)
#     return value


# def hash_otp(otp):
#     return hashlib.sha256(
#         str(otp).strip().encode("utf-8")
#     ).hexdigest()


# def hash_captcha_answer(answer):
#     return hashlib.sha256(
#         str(answer).strip().lower().encode("utf-8")
#     ).hexdigest()


# # ==========================================
# # CAPTCHA GENERATION
# # ==========================================

# def create_login_captcha():
#     """
#     Generate a maths CAPTCHA and store only its hashed answer.
#     CAPTCHA expires after five minutes.
#     """

#     first_number = secrets.randbelow(10) + 1
#     second_number = secrets.randbelow(10) + 1

#     operation = secrets.choice(["+", "-"])

#     if operation == "-":
#         if second_number > first_number:
#             first_number, second_number = (
#                 second_number,
#                 first_number
#             )

#         correct_answer = first_number - second_number

#     else:
#         correct_answer = first_number + second_number

#     captcha_id = secrets.token_urlsafe(32)

#     question = (
#         f"{first_number} {operation} {second_number} = ?"
#     )

#     captcha_collection.insert_one({
#         "captcha_id": captcha_id,
#         "answer_hash": hash_captcha_answer(correct_answer),
#         "created_at": now_utc(),
#         "expires_at": now_utc() + timedelta(
#             seconds=CAPTCHA_EXPIRY_SECONDS
#         )
#     })

#     # Remove expired CAPTCHA records.
#     captcha_collection.delete_many({
#         "expires_at": {
#             "$lt": now_utc()
#         }
#     })

#     return {
#         "captcha_id": captcha_id,
#         "question": question
#     }


# # ==========================================
# # VERIFY CAPTCHA
# # ==========================================

# def verify_login_captcha(captcha_id, answer):
#     """
#     Verify CAPTCHA answer.
#     Each CAPTCHA can be used only once.
#     """

#     if not captcha_id or not answer:
#         return False

#     record = captcha_collection.find_one({
#         "captcha_id": str(captcha_id)
#     })

#     if not record:
#         return False

#     # Consume CAPTCHA before checking the answer.
#     # This prevents reuse, including after an incorrect answer.
#     captcha_collection.delete_one({
#         "_id": record["_id"]
#     })

#     expires_at = normalize_datetime(
#         record.get("expires_at")
#     )

#     if not expires_at or now_utc() >= expires_at:
#         return False

#     supplied_hash = hash_captcha_answer(answer)

#     stored_hash = record.get("answer_hash", "")

#     return secrets.compare_digest(
#         stored_hash,
#         supplied_hash
#     )


# # ==========================================
# # SEND EMAIL
# # ==========================================

# def send_email_otp(email, otp, purpose="verification"):

#     gmail_address = os.getenv("GMAIL_ADDRESS")
#     gmail_password = os.getenv("GMAIL_APP_PASSWORD")

#     if not gmail_address or not gmail_password:
#         raise RuntimeError(
#             "Gmail SMTP settings are missing in backend .env"
#         )

#     if purpose == "password_reset":
#         heading = "Password Reset"
#         description = (
#             "Use this OTP to reset your Smart FoodCourt password."
#         )

#     elif purpose == "signup":
#         heading = "Account Email Verification"
#         description = (
#             "Use this OTP to verify your Smart FoodCourt account."
#         )

#     elif purpose == "restaurant_signup":
#         heading = "Restaurant Email Verification"
#         description = (
#             "Use this OTP to verify your Smart FoodCourt restaurant account."
#         )

#     else:
#         heading = "Email Verification"
#         description = (
#             "Use this OTP to verify your Smart FoodCourt email address."
#         )

#     message = EmailMessage()
#     message["Subject"] = "Smart FoodCourt - " + heading
#     message["From"] = gmail_address
#     message["To"] = normalize_email(email)

#     message.set_content(
#         "Hello,\n\n"
#         + heading
#         + "\n\n"
#         + description
#         + "\n\n"
#         + "Your OTP is: "
#         + otp
#         + "\n\n"
#         + "This OTP expires in 5 minutes.\n"
#         + "Do not share this OTP with anyone.\n\n"
#         + "Smart FoodCourt\n"
#         + "Eat Smart - Live Better."
#     )

#     context = ssl.create_default_context()

#     with smtplib.SMTP(
#         "smtp.gmail.com", 587, timeout=30
#     ) as server:
#         server.ehlo()
#         server.starttls(context=context)
#         server.ehlo()

#         server.login(gmail_address, gmail_password)
#         server.send_message(message)


# # ==========================================
# # CREATE AND SEND OTP
# # ==========================================

# def create_and_send_otp(
#     email,
#     purpose="verification",
#     extra_data=None
# ):

#     email = normalize_email(email)
#     now = now_utc()

#     existing = otp_collection.find_one({
#         "email": email,
#         "purpose": purpose
#     })

#     if existing:
#         created_at = normalize_datetime(
#             existing.get("created_at")
#         )

#         if created_at:
#             elapsed = (now - created_at).total_seconds()

#             if elapsed < OTP_RESEND_SECONDS:
#                 remaining = max(
#                     1,
#                     int(OTP_RESEND_SECONDS - elapsed)
#                 )

#                 raise ValueError(
#                     "Please wait "
#                     + str(remaining)
#                     + " seconds before requesting another OTP."
#                 )

#     otp = str(secrets.randbelow(900000) + 100000)

#     document = {
#         "email": email,
#         "purpose": purpose,
#         "otp_hash": hash_otp(otp),
#         "created_at": now,
#         "expires_at": now + timedelta(
#             seconds=OTP_EXPIRY_SECONDS
#         ),
#         "attempts": 0,
#         "extra_data": extra_data or {}
#     }

#     otp_collection.replace_one(
#         {
#             "email": email,
#             "purpose": purpose
#         },
#         document,
#         upsert=True
#     )

#     try:
#         send_email_otp(email, otp, purpose)

#     except Exception:
#         otp_collection.delete_one({
#             "email": email,
#             "purpose": purpose
#         })
#         raise

#     return True


# # ==========================================
# # VERIFY AND CONSUME OTP
# # ==========================================

# def _invalidate_or_delete_otp(record):
#     """Preserve pending signup extra_data on expiry/lockout."""

#     if record.get("extra_data"):
#         otp_collection.update_one(
#             {"_id": record["_id"]},
#             {
#                 "$set": {
#                     "otp_hash": "",
#                     "attempts": OTP_MAX_ATTEMPTS
#                 }
#             },
#         )
#     else:
#         otp_collection.delete_one({
#             "_id": record["_id"]
#         })


# def verify_and_consume_otp(
#     email,
#     otp,
#     purpose="verification"
# ):

#     email = normalize_email(email)
#     now = now_utc()

#     record = otp_collection.find_one({
#         "email": email,
#         "purpose": purpose
#     })

#     if not record:
#         return None

#     expires_at = normalize_datetime(
#         record.get("expires_at")
#     )

#     if not expires_at or now >= expires_at:
#         _invalidate_or_delete_otp(record)
#         return None

#     attempts = int(record.get("attempts", 0))

#     if attempts >= OTP_MAX_ATTEMPTS or not record.get("otp_hash"):
#         _invalidate_or_delete_otp(record)
#         return None

#     supplied_hash = hash_otp(otp)
#     stored_hash = record.get("otp_hash", "")

#     if not secrets.compare_digest(
#         stored_hash,
#         supplied_hash
#     ):

#         otp_collection.update_one(
#             {
#                 "_id": record["_id"],
#                 "attempts": {"$lt": OTP_MAX_ATTEMPTS}
#             },
#             {
#                 "$inc": {
#                     "attempts": 1
#                 }
#             }
#         )

#         latest = otp_collection.find_one({
#             "_id": record["_id"]
#         })

#         if latest and latest.get("attempts", 0) >= OTP_MAX_ATTEMPTS:
#             _invalidate_or_delete_otp(latest)

#         return None

#     otp_collection.delete_one({
#         "_id": record["_id"]
#     })

#     return record.get("extra_data", {})


# # ==========================================
# # CHECK LOGIN LOCK
# # ==========================================

# def check_login_lock(email, account_type="customer"):

#     email = normalize_email(email)
#     now = now_utc()

#     record = login_attempts_collection.find_one({
#         "email": email,
#         "account_type": account_type
#     })

#     if not record:
#         return 0

#     locked_until = normalize_datetime(
#         record.get("locked_until")
#     )

#     if not locked_until:
#         return 0

#     remaining = int(
#         (locked_until - now).total_seconds()
#     )

#     if remaining > 0:
#         return remaining

#     login_attempts_collection.delete_one({
#         "_id": record["_id"]
#     })

#     return 0


# # ==========================================
# # RECORD FAILED LOGIN
# # ==========================================

# def record_failed_login(email, account_type="customer"):

#     email = normalize_email(email)
#     now = now_utc()

#     record = login_attempts_collection.find_one({
#         "email": email,
#         "account_type": account_type
#     })

#     if record and record.get("locked_until"):

#         remaining = check_login_lock(
#             email,
#             account_type
#         )

#         if remaining > 0:
#             return remaining

#     login_attempts_collection.update_one(
#         {
#             "email": email,
#             "account_type": account_type
#         },
#         {
#             "$inc": {
#                 "failed_attempts": 1
#             },
#             "$setOnInsert": {
#                 "email": email,
#                 "account_type": account_type
#             }
#         },
#         upsert=True
#     )

#     updated = login_attempts_collection.find_one({
#         "email": email,
#         "account_type": account_type
#     })

#     if (
#         updated
#         and updated.get("failed_attempts", 0) >= LOCK_AFTER_ATTEMPTS
#     ):

#         locked_until = now + timedelta(
#             seconds=LOCK_DURATION_SECONDS
#         )

#         login_attempts_collection.update_one(
#             {
#                 "_id": updated["_id"]
#             },
#             {
#                 "$set": {
#                     "locked_until": locked_until
#                 }
#             }
#         )

#         return LOCK_DURATION_SECONDS

#     return 0


# # ==========================================
# # CLEAR LOGIN ATTEMPTS AFTER SUCCESS
# # ==========================================

# def clear_login_attempts(email, account_type="customer"):

#     login_attempts_collection.delete_one({
#         "email": normalize_email(email),
#         "account_type": account_type
#     })



import os
import smtplib
import secrets
import hashlib
import ssl

from pathlib import Path
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from dotenv import load_dotenv

from app.db_config import db


# ==========================================
# ENVIRONMENT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_FILE)


# ==========================================
# DATABASE COLLECTIONS
# ==========================================

otp_collection = db["auth_otps"]
login_attempts_collection = db["login_attempts"]
captcha_collection = db["login_captchas"]


# ==========================================
# SECURITY SETTINGS
# ==========================================

LOCK_AFTER_ATTEMPTS = 3
LOCK_DURATION_SECONDS = 120

OTP_EXPIRY_SECONDS = 300
OTP_RESEND_SECONDS = 60
OTP_MAX_ATTEMPTS = 5

CAPTCHA_EXPIRY_SECONDS = 300


# ==========================================
# TIME AND HASH HELPERS
# ==========================================

def now_utc():
    return datetime.now(timezone.utc)


def normalize_email(email):
    return str(email).strip().lower()


def normalize_datetime(value):
    if value and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def hash_otp(otp):
    return hashlib.sha256(
        str(otp).strip().encode("utf-8")
    ).hexdigest()


def hash_captcha_answer(answer):
    return hashlib.sha256(
        str(answer).strip().lower().encode("utf-8")
    ).hexdigest()


# ==========================================
# CAPTCHA GENERATION
# ==========================================

def create_login_captcha():
    """
    Generate a maths CAPTCHA.
    Store only the hashed answer.
    CAPTCHA expires after five minutes.
    """

    first_number = secrets.randbelow(10) + 1
    second_number = secrets.randbelow(10) + 1

    operation = secrets.choice(["+", "-"])

    if operation == "-":

        if second_number > first_number:
            first_number, second_number = (
                second_number,
                first_number
            )

        correct_answer = first_number - second_number

    else:
        correct_answer = first_number + second_number

    captcha_id = secrets.token_urlsafe(32)

    question = (
        f"{first_number} {operation} {second_number} = ?"
    )

    now = now_utc()

    captcha_collection.insert_one({
        "captcha_id": captcha_id,
        "answer_hash": hash_captcha_answer(correct_answer),
        "created_at": now,
        "expires_at": now + timedelta(
            seconds=CAPTCHA_EXPIRY_SECONDS
        )
    })

    # Remove expired CAPTCHA records.
    captcha_collection.delete_many({
        "expires_at": {
            "$lt": now
        }
    })

    return {
        "captcha_id": captcha_id,
        "question": question
    }


# ==========================================
# VERIFY CAPTCHA
# ==========================================

def verify_login_captcha(captcha_id, answer):
    """
    Verify CAPTCHA answer.
    Each CAPTCHA can be used only once.
    """

    if not captcha_id or answer is None:
        return False

    record = captcha_collection.find_one({
        "captcha_id": str(captcha_id)
    })

    if not record:
        return False

    # Consume CAPTCHA before checking the answer.
    # Prevents reuse, even after an incorrect answer.
    captcha_collection.delete_one({
        "_id": record["_id"]
    })

    expires_at = normalize_datetime(
        record.get("expires_at")
    )

    if not expires_at or now_utc() >= expires_at:
        return False

    supplied_hash = hash_captcha_answer(answer)
    stored_hash = record.get("answer_hash", "")

    return secrets.compare_digest(
        stored_hash,
        supplied_hash
    )


# ==========================================
# SEND EMAIL OTP
# ==========================================

def send_email_otp(email, otp, purpose="verification"):

    gmail_address = os.getenv("GMAIL_ADDRESS")
    gmail_password = os.getenv("GMAIL_APP_PASSWORD")

    if not gmail_address or not gmail_password:
        raise RuntimeError(
            "Gmail SMTP settings are missing in backend .env"
        )

    if purpose == "password_reset":

        heading = "Password Reset"

        description = (
            "Use this OTP to reset your Smart FoodCourt password."
        )

    elif purpose == "signup":

        heading = "Account Email Verification"

        description = (
            "Use this OTP to verify your Smart FoodCourt account."
        )

    elif purpose == "restaurant_signup":

        heading = "Restaurant Email Verification"

        description = (
            "Use this OTP to verify your Smart FoodCourt restaurant account."
        )

    else:

        heading = "Email Verification"

        description = (
            "Use this OTP to verify your Smart FoodCourt email address."
        )

    message = EmailMessage()

    message["Subject"] = "Smart FoodCourt - " + heading
    message["From"] = gmail_address
    message["To"] = normalize_email(email)

    message.set_content(
        "Hello,\n\n"
        + heading
        + "\n\n"
        + description
        + "\n\n"
        + "Your OTP is: "
        + otp
        + "\n\n"
        + "This OTP expires in 5 minutes.\n"
        + "Do not share this OTP with anyone.\n\n"
        + "Smart FoodCourt\n"
        + "Eat Smart - Live Better."
    )

    context = ssl.create_default_context()

    with smtplib.SMTP(
        "smtp.gmail.com", 587, timeout=30
    ) as server:

        server.ehlo()
        server.starttls(context=context)
        server.ehlo()

        server.login(gmail_address, gmail_password)
        server.send_message(message)


# ==========================================
# CREATE AND SEND OTP
# ==========================================

def create_and_send_otp(
    email,
    purpose="verification",
    extra_data=None
):

    email = normalize_email(email)
    now = now_utc()

    existing = otp_collection.find_one({
        "email": email,
        "purpose": purpose
    })

    if existing:

        created_at = normalize_datetime(
            existing.get("created_at")
        )

        if created_at:

            elapsed = (now - created_at).total_seconds()

            if elapsed < OTP_RESEND_SECONDS:

                remaining = max(
                    1,
                    int(OTP_RESEND_SECONDS - elapsed)
                )

                raise ValueError(
                    "Please wait "
                    + str(remaining)
                    + " seconds before requesting another OTP."
                )

    otp = str(secrets.randbelow(900000) + 100000)

    document = {
        "email": email,
        "purpose": purpose,
        "otp_hash": hash_otp(otp),
        "created_at": now,
        "expires_at": now + timedelta(
            seconds=OTP_EXPIRY_SECONDS
        ),
        "attempts": 0,
        "extra_data": extra_data or {}
    }

    # Save OTP before sending email.
    otp_collection.replace_one(
        {
            "email": email,
            "purpose": purpose
        },
        document,
        upsert=True
    )

    try:

        send_email_otp(email, otp, purpose)

    except Exception:

        otp_collection.delete_one({
            "email": email,
            "purpose": purpose
        })

        raise

    return True


# ==========================================
# INVALIDATE OR DELETE OTP
# ==========================================

def _invalidate_or_delete_otp(record):
    """
    Preserve pending signup extra_data on expiry/lockout
    so Resend OTP still works.
    """

    if record.get("extra_data"):

        otp_collection.update_one(
            {"_id": record["_id"]},
            {
                "$set": {
                    "otp_hash": "",
                    "attempts": OTP_MAX_ATTEMPTS
                }
            }
        )

    else:

        otp_collection.delete_one({
            "_id": record["_id"]
        })


# ==========================================
# VERIFY AND CONSUME OTP
# ==========================================

def verify_and_consume_otp(
    email,
    otp,
    purpose="verification"
):

    email = normalize_email(email)
    now = now_utc()

    record = otp_collection.find_one({
        "email": email,
        "purpose": purpose
    })

    if not record:
        return None

    expires_at = normalize_datetime(
        record.get("expires_at")
    )

    if not expires_at or now >= expires_at:

        _invalidate_or_delete_otp(record)

        return None

    attempts = int(record.get("attempts", 0))

    if attempts >= OTP_MAX_ATTEMPTS or not record.get("otp_hash"):

        _invalidate_or_delete_otp(record)

        return None

    supplied_hash = hash_otp(otp)
    stored_hash = record.get("otp_hash", "")

    if not secrets.compare_digest(
        stored_hash,
        supplied_hash
    ):

        otp_collection.update_one(
            {
                "_id": record["_id"],
                "attempts": {"$lt": OTP_MAX_ATTEMPTS}
            },
            {
                "$inc": {
                    "attempts": 1
                }
            }
        )

        latest = otp_collection.find_one({
            "_id": record["_id"]
        })

        if (
            latest
            and latest.get("attempts", 0) >= OTP_MAX_ATTEMPTS
        ):

            _invalidate_or_delete_otp(latest)

        return None

    # Consume OTP so it cannot be reused.
    otp_collection.delete_one({
        "_id": record["_id"]
    })

    return record.get("extra_data", {})


# ==========================================
# CHECK LOGIN LOCK
# ==========================================

def check_login_lock(email, account_type="customer"):

    email = normalize_email(email)
    now = now_utc()

    record = login_attempts_collection.find_one({
        "email": email,
        "account_type": account_type
    })

    if not record:
        return 0

    locked_until = normalize_datetime(
        record.get("locked_until")
    )

    if not locked_until:
        return 0

    remaining = int(
        (locked_until - now).total_seconds()
    )

    if remaining > 0:
        return remaining

    # Lock expired. Reset failed attempts.
    login_attempts_collection.delete_one({
        "_id": record["_id"]
    })

    return 0


# ==========================================
# RECORD FAILED LOGIN
# ==========================================

def record_failed_login(email, account_type="customer"):

    email = normalize_email(email)
    now = now_utc()

    record = login_attempts_collection.find_one({
        "email": email,
        "account_type": account_type
    })

    if record and record.get("locked_until"):

        remaining = check_login_lock(
            email,
            account_type
        )

        if remaining > 0:
            return remaining

    login_attempts_collection.update_one(
        {
            "email": email,
            "account_type": account_type
        },
        {
            "$inc": {
                "failed_attempts": 1
            },
            "$setOnInsert": {
                "email": email,
                "account_type": account_type
            }
        },
        upsert=True
    )

    updated = login_attempts_collection.find_one({
        "email": email,
        "account_type": account_type
    })

    if (
        updated
        and updated.get("failed_attempts", 0) >= LOCK_AFTER_ATTEMPTS
    ):

        locked_until = now + timedelta(
            seconds=LOCK_DURATION_SECONDS
        )

        login_attempts_collection.update_one(
            {
                "_id": updated["_id"]
            },
            {
                "$set": {
                    "locked_until": locked_until
                }
            }
        )

        return LOCK_DURATION_SECONDS

    return 0


# ==========================================
# CLEAR LOGIN ATTEMPTS AFTER SUCCESS
# ==========================================

def clear_login_attempts(email, account_type="customer"):

    login_attempts_collection.delete_one({
        "email": normalize_email(email),
        "account_type": account_type
    })

# ==========================================
# SEND RESTAURANT REJECTION EMAIL
# ==========================================

def send_restaurant_rejection_email(
    email,
    restaurant_name,
    reason
):
    gmail_address = os.getenv("GMAIL_ADDRESS")
    gmail_password = os.getenv("GMAIL_APP_PASSWORD")

    if not gmail_address or not gmail_password:
        raise RuntimeError(
            "Gmail SMTP settings are missing in backend .env"
        )

    message = EmailMessage()

    message["Subject"] = (
        "Smart FoodCourt - Restaurant Registration Rejected"
    )
    message["From"] = gmail_address
    message["To"] = normalize_email(email)

    message.set_content(
        f"Dear Restaurant Owner,\n\n"
        f"We regret to inform you that your restaurant "
        f"registration has been rejected.\n\n"
        f"Restaurant Name: {restaurant_name}\n\n"
        f"Reason for Rejection:\n{reason}\n\n"
        f"If you have any questions, please contact our "
        f"support team.\n\n"
        f"Regards,\n"
        f"Smart FoodCourt Admin Team\n"
        f"Eat Smart - Live Better."
    )

    context = ssl.create_default_context()

    with smtplib.SMTP(
        "smtp.gmail.com", 587, timeout=30
    ) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()

        server.login(gmail_address, gmail_password)
        server.send_message(message)
