"""python manage.py restore_db <file>: loads a file made by `backup_db` into a new database (after `migrate`)."""

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from books.models import Genre


class Command(BaseCommand):
    help = "Load a backup into an empty database. Refuses when the database already has users."

    def add_arguments(self, parser):
        parser.add_argument("file")

    @transaction.atomic
    def handle(self, file, **options):
        if get_user_model().objects.exists():
            raise CommandError("This database already has users. Restore into a new, empty one.")
        Genre.objects.all().delete()  # `migrate` made them; the backup has its own
        call_command("loaddata", file, verbosity=0)
        self.stdout.write(f"Restored {get_user_model().objects.count()} accounts.")
