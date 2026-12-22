from django.db import migrations


def add_fiction(apps, schema_editor):
    apps.get_model("books", "Genre").objects.get_or_create(name="Fiction")


def remove_fiction(apps, schema_editor):
    apps.get_model("books", "Genre").objects.filter(name="Fiction").delete()


class Migration(migrations.Migration):
    dependencies = [("books", "0009_manga_genre")]

    operations = [migrations.RunPython(add_fiction, remove_fiction)]
