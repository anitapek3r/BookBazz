"""
The /admin/ site. It can read every account and remove anything, so it gets more protection than the website:
- a code from an authenticator app after the password (ADMIN_2FA; set one up with `manage.py admin_2fa <email>`),
- the same limit on wrong passwords as the website's login,
- an address of its own (ADMIN_URL), so programs that try /admin/ everywhere don't find it.
"""

from django import forms
from django.conf import settings
from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError
from django_otp import match_token


class LimitedTries:
    def clean(self):
        from users import login_guard

        email = self.cleaned_data.get("username") or ""
        try:
            login_guard.count_try(self.request, email)
        except login_guard.TooManyTries as e:
            raise ValidationError(str(e.detail)) from e
        cleaned = super().clean()  # raises when the password or the code is wrong
        login_guard.forget_tries(self.request, email)
        return cleaned


class PasswordForm(LimitedTries, AdminAuthenticationForm):
    pass


class PasswordAndCodeForm(PasswordForm):
    code = forms.CharField(
        label="Code from your app",
        max_length=16,
        widget=forms.TextInput(attrs={"class": "vTextField", "autocomplete": "one-time-code"}),
        help_text="Or a backup code.",
    )

    def confirm_login_allowed(self, user):
        """Called after the password was right. django-otp limits wrong codes as well, and each code works once."""
        super().confirm_login_allowed(user)
        code = "".join(self.data.get("code", "").split())
        # tells the login (and the middleware after it) that this session passed the second step
        user.otp_device = match_token(user, code) if code else None
        if user.otp_device is None:
            raise ValidationError("Wrong code. Codes change every 30 seconds: try the newest one.", code="wrong_code")


class BookBazzAdminSite(AdminSite):
    site_header = site_title = "BookBazz admin"

    @property
    def login_form(self):
        return PasswordAndCodeForm if settings.ADMIN_2FA else PasswordForm

    @property
    def login_template(self):
        return "users/admin_login.html" if settings.ADMIN_2FA else None

    def has_permission(self, request):
        return super().has_permission(request) and (not settings.ADMIN_2FA or request.user.is_verified())
