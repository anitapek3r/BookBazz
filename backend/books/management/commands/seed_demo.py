"""
python manage.py seed_demo           add demo readers, books, bundles, wishlists and a chat (safe to run twice)
python manage.py seed_demo --reset   delete the demo readers (and everything they own) first

All demo accounts use the password in DEMO_PASSWORD. Covers are generated patterns, not real book covers.
"""

import io
import random
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw

from books.models import BundleItem, Genre, Listing, ListingPhoto

DEMO_PASSWORD = "bookbazz-demo"
DEMO_DOMAIN = "demo.bookbazz.app"

READERS = [
    ("noa", "Noa"),
    ("daniel", "Daniel"),
    ("maya", "Maya"),
    ("alex", "Alex"),
]

COVER_COLORS = ["#2F8A43", "#1E5E34", "#F5A04A", "#F7C51E", "#7A4E9C", "#2D6CA2", "#B3261E", "#3E7C7A"]

# (owner, library, title, author, genres, price, condition, language, bundle items)
BOOKS = [
    ("noa", "SELL", "The Hobbit", "J.R.R. Tolkien", ["Fantasy", "Classics"], 35, "GOOD", "EN", None),
    ("noa", "SELL", "Dune", "Frank Herbert", ["Science Fiction"], 45, "VERY_GOOD", "EN", None),
    ("noa", "SELL", "Pride and Prejudice", "Jane Austen", ["Classics", "Romance"], 25, "ACCEPTABLE", "EN", None),
    ("noa", "SELL", "Harry Potter", "J.K. Rowling", ["Fantasy", "Young Adult"], 180, "GOOD", "EN", [
        "Harry Potter and the Philosopher's Stone", "Harry Potter and the Chamber of Secrets",
        "Harry Potter and the Prisoner of Azkaban", "Harry Potter and the Goblet of Fire",
        "Harry Potter and the Order of the Phoenix", "Harry Potter and the Half-Blood Prince",
        "Harry Potter and the Deathly Hallows",
    ]),
    ("noa", "BUY", "Sapiens", "Yuval Noah Harari", ["History", "Non-fiction"], 50, "GOOD", "EN", None),
    ("noa", "BUY", "The Little Prince", "Antoine de Saint-Exupéry", ["Children's", "Classics"], 30, "GOOD", "EN", None),

    ("daniel", "SELL", "Sapiens", "Yuval Noah Harari", ["History", "Non-fiction"], 55, "LIKE_NEW", "EN", None),
    ("daniel", "SELL", "הנסיך הקטן", "אנטואן דה סנט-אכזופרי", ["Children's", "Classics"], 28, "VERY_GOOD", "HE", None),
    ("daniel", "SELL", "Война и мир", "Лев Толстой", ["Classics", "Historical Fiction"], 60, "GOOD", "RU", None),
    ("daniel", "SELL", "The Lord of the Rings", "J.R.R. Tolkien", ["Fantasy", "Adventure"], 120, "GOOD", "EN", [
        "The Fellowship of the Ring", "The Two Towers", "The Return of the King",
    ]),
    ("daniel", "SELL", "Gone Girl", "Gillian Flynn", ["Mystery & Thriller"], 32, "LIKE_NEW", "EN", None),
    ("daniel", "BUY", "Dune", "Frank Herbert", ["Science Fiction"], 40, "GOOD", "EN", None),

    ("maya", "SELL", "Matilda", "Roald Dahl", ["Children's", "Humor"], 22, "GOOD", "EN", None),
    ("maya", "SELL", "Atomic Habits", "James Clear", ["Self-help"], 48, "NEW", "EN", None),
    ("maya", "SELL", "1984", "George Orwell", ["Classics", "Science Fiction"], 30, "VERY_GOOD", "EN", None),
    ("maya", "SELL", "Salt, Fat, Acid, Heat", "Samin Nosrat", ["Cooking"], 70, "LIKE_NEW", "EN", None),
    ("maya", "BUY", "The Two Towers", "J.R.R. Tolkien", ["Fantasy"], 40, "GOOD", "EN", None),
    ("maya", "BUY", "Gone Girl", "Gillian Flynn", ["Mystery & Thriller"], 30, "GOOD", "EN", None),

    ("alex", "SELL", "Brave New World", "Aldous Huxley", ["Classics", "Science Fiction"], 27, "ACCEPTABLE", "EN", None),
    ("alex", "SELL", "The Name of the Wind", "Patrick Rothfuss", ["Fantasy"], 38, "VERY_GOOD", "EN", None),
    ("alex", "SELL", "Steve Jobs", "Walter Isaacson", ["Biography & Memoir"], 42, "GOOD", "EN", None),
    ("alex", "BUY", "Matilda", "Roald Dahl", ["Children's"], 25, "GOOD", "EN", None),
]


def make_cover(seed: int, color: str) -> ContentFile:
    """
    A generated, text-free cover (titles are shown by the site under each cover, in any language):
    a coloured board with a spine shadow and one of a few simple patterns.
    """
    rng = random.Random(seed)
    w, h = 600, 800
    ink, paper = "#1A1A1A", "#FFFDF4"
    img = Image.new("RGB", (w, h), color)
    draw = ImageDraw.Draw(img)
    pattern = seed % 4
    if pattern == 0:  # stripes
        for y in range(120, h, 90):
            draw.rectangle([60, y, w, y + 28], fill=paper)
    elif pattern == 1:  # big circle
        r = rng.randint(170, 230)
        cx, cy = w // 2 + 20, h // 2
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=paper, outline=ink, width=8)
    elif pattern == 2:  # framed panel
        draw.rounded_rectangle([90, 150, w - 60, h - 150], radius=30, outline=paper, width=14)
        draw.rounded_rectangle([140, 220, w - 110, 300], radius=12, fill=paper)
    else:  # dots
        for y in range(80, h, 110):
            for x in range(110, w, 110):
                draw.ellipse([x - 18, y - 18, x + 18, y + 18], fill=paper)
    draw.rectangle([0, 0, 40, h], fill=ink)  # spine shadow
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return ContentFile(buf.getvalue(), name="cover.jpg")


class Command(BaseCommand):
    help = "Create demo readers, books, bundles and wishlists."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing demo readers first.")

    @transaction.atomic
    def handle(self, *args, reset=False, **options):
        User = get_user_model()
        demo_users = User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}")
        if reset:
            count = demo_users.count()
            demo_users.delete()
            self.stdout.write(f"Deleted {count} demo readers.")
        elif demo_users.exists():
            self.stdout.write("Demo data already exists (use --reset to recreate it).")
            return

        rng = random.Random(42)
        users = {}
        for key, name in READERS:
            users[key] = User.objects.create_user(
                email=f"{key}@{DEMO_DOMAIN}", password=DEMO_PASSWORD, display_name=name
            )

        genres = {g.name: g for g in Genre.objects.all()}
        for n, (owner, library, title, author, genre_names, price, condition, language, items) in enumerate(BOOKS):
            listing = Listing.objects.create(
                owner=users[owner], library=library, title=title, author=author, price=Decimal(price),
                condition=condition, language=language, is_bundle=bool(items),
                details="Demo listing — generated cover." if library == "SELL" else "",
            )
            listing.genres.set([genres[n] for n in genre_names if n in genres])
            ListingPhoto.objects.create(listing=listing, image=make_cover(n, rng.choice(COVER_COLORS)))
            for i, item in enumerate(items or []):
                BundleItem.objects.create(listing=listing, title=item, author=author, position=i)

        self.stdout.write(self.style.SUCCESS(
            f"Created {len(READERS)} demo readers and {len(BOOKS)} listings. "
            f"Log in as e.g. noa@{DEMO_DOMAIN} / {DEMO_PASSWORD}"
        ))
