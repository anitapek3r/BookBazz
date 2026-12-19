"""
python manage.py seed_demo           add demo readers, books, bundles, wishlists, chats and trades (safe to run twice)
python manage.py seed_demo --reset   delete the demo readers (and everything they own) first

All demo accounts use the password in DEMO_PASSWORD. Covers are generated patterns, not real book covers.
"""

import io
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from books import alerts
from books.models import BundleItem, Genre, Listing, ListingPhoto, WishlistAlert
from users.models import PickupCity

DEMO_PASSWORD = "bookbazz-demo"
DEMO_DOMAIN = settings.DEMO_EMAIL_DOMAIN  # reserved: nobody can sign up with it

READERS = [
    ("noa", "Noa", "F"),
    ("daniel", "Daniel", "M"),
    ("maya", "Maya", "F"),
    ("alex", "Alex", "M"),
]

COVER_COLORS = ["#2F8A43", "#1E5E34", "#F5A04A", "#F7C51E", "#7A4E9C", "#2D6CA2", "#B3261E", "#3E7C7A"]

# (owner, library, title, author, genres, price, condition, language, bundle items)
BOOKS = [
    ("noa", "SELL", "The Hobbit", "J.R.R. Tolkien", ["Fantasy", "Classics"], 35, "GOOD", "EN", None),
    ("noa", "SELL", "Dune", "Frank Herbert", ["Science Fiction"], 45, "VERY_GOOD", "EN", None),
    ("noa", "SELL", "Pride and Prejudice", "Jane Austen", ["Classics", "Romance"], 25, "ACCEPTABLE", "EN", None),
    (
        "noa",
        "SELL",
        "Harry Potter",
        "J.K. Rowling",
        ["Fantasy", "Young Adult"],
        180,
        "GOOD",
        "EN",
        [
            "Harry Potter and the Philosopher's Stone",
            "Harry Potter and the Chamber of Secrets",
            "Harry Potter and the Prisoner of Azkaban",
            "Harry Potter and the Goblet of Fire",
            "Harry Potter and the Order of the Phoenix",
            "Harry Potter and the Half-Blood Prince",
            "Harry Potter and the Deathly Hallows",
        ],
    ),
    ("noa", "BUY", "Sapiens", "Yuval Noah Harari", ["History", "Non-fiction"], 50, "GOOD", "EN", None),
    ("noa", "BUY", "The Little Prince", "Antoine de Saint-Exupéry", ["Children's", "Classics"], 30, "GOOD", "EN", None),
    ("daniel", "SELL", "Sapiens", "Yuval Noah Harari", ["History", "Non-fiction"], 55, "LIKE_NEW", "EN", None),
    ("daniel", "SELL", "הנסיך הקטן", "אנטואן דה סנט-אכזופרי", ["Children's", "Classics"], 28, "VERY_GOOD", "HE", None),
    ("daniel", "SELL", "Война и мир", "Лев Толстой", ["Classics", "Historical Fiction"], 60, "GOOD", "RU", None),
    (
        "daniel",
        "SELL",
        "The Lord of the Rings",
        "J.R.R. Tolkien",
        ["Fantasy", "Adventure"],
        120,
        "GOOD",
        "EN",
        [
            "The Fellowship of the Ring",
            "The Two Towers",
            "The Return of the King",
        ],
    ),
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

# Noa's history, so Explore My Stats has charts to show: (library, title, author, genres, final price, months ago, bundle)
HISTORY = [
    ("BUY", "The Name of the Rose", "Umberto Eco", ["Mystery & Thriller", "Historical Fiction"], 38, 5, None),
    (
        "BUY",
        "Mistborn",
        "Brandon Sanderson",
        ["Fantasy"],
        90,
        4,
        ["The Final Empire", "The Well of Ascension", "The Hero of Ages"],
    ),
    ("BUY", "Educated", "Tara Westover", ["Biography & Memoir"], 35, 3, None),
    ("BUY", "The Night Circus", "Erin Morgenstern", ["Fantasy", "Romance"], 30, 1, None),
    ("BUY", "Sapiens: A Graphic History", "Yuval Noah Harari", ["History", "Comics & Graphic Novels"], 60, 0, None),
    ("SELL", "Twilight", "Stephenie Meyer", ["Young Adult", "Romance"], 20, 4, None),
    ("SELL", "The Da Vinci Code", "Dan Brown", ["Mystery & Thriller"], 25, 2, None),
    (
        "SELL",
        "Percy Jackson",
        "Rick Riordan",
        ["Young Adult", "Fantasy"],
        75,
        1,
        ["The Lightning Thief", "The Sea of Monsters", "The Titan's Curse"],
    ),
]

# ISBNs of the wishlist books: their covers come from the Open Library Covers API, like a real user's wishlist.
# (A real save looks up the cover id with books/covers.py; the seed links covers by ISBN so it works offline.)
WISHLIST_ISBN = {
    "Sapiens": "9780062316097",
    "The Little Prince": "9780156012195",
    "Dune": "9780441172719",
    "The Two Towers": "9780547928203",
    "Gone Girl": "9780307588371",
    "Matilda": "9780142410370",
    "The Name of the Rose": "9780156001311",
    "Mistborn": "9780765311788",
    "Educated": "9780399590504",
    "The Night Circus": "9780307744432",
    "Sapiens: A Graphic History": "9780063051331",
}
OPEN_LIBRARY_COVER = "https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false"


def wishlist_cover(title: str) -> dict:
    isbn = WISHLIST_ISBN.get(title, "")
    return {"isbn": isbn, "cover_url": OPEN_LIBRARY_COVER.format(isbn=isbn) if isbn else ""}


# Pickup cities (OpenStreetMap coordinates, typed in so seeding needs no internet)
CITIES = {
    "noa": [("Haifa", "Haifa, Haifa District, Israel", 32.7940, 34.9896)],
    "daniel": [
        ("Tel Aviv", "Tel Aviv-Yafo, Tel Aviv District, Israel", 32.0853, 34.7818),
        ("Jerusalem", "Jerusalem, Jerusalem District, Israel", 31.7683, 35.2137),
    ],
    "maya": [
        ("Haifa", "Haifa, Haifa District, Israel", 32.7940, 34.9896),
        ("Kiryat Tivon", "Kiryat Tivon, Haifa District, Israel", 32.7166, 35.1263),
    ],
    "alex": [("Be'er Sheva", "Be'er Sheva, Southern District, Israel", 31.2520, 34.7915)],
}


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
    help = "Create demo readers, books, bundles, wishlists, chats and trades."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing demo readers first.")
        parser.add_argument(
            "--auto",
            action="store_true",
            help="Used by the server's start command: does nothing unless DEMO_MODE is on (the real site).",
        )

    @transaction.atomic
    def handle(self, *args, reset=False, auto=False, **options):
        if auto and not settings.DEMO_MODE:
            self.stdout.write("DEMO_MODE is off: no demo data (real site).")
            return
        User = get_user_model()
        demo_users = User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}")
        if reset:
            count = demo_users.count()
            demo_users.delete()
            self.stdout.write(f"Deleted {count} demo readers.")
        elif demo_users.exists():
            # demo readers created before genders existed (2026-12-16) get theirs, so Hebrew addresses them right
            for key, _name, gender in READERS:
                demo_users.filter(email=f"{key}@{DEMO_DOMAIN}", gender="").update(gender=gender)
            # sites created before wishlist alerts existed (2026-12-17): alerts for the books already listed
            if not WishlistAlert.objects.exists():
                self.stdout.write(f"Created {alerts.rebuild_all()} wishlist alerts.")
            self.stdout.write("Demo data already exists (use --reset to recreate it).")
            return

        rng = random.Random(42)
        users = {}
        for key, name, gender in READERS:
            users[key] = User.objects.create_user(
                email=f"{key}@{DEMO_DOMAIN}", password=DEMO_PASSWORD, display_name=name, gender=gender
            )

        genres = {g.name: g for g in Genre.objects.all()}
        for n, (owner, library, title, author, genre_names, price, condition, language, items) in enumerate(BOOKS):
            listing = Listing.objects.create(
                owner=users[owner],
                library=library,
                title=title,
                author=author,
                language=language,
                is_bundle=bool(items),
                # the wishlist form has no price or condition (only cover, title, author, genres, language)
                price=Decimal(price) if library == "SELL" else None,
                condition=condition if library == "SELL" else "",
                details="Demo listing — generated cover." if library == "SELL" else "",
                **(wishlist_cover(title) if library == "BUY" else {}),
            )
            listing.genres.set([genres[n] for n in genre_names if n in genres])
            if library == "SELL":  # sellers photograph their copy; wishlist books get an Open Library cover
                ListingPhoto.objects.create(listing=listing, image=make_cover(n, rng.choice(COVER_COLORS)))
            for i, item in enumerate(items or []):
                BundleItem.objects.create(listing=listing, title=item, author=author, position=i)

        for key, cities in CITIES.items():
            for name, full_name, lat, lon in cities:
                PickupCity.objects.create(user=users[key], name=name, full_name=full_name, latitude=lat, longitude=lon)

        now = timezone.now()
        for n, (library, title, author, genre_names, price, months_ago, items) in enumerate(HISTORY):
            listing = Listing.objects.create(
                owner=users["noa"],
                library=library,
                title=title,
                author=author,
                language="EN",
                is_bundle=bool(items),
                price=Decimal(price) if library == "SELL" else None,
                condition="GOOD" if library == "SELL" else "",
                status="SOLD" if library == "SELL" else "BOUGHT",
                final_price=Decimal(price),
                closed_at=now - timedelta(days=30 * months_ago + 3),
                **(wishlist_cover(title) if library == "BUY" else {}),
            )
            listing.genres.set([genres[g] for g in genre_names if g in genres])
            if library == "SELL":
                ListingPhoto.objects.create(listing=listing, image=make_cover(100 + n, rng.choice(COVER_COLORS)))
            for i, item in enumerate(items or []):
                BundleItem.objects.create(listing=listing, title=item, author=author, position=i)

        chats = self.seed_chats(users)
        alert_count = alerts.rebuild_all()  # e.g. Noa's wishlist books that others sell

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(READERS)} demo readers, {len(BOOKS)} listings, {len(HISTORY)} sold/bought books"
                f", {chats} chats and {alert_count} wishlist alerts. "
                f"Log in as e.g. noa@{DEMO_DOMAIN} / {DEMO_PASSWORD}"
            )
        )

    def seed_chats(self, users) -> int:
        """
        Demo chats, each stopped at a different TRADE step so a visitor can carry it on:
          1. Noa -> Daniel (Sapiens): Daniel chose Dune      -> Noa must Approve / Reject
          2. Daniel -> Maya (Atomic Habits): matches found   -> Maya must choose (one is inside a bundle)
          3. Alex -> Maya (Matilda): trade requested         -> Maya must answer Yes / No
          4. Maya -> Noa (The Hobbit): plain chat with a photo, unread for Noa
        Everything goes through the same services the API uses, then timestamps are spread over the last days.
        """
        from chat import services as chat
        from chat import trades
        from chat.models import Message, Participant

        def listing(owner, title):
            return Listing.objects.get(owner=users[owner], library="SELL", title=title)

        conv1, _ = chat.start_conversation(users["noa"], listing("daniel", "Sapiens"))
        chat.post_message(conv1, users["noa"], text="Hi! Is Sapiens still available?")
        chat.post_message(conv1, users["daniel"], text="Yes, it's like new. Only read it once.")
        chat.post_message(conv1, users["noa"], text="Would you trade it for a book instead of money?")
        t1 = trades.start_trade(conv1, users["noa"])
        t1 = trades.respond(t1, users["daniel"], accept=True)
        t1 = trades.select_book(t1, users["daniel"], listing("noa", "Dune").id)

        conv2, _ = chat.start_conversation(users["daniel"], listing("maya", "Atomic Habits"))
        chat.post_message(conv2, users["daniel"], text="Hey Maya, I saw you're looking for The Two Towers.")
        chat.post_message(conv2, users["maya"], text="I am! Do you have it?")
        chat.post_message(conv2, users["daniel"], text="It's in my Lord of the Rings set. Let's see what TRADE finds.")
        t2 = trades.start_trade(conv2, users["daniel"])
        trades.respond(t2, users["maya"], accept=True)

        conv3, _ = chat.start_conversation(users["alex"], listing("maya", "Matilda"))
        chat.post_message(conv3, users["alex"], text="Matilda is on my wishlist. Can we trade?")
        trades.start_trade(conv3, users["alex"])

        conv4, _ = chat.start_conversation(users["maya"], listing("noa", "The Hobbit"))
        chat.post_message(conv4, users["maya"], text="Hi Noa, what edition is The Hobbit?")
        chat.post_message(conv4, users["noa"], text="Paperback, 2012. Here's the cover:")
        chat.post_message(conv4, users["noa"], kind=Message.Kind.IMAGE, image=make_cover(99, "#2D6CA2"))
        chat.post_message(conv4, users["maya"], text="Looks great. Could you do 30₪?")

        # spread the history over the last days, then mark each user as having read up to their own last message
        now = timezone.now()
        for days_ago, conv in [(3, conv1), (2, conv2), (1, conv3), (0, conv4)]:
            messages = list(conv.messages.order_by("id"))
            start = now - timedelta(days=days_ago, hours=2)
            for i, message in enumerate(messages):
                message.created_at = start + timedelta(minutes=7 * i)
            Message.objects.bulk_update(messages, ["created_at"])
            conv.last_message_at = messages[-1].created_at
            conv.save(update_fields=["last_message_at"])
            for part in Participant.objects.filter(conversation=conv):
                own = [m.created_at for m in messages if m.sender_id == part.user_id]
                part.last_read_at = own[-1] if own else start
                part.save(update_fields=["last_read_at"])
        return 4
