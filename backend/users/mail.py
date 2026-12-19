"""
The emails BookBazz sends, in the reader's language. Texts never contain anything another person typed (such as a
name): anyone can sign up with any address, and must not be able to send strangers their own words from our server.
"""

import logging
import threading

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.translation import gettext as _

from . import tokens

log = logging.getLogger(__name__)


def _deliver(message):
    try:
        message.send()
    except Exception:  # the request was already answered; show the reason in the server's log
        log.exception("An email could not be sent")


def _send(to, language, build):
    """`build()` returns (subject, paragraphs, button text or None, link or None), in the chosen language."""
    if not settings.EMAIL_AVAILABLE:
        log.warning("No email service is set up (EMAIL_HOST): an email was not sent.")
        return
    with translation.override(language or settings.LANGUAGE_CODE):
        subject, paragraphs, button, link = build()
        context = {
            "subject": subject,
            "paragraphs": paragraphs,
            "button": button,
            "link": link,
            "rtl": translation.get_language_bidi(),
            "lang": translation.get_language(),
        }
        html = render_to_string("users/email/message.html", context)
    text = "\n\n".join([*paragraphs, *([link] if link else []), "BookBazz"])
    message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to])
    message.attach_alternative(html, "text/html")

    def go():
        # In the background: the answer doesn't wait for the mail server, and the time it takes
        # doesn't tell whether an address has an account.
        if settings.EMAIL_IN_BACKGROUND:
            threading.Thread(target=_deliver, args=[message], daemon=True).start()
        else:
            _deliver(message)

    transaction.on_commit(go)


def _link(path, token):
    # After "#": browsers never send that part to a server, so the key stays out of logs and Referer headers.
    return f"{settings.FRONTEND_URL}/{path}#{token}"


def send_confirm_email(user):
    link = _link("confirm-email", tokens.make_link_token(tokens.CONFIRM_EMAIL, user))
    _send(
        user.email,
        user.language,
        lambda: (
            _("Confirm your email for BookBazz"),
            [
                _("Press the button to confirm that this email address is yours. The link works for 3 days."),
                _("If you didn't open a BookBazz account, ignore this email."),
            ],
            _("Confirm my email"),
            link,
        ),
    )


def send_reset_password(user):
    link = _link("reset-password", tokens.make_link_token(tokens.RESET_PASSWORD, user))
    _send(
        user.email,
        user.language,
        lambda: (
            _("Choose a new BookBazz password"),
            [
                _("Press the button to choose a new password. The link works once, for 1 hour."),
                _("If you didn't ask for this, ignore this email. Your password stays the same."),
            ],
            _("Choose a new password"),
            link,
        ),
    )


def send_change_email(user, new_email):
    link = _link("confirm-email", "change." + tokens.make_link_token(tokens.CHANGE_EMAIL, user, email=new_email))
    _send(
        new_email,
        user.language,
        lambda: (
            _("Confirm your new BookBazz email"),
            [
                _("Press the button to use this address for your BookBazz account. The link works for 1 day."),
                _("If you didn't ask for this, ignore this email."),
            ],
            _("Confirm my new email"),
            link,
        ),
    )


def send_password_changed(user):
    _send(
        user.email,
        user.language,
        lambda: (
            _("Your BookBazz password was changed"),
            [
                _("The password of your BookBazz account was just changed, and other devices were logged out."),
                _("If this wasn't you, choose a new password now with “Forgot your password?” on the login page."),
            ],
            None,
            None,
        ),
    )


def send_email_changed(user, old_email):
    _send(
        old_email,
        user.language,
        lambda: (
            _("Your BookBazz email was changed"),
            [
                _("Your BookBazz account now uses another email address, and all devices were logged out."),
                _("If this wasn't you, someone else may know your password."),
            ],
            None,
            None,
        ),
    )


def send_new_report(report):
    """To the moderators (English)."""
    _send(
        settings.MODERATION_EMAIL,
        "en",
        lambda: (
            f"New BookBazz report #{report.pk}",
            [f"{report.get_kind_display()}, {report.get_reason_display()}. Open reports are in /admin/."],
            None,
            None,
        ),
    )


def send_listing_hidden(listing):
    title = listing.title
    _send(
        listing.owner.email,
        listing.owner.language,
        lambda: (
            _("One of your BookBazz listings was removed"),
            [_("A moderator removed your listing “{title}”. Other readers can't see it any more.").format(title=title)],
            None,
            None,
        ),
    )


def send_account_suspended(user):
    _send(
        user.email,
        user.language,
        lambda: (
            _("Your BookBazz account was suspended"),
            [_("A moderator suspended your account. You can't log in, and your books are hidden.")],
            None,
            None,
        ),
    )
