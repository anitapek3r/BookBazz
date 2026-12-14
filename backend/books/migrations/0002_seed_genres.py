from django.db import migrations

GENRES = [
    "Adventure", "Biography & Memoir", "Children's", "Classics", "Comics & Graphic Novels",
    "Cooking", "Fantasy", "Historical Fiction", "History", "Horror", "Humor", "Mystery & Thriller",
    "Non-fiction", "Philosophy", "Poetry", "Religion & Spirituality", "Romance", "Science",
    "Science Fiction", "Self-help", "Textbooks & Education", "Young Adult", "Other",
]


def add_genres(apps, schema_editor):
    Genre = apps.get_model("books", "Genre")
    for name in GENRES:
        Genre.objects.get_or_create(name=name)


def remove_genres(apps, schema_editor):
    Genre = apps.get_model("books", "Genre")
    Genre.objects.filter(name__in=GENRES).delete()


class Migration(migrations.Migration):
    dependencies = [("books", "0001_initial")]

    operations = [migrations.RunPython(add_genres, remove_genres)]
