"""
Contact us (About page): a reader's message is emailed to the owner of the site.

The owner's address (settings.CONTACT_EMAIL) is known only to the server: it is never in an answer, and not in the code
either, because the repository is public. The owner answers by pressing Reply (Reply-To = the address the reader wrote).
"""

import logging

from django.conf import settings
from django.core.mail import EmailMessage

from .passwords import is_demo

log = logging.getLogger(__name__)


def available() -> bool:
    return bool(settings.EMAIL_AVAILABLE and settings.CONTACT_EMAIL)


def send(user, title: str, message: str, reply_to: str) -> bool:
    """False = the mail server refused it, so the page can say so instead of losing the message."""
    title = " ".join(title.split())  # one line: a line break in a subject is refused
    who = f"{user.display_name} (reader {user.pk}{', the demo account' if is_demo(user) else ''})"
    body = f"{message}\n\n--\nFrom: {who}\nAnswer to: {reply_to}\nSent from the About page of BookBazz"
    email = EmailMessage(
        f"[BookBazz] {title}",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [settings.CONTACT_EMAIL],
        reply_to=[reply_to],
    )
    try:
        email.send()
    except Exception:  # the reason goes to the server's log, never to the reader: it may hold the address
        log.exception("A message from the About page could not be sent")
        return False
    return True
