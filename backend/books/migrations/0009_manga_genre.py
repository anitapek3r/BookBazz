from django.db import migrations


def add_manga(apps, schema_editor):
    apps.get_model("books", "Genre").objects.get_or_create(name="Manga")


def remove_manga(apps, schema_editor):
    apps.get_model("books", "Genre").objects.filter(name="Manga").delete()


class Migration(migrations.Migration):
    dependencies = [("books", "0008_wish_translations")]

    operations = [migrations.RunPython(add_manga, remove_manga)]
