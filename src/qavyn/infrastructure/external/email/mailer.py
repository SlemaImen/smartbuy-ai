"""Sends the account emails through the SMTP server set in the environment."""

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)
TIMEOUT = 15


class EmailError(Exception):
    """The email could not be sent."""


class Mailer:
    def configured(self) -> bool:
        return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM"))

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = os.environ["SMTP_FROM"], to, subject
        message.set_content(body)
        host, user, password = os.environ["SMTP_HOST"], os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD")
        context = ssl.create_default_context()
        try:
            port = int(os.getenv("SMTP_PORT") or 587)
            # Port 465 is encrypted from the start; the others must accept to become so.
            server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context) if port == 465 \
                else smtplib.SMTP(host, port, timeout=TIMEOUT)
            with server:
                if port != 465:
                    server.starttls(context=context)
                if user and password:
                    server.login(user, password)
                server.send_message(message)
        except (OSError, smtplib.SMTPException, ValueError) as error:
            # The exception text may quote the address or the server's answer: only its kind is logged.
            logger.error("Account email not sent: %s", type(error).__name__)
            raise EmailError from None
