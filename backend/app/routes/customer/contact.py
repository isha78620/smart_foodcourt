
import os
import smtplib
from pathlib import Path
from email.message import EmailMessage

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr, Field


# Load backend .env file
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

router = APIRouter(
    prefix="/api/contact",
    tags=["Contact"]
)

RECEIVER_EMAIL = "smartfoodcourt01@gmail.com"


class ContactRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    subject: str = Field(min_length=2, max_length=150)
    message: str = Field(min_length=5, max_length=5000)


@router.post("/send")
def send_contact_message(data: ContactRequest):

    gmail_address = os.getenv("GMAIL_ADDRESS")
    gmail_password = os.getenv("GMAIL_APP_PASSWORD")

    if not gmail_address or not gmail_password:
        raise HTTPException(
            status_code=500,
            detail="Email service is not configured."
        )

    email_message = EmailMessage()

    email_message["Subject"] = f"Smart FoodCourt Contact: {data.subject}"
    email_message["From"] = gmail_address
    email_message["To"] = RECEIVER_EMAIL
    email_message["Reply-To"] = str(data.email)

    email_message.set_content(
        f"""
New Contact Form Message - Smart FoodCourt

Name: {data.name}
Email: {data.email}
Subject: {data.subject}

Message:
{data.message}
"""
    )

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(gmail_address, gmail_password)
            server.send_message(email_message)

        return {
            "success": True,
            "message": "Your message has been sent successfully!"
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to send your message. Please try again later."
        )
