"""
python manage.py seed_demo           add demo readers, books, bundles, wishlists, chats and trades (safe to run twice)
python manage.py seed_demo --reset   delete the demo readers (and everything they own) first

All demo accounts use the password in DEMO_PASSWORD. The books for sale are real ones with real photos
(books/demo_books.py + books/demo_photos/); wishlist and history books show their Open Library cover.
"""

from datetime import timedelta
from decimal import Decimal
from functools import partial

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from books import alerts, covers
from books.demo_books import BOOKS_FOR_SALE, PHOTOS_DIR
from books.models import BundleItem, Genre, Listing, ListingPhoto, WishlistAlert, WishTranslation
from safety.models import Block
from users.models import DEMO_DOMAIN, PickupCity
from users.pictures import remove_picture

DEMO_PASSWORD = "bookbazz-demo"
SAMPLE_CHATS = 4  # what seed_chats makes

READERS = [
    ("noa", "Noa", "F"),
    ("daniel", "Daniel", "M"),
    ("maya", "Maya", "F"),
    ("alex", "Alex", "M"),
    ("tamar", "Tamar", "F"),
    ("yoav", "Yoav", "M"),
    ("shira", "Shira", "F"),
    ("omer", "Omer", "M"),
]

# What the first version of the demo wrote on its books with drawn covers: a site that still has them is rebuilt once.
OLD_DEMO_DETAILS = "Demo listing — generated cover."

# (owner, title, author, genres, the same book in another language: (language, title, author))
WISHES = [
    ("noa", "The Song of Achilles", "Madeline Miller", ["Fantasy", "Historical Fiction"], None),
    ("noa", "The Housemaid", "Freida McFadden", ["Mystery & Thriller"], None),
    ("noa", "The Little Prince", "Antoine de Saint-Exupéry", ["Children's", "Classics"], None),
    (
        "daniel",
        "Sapiens",
        "Yuval Noah Harari",
        ["History", "Non-fiction"],
        ("HE", "קיצור תולדות האנושות", "יובל נח הררי"),
    ),
    ("maya", "Crown of Midnight", "Sarah J. Maas", ["Fantasy", "Young Adult"], None),
    ("maya", "Circe", "Madeline Miller", ["Fantasy"], None),
    ("alex", "Pride and Prejudice", "Jane Austen", ["Classics", "Romance"], None),
    ("tamar", "Bride", "Ali Hazelwood", ["Romance", "Fantasy"], None),
    ("yoav", "The Odyssey", "Homer", ["Classics", "Poetry"], None),
    ("shira", "Throne of Glass", "Sarah J. Maas", ["Fantasy", "Young Adult"], None),
    ("omer", "The Queen of Nothing", "Holly Black", ["Fantasy", "Young Adult"], None),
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

# Wishlist and history books: their covers come from the Open Library Covers API, like a real user's wishlist.
# (A real save looks up the cover id with books/covers.py; the seed links covers by ISBN so it works offline.)
ISBN = {
    "The Song of Achilles": "9781408821985",
    "The Housemaid": "9781538742570",
    "The Little Prince": "9780156012195",
    "Sapiens": "9780062316097",
    "Crown of Midnight": "9781619630642",
    "Circe": "9780316556347",
    "Pride and Prejudice": "9780141439518",
    "Bride": "9780593550403",
    "The Odyssey": "9780140268867",
    "Throne of Glass": "9781619630345",
    "The Queen of Nothing": "9780316310420",
    "The Name of the Rose": "9780156001311",
    "Mistborn": "9780765311788",
    "Educated": "9780399590504",
    "The Night Circus": "9780307744432",
    "Sapiens: A Graphic History": "9780063051331",
    "Twilight": "9780316015844",
    "The Da Vinci Code": "9780307474278",
    "Percy Jackson": "9780786838653",
}
OPEN_LIBRARY_COVER = "https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false"


def library_cover(title: str) -> dict:
    isbn = ISBN.get(title, "")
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
    "tamar": [("Ramat Gan", "Ramat Gan, Tel Aviv District, Israel", 32.0684, 34.8248)],
    "yoav": [("Jerusalem", "Jerusalem, Jerusalem District, Israel", 31.7683, 35.2137)],
    "shira": [("Rishon LeZion", "Rishon LeZion, Central District, Israel", 31.9730, 34.7925)],
    "omer": [("Netanya", "Netanya, Central District, Israel", 32.3215, 34.8532)],
}


def demo_photo(name: str) -> ContentFile:
    return ContentFile((PHOTOS_DIR / name).read_bytes(), name=name)


def newest_last(books: list[dict]) -> list[dict]:
    """Everyone's 1st book, then everyone's 2nd… backwards, so the Market's first page shows a mix of sellers."""
    seen, order = {}, []
    for i, book in enumerate(books):
        seen[book["owner"]] = seen.get(book["owner"], 0) + 1
        order.append((seen[book["owner"]], i, book))
    return [book for _round, _i, book in sorted(order, key=lambda row: row[:2], reverse=True)]


class Command(BaseCommand):
    help = "Create demo readers, books, bundles, wishlists, chats and trades."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing demo readers first.")

    @transaction.atomic
    def handle(self, *args, reset=False, **options):
        User = get_user_model()
        demo_users = User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}")
        outdated = Listing.objects.filter(owner__in=demo_users, details=OLD_DEMO_DETAILS).exists()
        if reset or outdated:
            count = demo_users.count()
            demo_users.delete()
            self.stdout.write(f"Deleted {count} demo readers.")
        elif demo_users.exists():
            # everyone shares the demo reader: a block made while trying it out must not hide books from the next visitor
            Block.objects.filter(blocker__in=demo_users).delete()
            Listing.objects.filter(owner__in=demo_users, status=Listing.Status.DRAFT).delete()  # visitors' drafts
            for reader in demo_users.exclude(picture=""):  # a picture a visitor put on the shared account
                remove_picture(reader)
            self.refresh_chats(demo_users)
            # demo readers created before genders existed (2026-12-16) get theirs, so Hebrew addresses them right
            for key, _name, gender in READERS:
                demo_users.filter(email=f"{key}@{DEMO_DOMAIN}", gender="").update(gender=gender)
            # sites created before wishlist alerts existed (2026-12-17): alerts for the books already listed
            if not WishlistAlert.objects.exists():
                self.stdout.write(f"Created {alerts.rebuild_all()} wishlist alerts.")
            self.stdout.write("Demo data already exists (use --reset to recreate it).")
            self.warm_covers()
            return

        users = {}
        for key, name, gender in READERS:
            users[key] = User.objects.create_user(
                email=f"{key}@{DEMO_DOMAIN}", password=DEMO_PASSWORD, display_name=name, gender=gender
            )

        genres = {g.name: g for g in Genre.objects.all()}
        for book in newest_last(BOOKS_FOR_SALE):
            items = book.get("bundle", [])
            listing = Listing.objects.create(
                owner=users[book["owner"]],
                library="SELL",
                is_bundle=bool(items),
                price=Decimal(book["price"]),
                **{key: book[key] for key in ("title", "author", "language", "condition", "details")},
            )
            listing.genres.set([genres[name] for name in book["genres"]])
            for i, name in enumerate(book["photos"]):
                ListingPhoto.objects.create(listing=listing, image=demo_photo(name), position=i)
            for i, item in enumerate(items):
                BundleItem.objects.create(listing=listing, title=item, author=book["author"], position=i)

        for owner, title, author, genre_names, other in WISHES:
            wish = Listing.objects.create(
                owner=users[owner], library="BUY", title=title, author=author, language="EN", **library_cover(title)
            )
            wish.genres.set([genres[name] for name in genre_names])
            if other:
                language, other_title, other_author = other
                WishTranslation.objects.create(listing=wish, language=language, title=other_title, author=other_author)

        for key, cities in CITIES.items():
            for name, full_name, lat, lon in cities:
                PickupCity.objects.create(user=users[key], name=name, full_name=full_name, latitude=lat, longitude=lon)

        now = timezone.now()
        for library, title, author, genre_names, price, months_ago, items in HISTORY:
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
                **library_cover(title),
            )
            listing.genres.set([genres[g] for g in genre_names if g in genres])
            for i, item in enumerate(items or []):
                BundleItem.objects.create(listing=listing, title=item, author=author, position=i)

        chats = self.seed_chats(users)
        alert_count = alerts.rebuild_all()  # e.g. Noa's wishlist books that others sell

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(READERS)} demo readers, {len(BOOKS_FOR_SALE)} books for sale, {len(WISHES)} wishes, {len(HISTORY)} sold/bought books"
                f", {chats} chats and {alert_count} wishlist alerts. "
                f"Log in as e.g. noa@{DEMO_DOMAIN} / {DEMO_PASSWORD}"
            )
        )
        self.warm_covers()

    def refresh_chats(self, demo_users) -> None:
        """
        Visitors share the demo readers, so once their chats with each other were used (something was written, a trade
        went on, a chat was deleted) they are deleted and made again. A chat with a real person is never touched.
        """
        from chat.models import Conversation, Message, Participant
        from chat.services import ChatError
        from chat.trades import TradeError

        with_real_people = Participant.objects.exclude(user__in=demo_users).values("conversation")
        chats = Conversation.objects.filter(
            pk__in=Participant.objects.filter(user__in=demo_users).values("conversation")
        ).exclude(pk__in=with_real_people)
        # the sample messages are dated before the moment their chat was made (seed_chats)
        used = (
            chats.count() != SAMPLE_CHATS
            or Message.objects.filter(conversation__in=chats, created_at__gt=F("conversation__created_at")).exists()
            or Participant.objects.filter(conversation__in=chats, cleared_at__isnull=False).exists()
        )
        if not used:
            return
        photos = [m.image for m in Message.objects.filter(conversation__in=chats).exclude(image="")]
        users = {user.email.split("@")[0]: user for user in demo_users}
        try:
            with transaction.atomic():
                chats.delete()
                self.seed_chats(users)
        except (KeyError, Listing.DoesNotExist, Listing.MultipleObjectsReturned, ChatError, TradeError) as e:
            # a visitor sold or deleted a book the sample chats are about: the site must start anyway
            self.stdout.write(f"The demo chats stay as they are: {e!r}")
            return
        for photo in photos:
            transaction.on_commit(partial(photo.storage.delete, photo.name), robust=True)
        self.stdout.write("Made the demo chats again.")

    def warm_covers(self) -> None:
        """Live site: let Cloudinary copy every Open Library cover now (books/covers.py), so no visitor waits ~3 s.
        Runs on each start; covers it already has come back in a moment. Does nothing without Cloudinary."""
        urls = Listing.objects.exclude(cover_url="").values_list("cover_url", flat=True)
        covers.warm(list(urls), wait=True)

    def seed_chats(self, users) -> int:
        """
        Demo chats, each stopped at a different TRADE step so a visitor can carry it on:
          1. Noa -> Daniel (A Little Life): Daniel chose קיצור תולדות האנושות -> Noa must Approve / Reject
          2. Daniel -> Maya (Rock Paper Scissors): match found inside a bundle  -> Maya must choose
          3. Alex -> Maya (Pride and Prejudice): trade requested                -> Maya must answer Yes / No
          4. Maya -> Noa (אשתו של הנוסע בזמן): plain chat with a photo, unread for Noa
        Everything goes through the same services the API uses, then timestamps are spread over the last days.
        """
        from chat import services as chat
        from chat import trades
        from chat.models import Message, Participant

        def listing(owner, title):
            return Listing.objects.get(owner=users[owner], library="SELL", title=title)

        conv1, _ = chat.start_conversation(users["noa"], listing("daniel", "A Little Life"))
        chat.post_message(conv1, users["noa"], text="Hi! Is A Little Life still available?")
        chat.post_message(conv1, users["daniel"], text="Yes. There are light marks on the cover, the pages are clean.")
        chat.post_message(conv1, users["noa"], text="Would you trade it for a book instead of money?")
        t1 = trades.start_trade(conv1, users["noa"])
        t1 = trades.respond(t1, users["daniel"], accept=True)
        t1 = trades.select_book(t1, users["daniel"], listing("noa", "קיצור תולדות האנושות").id)

        conv2, _ = chat.start_conversation(users["daniel"], listing("maya", "Rock Paper Scissors"))
        chat.post_message(conv2, users["daniel"], text="Hey Maya, I saw you're looking for Crown of Midnight.")
        chat.post_message(conv2, users["maya"], text="I am! Do you have it?")
        chat.post_message(conv2, users["daniel"], text="It's in my Throne of Glass box. Let's see what TRADE finds.")
        t2 = trades.start_trade(conv2, users["daniel"])
        trades.respond(t2, users["maya"], accept=True)

        conv3, _ = chat.start_conversation(users["alex"], listing("maya", "Pride and Prejudice"))
        chat.post_message(conv3, users["alex"], text="Pride and Prejudice is on my wishlist. Can we trade?")
        trades.start_trade(conv3, users["alex"])

        conv4, _ = chat.start_conversation(users["maya"], listing("noa", "אשתו של הנוסע בזמן"))
        chat.post_message(conv4, users["maya"], text="Hi Noa, can you send me a photo of the spine?")
        chat.post_message(conv4, users["noa"], text="Sure, here it is:")
        chat.post_message(conv4, users["noa"], kind=Message.Kind.IMAGE, image=demo_photo("person1_book4_2.jpg"))
        chat.post_message(conv4, users["maya"], text="Thanks. Could you do 15₪?")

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
        return SAMPLE_CHATS
