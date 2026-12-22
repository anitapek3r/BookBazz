from django.db import migrations


class Migration(migrations.Migration):
    """The Fiction genre came from main, the HIDDEN status from real-site."""

    dependencies = [
        ("books", "0010_fiction_genre"),
        ("books", "0010_hidden_status"),
    ]

    operations = []
