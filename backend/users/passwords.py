"""
Forgot password: an email with a link that works once, for an hour.

The link carries Django's own password-reset token: it is signed, it expires (settings.PASSWORD_RESET_TIMEOUT), and it
is made from the current password, so it dies as soon as a new one is chosen. The login tokens are tied to the password
too (`login_is_current`), so a new password also logs out every other device.
"""

import logging
import threading

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.translation import gettext as _
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.utils import get_md5_hash_password

from .models import DEMO_DOMAIN

log = logging.getLogger(__name__)


def is_demo(user) -> bool:
    """The demo readers are shared by all visitors, and their addresses don't exist."""
    return user.email.endswith(f"@{DEMO_DOMAIN}") or user.email == settings.DEMO_LOGIN_EMAIL


def make_link(user) -> str:
    # After "#": browsers never send that part to a server, so the key stays out of logs.
    return f"{settings.FRONTEND_URL}/reset-password#{user.pk}.{default_token_generator.make_token(user)}"


def user_from_key(key: str):
    """The account a link's key ("<user id>.<token>") belongs to; None if made up, expired or already used."""
    user_id, _dot, token = key.partition(".")
    if not (user_id.isascii() and user_id.isdigit() and len(user_id) < 19):
        return None
    user = get_user_model().objects.filter(pk=int(user_id), is_active=True).first()
    return user if user and default_token_generator.check_token(user, token) else None


def send_link(email: str) -> None:
    """Email a link to the owner of this address, in the language of the request. No such account: does nothing."""
    user = get_user_model().objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None or is_demo(user):
        return
    link = make_link(user)
    subject = _("Choose a new BookBazz password")
    paragraphs = [
        _("Press the button to choose a new password. The link works once, for 1 hour."),
        _("If you didn't ask for this, ignore this email. Your password stays the same."),
    ]
    context = {
        "subject": subject,
        "paragraphs": paragraphs,
        "button": _("Choose a new password"),
        "link": link,
        "rtl": translation.get_language_bidi(),
        "lang": translation.get_language(),
    }
    message = EmailMultiAlternatives(
        subject, "\n\n".join([*paragraphs, link, "BookBazz"]), settings.DEFAULT_FROM_EMAIL, [user.email]
    )
    message.attach_alternative(render_to_string("users/email/message.html", context), "text/html")
    if settings.SHOW_EMAIL_LINKS:
        log.warning("No email service on this computer. The link in the email: %s", link)
    if settings.EMAIL_IN_BACKGROUND:
        # Not waiting for the mail server also hides that an account exists: every answer is equally fast.
        threading.Thread(target=_deliver, args=[message], daemon=True).start()
    else:
        _deliver(message)


def _deliver(message) -> None:
    try:
        message.send()
    except Exception:  # the visitor was already answered; the reason goes to the server's log
        log.exception("A password email could not be sent")


def login_is_current(token, user) -> bool:
    """Was this login token made with the password the account has now?"""
    return token.get(api_settings.REVOKE_TOKEN_CLAIM) == get_md5_hash_password(user.password)
