import logging
import os
import smtplib

from twilio.rest import Client
from email.message import EmailMessage

from flight_data import FlightData

logger = logging.getLogger(__name__)


class NotificationManager:
    """Send Twilio WhatsApp notifications containing flight deal details."""

    def __init__(self):
        """Initialize the Twilio client and flight formatting helper."""
        account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        auth_token = os.environ.get("TWILIO_AUTH_TOKEN")

        if not account_sid:
            logger.error("TWILIO_ACCOUNT_SID environment variable is not set")
            raise RuntimeError("Environment variable TWILIO_ACCOUNT_SID is not set")
        if not auth_token:
            logger.error("TWILIO_AUTH_TOKEN environment variable is not set")
            raise RuntimeError("Environment variable TWILIO_AUTH_TOKEN is not set")

        self.__client = Client(account_sid, auth_token)
        self.flight_data = FlightData()

        email_address = os.environ.get("EMAIL_ADDRESS")
        email_password = os.environ.get("EMAIL_PASSWORD")

        if not email_address:
            logger.error("EMAIL_ADDRESS environment variable is not set")
            raise RuntimeError("Environment variable EMAIL_ADDRESS is not set")

        if not email_password:
            logger.error("EMAIL_PASSWORD environment variable is not set")
            raise RuntimeError("Environment variable EMAIL_PASSWORD is not set")

        self.__email_address = email_address
        self.__email_password = email_password

    def send_notification(self, flight):
        """Send a WhatsApp flight deal notification."""
        text = self.flight_data.format(flight=flight)

        from_number = os.environ.get("TWILIO_WHATSAPP_FROM")
        to_number = os.environ.get("TWILIO_WHATSAPP_TO")

        if not from_number:
            logger.error("TWILIO_WHATSAPP_FROM environment variable is not set")
            raise RuntimeError(
                "Environment variable TWILIO_WHATSAPP_FROM is not set"
            )
        if not to_number:
            logger.error("TWILIO_WHATSAPP_TO environment variable is not set")
            raise RuntimeError(
                "Environment variable TWILIO_WHATSAPP_TO is not set"
            )

        logger.info("Sending WhatsApp flight notification")
        message = self.__client.messages.create(
            from_=from_number,
            body=text,
            to=to_number,
        )

        logger.info(
            "Sent WhatsApp flight notification: SID=%s, status=%s",
            message.sid,
            message.status,
        )

    def send_emails(self, flight, users):
        """Send an email with the flight deal to given user."""
        try:
            text = self.flight_data.format(flight=flight)

            for user in users["users"]:
                first_name = user["whatIsYourFirstName?"]
                last_name = user["whatIsYourLastName?"]
                email = user["whatIsYourEmail?"]

                logger.info("Sending email to %s", email)

                message = EmailMessage()
                message["Subject"] = "Cheap flight price found!"
                message["From"] = self.__email_address
                message["To"] = email
                message.set_content(
                    f"Hi {first_name} {last_name},\n{text}",
                    charset="utf-8",
                )

                with smtplib.SMTP(host="smtp.ethereal.email", port=587) as connection:
                    connection.starttls()
                    connection.login(
                        user=self.__email_address,
                        password=self.__email_password
                    )
                    connection.send_message(message)

                logger.info("Sent email to %s", email)
        except Exception:
            logger.exception(f"Failed to process or send flight deal emails.")
            raise