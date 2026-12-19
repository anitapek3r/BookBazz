"""
python manage.py admin_2fa you@example.com

Sets up the second step of the /admin/ login: shows a QR code for an authenticator app (Google Authenticator,
Microsoft Authenticator, 1Password, ...) and ten backup codes. Running it again replaces both (a lost phone).
"""

import io
import secrets

import segno
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

BACKUP_CODES = 10


class Command(BaseCommand):
    help = "Set up (or replace) the authenticator app of a staff account for the /admin/ login."

    def add_arguments(self, parser):
        parser.add_argument("email")

    @transaction.atomic
    def handle(self, email, **options):
        user = get_user_model().objects.filter(email=email.strip().lower(), is_staff=True).first()
        if user is None:
            raise CommandError("No staff account with this email. Create one first: python manage.py createsuperuser")
        TOTPDevice.objects.filter(user=user).delete()
        StaticDevice.objects.filter(user=user).delete()
        app = TOTPDevice.objects.create(user=user, name="Authenticator app")
        backup = StaticDevice.objects.create(user=user, name="Backup codes")
        codes = [secrets.token_hex(5) for _ in range(BACKUP_CODES)]
        for code in codes:
            backup.token_set.create(token=code)

        self.stdout.write("Scan this with your authenticator app:\n")
        picture = io.StringIO()
        segno.make(app.config_url, error="l").terminal(out=picture, compact=True)
        self.stdout.write(picture.getvalue())
        self.stdout.write(f"\nOr add it by hand: {app.config_url}\n")
        self.stdout.write("\nBackup codes, each works once. Keep them somewhere safe, not on the same phone:")
        self.stdout.write("\n".join(codes))
        self.stdout.write("\nAnyone who sees this can pass the second step: clear the window when you are done.")
