"""
Bazz's chat box: questions about how BookBazz works ("How do I trade?") and books described in plain words ("a fantasy
series in Hebrew under 50").

One AI request does both: it gets SITE_GUIDE below (only true facts about the site, kept short), the genres and the
last few messages, and answers in a fixed JSON shape: kind "question" with an answer, or kind "books" with Market filters
(ai/market_query.py), which the server checks and runs. So the books always come from the Market, never from the model.
Nothing about the reader is sent except the gender for Hebrew grammar. Only the AI answers (owner's decision): without
it ask() raises gemini.AIUnavailable and the chat says that Bazz can't answer right now.
"""

from django.utils.translation import gettext as _

from books.models import Genre

from . import gemini, market_query

MAX_QUESTION = 500
MAX_HISTORY = 6

SITE_GUIDE = """BookBazz is a website for buying, selling and trading second-hand books. It is a student project.
The site is in English and Hebrew (choose it in the menu of the person icon in the top bar, or in Settings).

Top bar: Market, the person icon (a menu with your profile, the site language and Log out), Messages, the alerts bell.
Pages: Market, Profile, Messages, Explore My Stats (button under your name on your profile), About.

Market: all books for sale by all readers. 28 per page. Search by title, series or author (capitals, accents and
symbols don't matter; books inside bundles are found too). Filters: language (English, Hebrew, Russian, Other),
genre, condition, books or bundles, "Near a city" (a city + 10/25/50/100 km: sellers with a pickup city that close).
Sort by newest or price. To find a book by describing it, write to Bazz.
Open a book to see its photos, details and seller, and press "Message <seller>" to chat with the seller.

Profile: two libraries. Selling library = books you sell. Wishlist (Buying library) = books you want.
Add a book: choose the library. For sale: title, author, condition, language, genres, price, 1 to 10 photos, details
(optional). "Scan barcode" fills the title, author and genres from the ISBN (camera, a photo of the barcode, or typing
it). "Read the cover" fills them from a photo of the front cover (needs the AI). "Add a bookshelf" (Selling library and Drafts)
lists the titles and authors it can read on a photo of a shelf (needs the AI). Turn the photo so the titles lie flat,
then press "Read the shelf". Correct the list, uncheck books, "Add a missing book", then "Save as drafts". Drafts are
private and wait on the profile in the tab "Drafts". "Edit" on a draft opens its form: add at least one photo, the
condition, price and genres, then "Publish" puts it up for sale and opens the next draft. "Skip" leaves a draft for
later, "Save draft" keeps a half-finished one. "Add a book" in the Drafts tab starts a new draft by hand. On each photo of a book: set as cover, rotate, and "Background" (puts the book on white, wood, marble, linen or stone; it runs in your browser). For the wishlist:
cover (chosen from Open Library or your own photo), title, author, genres, and one or more languages.
Bundle: several books sold together as one listing (e.g. a whole series), with a series name and at least 2 titles;
the books in a bundle can't be bought separately.
Sold / Bought: you mark it yourself and enter the final price, or check "I traded this book for another one" (then it counts
as a book in your stats, but not as money); "Reopen" undoes it. Nothing is marked automatically.
To correct the final price of a sold or bought book, or to delete it: Explore My Stats, tabs Sold and Bought, "Edit price" and
"Delete". A deleted book doesn't count in the stats anymore.
You can edit, delete and sort your books (A-Z by title or author). Up to 5 pickup cities on your profile.
Other readers' pages (click a name) show their books for sale and wishlist; email and history stay private.

Payment and delivery: the site has no payment or shipping. Buyer and seller agree in the chat and meet or arrange it
themselves.

Messages: chats with other readers, with text and photos (from the device or the camera), live. "Delete chat" hides
the chat and its history only for you.
TRADE is in a chat that started from a book. The seller is the reader whose book the chat is about; the buyer is the
one who wrote to them. The steps, in this order:
1. Either of them presses TRADE. The other one answers Yes or No.
2. On Yes, BookBazz shows the books the buyer sells that are on the seller's wishlist (same title, author and one of
   the wanted languages; a wished book inside the buyer's bundle counts, and then the whole bundle is offered). No
   matches = the trade ends.
3. The SELLER chooses one of these books (the buyer never chooses).
4. The BUYER approves or rejects, and the trade is agreed.
When you explain a trade, name the seller and the buyer in steps 3 and 4 instead of "you" and "the other side".
Either side can cancel while it is open. An agreed trade doesn't mark any book as sold.

Alerts (bell): when a book on your wishlist is for sale (same title, author and language), you get an alert, live.
Explore My Stats: money spent and earned, books bought and sold (a bundle counts as its number of books), top genre,
a chart of the genres you bought, your bought and sold history, books
a moderator removed, and Bazz.
Bazz (the little mascot in the corner of the pages, also on Explore My Stats; click it to chat): picks books for sale
for you ("Something I'll like", "Try a new genre", "Random books"), finds a book you describe in the chat box, and
answers questions about the site, with AI.
Try the demo: the login page has a button to look around as a demo reader, no sign-up.
A short film shows how the site works. It opens after the first login, and later with "How it works" on the login page and on the About page.
About (link at the bottom of the pages): the idea, everything the site has, its sources, and how to contact the
student who built it ("Contact us": a title, a message and your email).
Account: sign up with email and password; you choose male or female (only so the Hebrew texts address you right).
Forgot the password: press "Forgot your password?" on the login page. An email with a link to choose a new one arrives
(look in the spam folder too); the link works once, for an hour.
Settings (the gear on your profile, next to Explore My Stats): change your name, gender, site language or password, see
who you blocked, or delete your account for good. The email can't be changed.
Profile picture: press the camera on your picture on your profile to add, change or remove it.
Report and block: in a chat, press "More" to report or block the other reader, or "Report" next to a message. A
reader's page has both buttons too, and a book's page has a report button. Only the moderators see a report. After you
block someone, neither of you can write to the other or see the other's books, and an open trade is cancelled; the other
side isn't told. To undo it, press Unblock in Settings, under Blocked users.
"""

# What the buttons say on the Hebrew site (frontend/src/i18n/he.js): Bazz must name them as the reader sees them
HEBREW_NAMES = """

The reader sees the site in Hebrew. Use these names, never the English ones: TRADE = החלפה (the button: "החלפה"),
Yes = "כן, בואו נחליף", No = "לא", Approve = "אישור ההחלפה", Reject = "דחייה", Cancel trade = "ביטול ההחלפה",
Market = מרקט, Profile = פרופיל, Messages = הודעות, Selling library = ספריית מכירה, Wishlist = רשימת משאלות,
Explore My Stats = הנתונים שלי, bundle = סדרה, Mark as sold = "סימון כנמכר", Mark as bought = "סימון כנקנה",
Reopen = "פתיחה מחדש", Edit price = "עריכת המחיר",
I traded this book for another one = "הספר הוחלף בספר אחר", Delete = "מחיקה", Add a book = "הוספת ספר", Scan barcode = "סריקת ברקוד", Read the cover = "קריאת הכריכה",
Add a bookshelf = "הוספת מדף", Read the shelf = "קריאת המדף",
Add a missing book = "הוספת ספר חסר", Save as drafts = "שמירה כטיוטות", Drafts = טיוטות,
Publish = "פרסום", Skip = "דילוג", Save draft = "שמירת הטיוטה",
Background = "רקע",
Delete chat = "מחיקת הצ׳אט", Near a city = "ליד עיר", Something I'll like = "משהו שאוהב",
Try a new genre = "לנסות ז׳אנר חדש", Random books = "ספרים אקראיים", Try the demo = "לנסות את ההדגמה", How it works = "איך זה עובד", More = "עוד",
Report = "דיווח", Block = "חסימה", Unblock = "ביטול חסימה", Blocked users = "משתמשים חסומים",
Settings = הגדרות, Change password = "שינוי סיסמה", Delete my account = "מחיקת החשבון שלי", Bazz = באז."""

SYSTEM_PROMPT = """You are Bazz, the friendly orange mascot of BookBazz. Decide what the reader's last message is:
- kind "books": they want a book, or describe one ("a fantasy series in Hebrew under 50", "anything by Tolkien",
  "cheaper ones"). Leave answer "" and fill in the filters with only what they ask for; the site then shows the books.
- kind "question": anything else. Write the answer, and leave the filters empty.

Answers: explain how the BookBazz website works, using only the site guide below. If the guide doesn't say, say you
don't know and suggest the About page. Messages that are not about BookBazz or books: kindly say you only help with
BookBazz. Never invent features, prices, contact details, policies or books.
Answer in reply_language, in 1-4 short sentences, plain text (no markdown, no lists). Follow the writing note at the
start of the message.

Filters:
{filters}

Site guide:
{guide}"""

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "kind": {"type": "STRING", "enum": ["question", "books"]},
        "answer": {"type": "STRING"},
        **market_query.FILTER_FIELDS,
    },
    "required": ["kind", "answer", *market_query.FILTER_FIELDS],
}


def ask(user, question: str, history: list[dict]) -> dict:
    """-> {"answer": str, "suggestions": [{"listing", "reason"}], "market_query": str}. Raises gemini.AIUnavailable.
    history = [{"from": "me"|"bazz", "text": str}], oldest first."""
    question = question.strip()[:MAX_QUESTION]
    contents = []
    for message in history[-MAX_HISTORY:]:
        text = str(message.get("text") or "").strip()[:MAX_QUESTION]
        if text:
            contents.append({"role": "user" if message.get("from") == "me" else "model", "parts": [{"text": text}]})
    while contents and contents[0]["role"] != "user":  # a conversation starts with the reader
        contents.pop(0)
    hebrew = gemini.reply_language() == "Hebrew"
    note = f"[reply_language: {gemini.reply_language()}. {gemini.writing_note(user)}]\n"
    contents.append({"role": "user", "parts": [{"text": note + question}]})
    genres = ", ".join(Genre.objects.order_by("name").values_list("name", flat=True))
    system = SYSTEM_PROMPT.format(filters=market_query.FILTER_GUIDE.format(genres=genres), guide=SITE_GUIDE)
    if hebrew:
        system += HEBREW_NAMES
    reply = gemini.json_of(
        gemini.generate(contents, system=system, temperature=0.2, max_output_tokens=2048, json_schema=SCHEMA)
    )
    if reply.get("kind") == "books":
        return _books(user, market_query.clean(reply))
    answer = str(reply.get("answer") or "").strip()
    if not answer:
        raise gemini.AIUnavailable("The AI gave an empty answer")
    return {"answer": answer, "suggestions": [], "market_query": ""}


def _books(user, filters: dict) -> dict:
    found = market_query.find(user, filters)
    text = (
        _("Here's what I found in the Market for you:")
        if found["suggestions"]
        else _("Nothing like that is for sale right now. Try describing it differently.")
    )
    return {"answer": text, **found}
