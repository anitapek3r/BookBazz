"""
python manage.py backup_db            saves backups/bookbazz-<date>-<time>.json.gz
python manage.py restore_db <file>    loads it into an empty database

Run it with DATABASE_URL set to the live database. The file holds every account (password hashes too) and message:
keep it private, never in the repository. Photos aren't inside; they are on Cloudinary.
"""

import gzip
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.utils import timezone

# Made again by `migrate`, or only of use to the server that wrote them (sessions: everyone logs in again).
LEFT_OUT = ["contenttypes", "auth.permission", "sessions", "admin.logentry", "token_blacklist"]


class Command(BaseCommand):
    help = "Save the whole database to a compressed file."

    def add_arguments(self, parser):
        parser.add_argument("--folder", default=str(settings.BASE_DIR / "backups"))

    def handle(self, folder, **options):
        Path(folder).mkdir(parents=True, exist_ok=True)
        path = Path(folder) / f"bookbazz-{timezone.localtime():%Y-%m-%d-%H%M%S}.json.gz"
        with transaction.atomic():
            if connection.vendor == "postgresql":  # one moment in time, also while people use the site
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            with gzip.open(path, "wt", encoding="utf-8") as file:
                call_command("dumpdata", exclude=LEFT_OUT, use_natural_foreign_keys=True, stdout=file)
        self.stdout.write(f"Saved {path} ({path.stat().st_size // 1024 + 1} KB)")
