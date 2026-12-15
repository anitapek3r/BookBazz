# BookBazz 📚

A web platform for **buying, selling and trading secondhand books**.
Users keep a **Selling Library** and a **Buying Library** (wishlist), browse the **Book Market**,
chat with each other, and use the **TRADE** feature: the site matches the books one user sells
with the books the other user wants.

Also: **Explore My Stats** (genre chart + purchase/sale history), **Bazz the AI book agent** that suggests books
for sale in the Market right now, AI-written listing details after an ISBN scan, and **pickup cities** with a
"near a city" Market filter.

> 3rd-year Computer Science project.
> Full feature spec: [`docs/BookBazzInfo.txt`](docs/BookBazzInfo.txt)

**Live site:** _coming soon_

## Tech stack

| Layer | Technology |
|---|---|
| Backend / API | Python, Django, Django REST Framework |
| Images | Pillow (validation), local `media/` folder in development |
| Authentication | Email + password, hashed passwords, JWT (access + refresh tokens) |
| Database | SQLite (development), PostgreSQL (production) |
| Realtime chat | Django Channels + Daphne (WebSockets), Redis in production |
| Frontend | React 19 + Vite, React Router, Axios; fonts bundled with `@fontsource` (Lilita One, Rubik) |
| AI | Google Gemini API (free tier, optional): tool-calling book agent + listing details writer, with a built-in fallback |
| Outside APIs (free) | Open Library (ISBN lookup, descriptions, wishlist covers) + Google Books, OpenStreetMap Nominatim (city search) |

## Project structure

```
backend/    Django project (config/) and apps (users/, books/, chat/, ai/)
frontend/   React app
docs/       Spec and API docs
design/     Logo and font references
```

## Demo accounts

After `python manage.py seed_demo`, log in with any of these (password **`bookbazz-demo`**):

| Email | Has |
|---|---|
| `noa@demo.bookbazz.app` | Selling: The Hobbit, Dune, Harry Potter bundle… Wishlist: Sapiens, The Little Prince. Has a sold/bought history, so **Explore My Stats** is full |
| `daniel@demo.bookbazz.app` | Selling: Sapiens, Lord of the Rings bundle, Hebrew + Russian books… Wishlist: Dune |
| `maya@demo.bookbazz.app` | Selling: Matilda, 1984… Wishlist: The Two Towers, Gone Girl |
| `alex@demo.bookbazz.app` | Selling: Brave New World… Wishlist: Matilda |

Every demo reader has pickup cities (Haifa, Tel Aviv, Jerusalem, Kiryat Tivon, Be'er Sheva) and there are 4 demo
chats waiting at different TRADE steps — e.g. log in as **Noa** → Messages → Daniel: approve or reject the Dune trade.

Try the AI book agent: log in as **Noa** → Profile → **Explore My Stats** → press the waving mascot.

## Running locally (Windows)

Requirements: Python 3.12+, Git.

```powershell
git clone https://github.com/anitapek3r/BookBazz.git
cd BookBazz\backend
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # then put a random SECRET_KEY in .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

On macOS/Linux use `python3 -m venv venv`, `source venv/bin/activate` and `cp` instead of `copy`.

- API: http://127.0.0.1:8000/api/
- Admin panel: http://127.0.0.1:8000/admin/

Add demo readers and books (optional, recommended):
```powershell
python manage.py seed_demo          # add --reset to recreate them
```

### Frontend (second terminal)

Requirements: Node.js 20+.

```powershell
cd BookBazz\frontend
npm install
copy .env.example .env
npm run dev
```
Open **http://localhost:5173** — the backend must be running too.

To try the live chat and TRADE, open a second browser window in **private/incognito mode** and log in there as another
demo reader (e.g. Daniel in one window, Noa in the other).

### AI features (optional, free)

Everything works without this; with it, the book agent and the listing details are written by Google Gemini.

1. Go to [aistudio.google.com](https://aistudio.google.com), sign in, **Get API key → Create API key** (no credit card).
   Don't link a billing account to that project — then nothing can ever be charged; over the free limit Google
   just refuses requests and BookBazz uses its built-in fallback.
2. In `backend\.env` add `GEMINI_API_KEY=your-key` and restart the backend.

### Run the tests

```powershell
cd backend
pytest
```

## API

| Method | URL | Auth | Description |
|---|---|---|---|
| GET | `/api/health/` | – | Health check |
| POST | `/api/auth/register/` | – | `{email, display_name, password}` → user + tokens |
| POST | `/api/auth/login/` | – | `{email, password}` → `{access, refresh, user}` |
| POST | `/api/auth/refresh/` | – | `{refresh}` → new `access` token |
| GET / PATCH | `/api/auth/me/` | Bearer | Current user / change display name |
| GET | `/api/genres/` | – | List of genres |
| GET | `/api/covers/search/?title=&author=` | Bearer | Open Library covers to choose from for a wishlist book |
| GET | `/api/listings/?library=SELL\|BUY&ordering=title\|author\|-title\|-author\|newest&status=` | Bearer | My Selling or Buying library |
| POST | `/api/listings/` | Bearer | Add a book or bundle (multipart form, see below) |
| GET | `/api/listings/<id>/` | Bearer | One listing (mine, or anyone's active listing) |
| PATCH / DELETE | `/api/listings/<id>/` | Owner | Edit / delete my listing |
| POST | `/api/listings/<id>/photos/` | Owner | Add a photo (field `image`, max 10 per listing) |
| DELETE | `/api/listings/<id>/photos/<photo_id>/` | Owner | Remove a photo (min 1 must stay) |
| POST | `/api/listings/<id>/close/` | Owner | `{final_price}` → marks **Sold** (Selling) or **Bought** (Buying) |
| POST | `/api/listings/<id>/reopen/` | Owner | Undo Sold/Bought (deal fell through) |
| GET | `/api/profile/stats/` | Bearer | Money earned/spent, books sold/bought, top genre |
| GET | `/api/profile/insights/` | Bearer | Explore My Stats: the stats + `genres_bought` |
| GET | `/api/listings/?status=SOLD\|BOUGHT&ordering=closed&page_size=10` | Bearer | My sold / bought history, newest first (`page_size` up to 30) |
| GET / POST | `/api/profile/cities/` | Bearer | My pickup cities (max 5) / add one `{name, full_name, latitude, longitude}` |
| DELETE | `/api/profile/cities/<id>/` | Bearer | Remove a pickup city |
| GET | `/api/places/search/?q=haifa` | Bearer | Find a city on [OpenStreetMap](https://www.openstreetmap.org) (Nominatim) |
| POST | `/api/agent/suggest/` | Bearer | AI book agent: `{mode: like\|new\|random, language: EN\|HE\|RU\|OTHER\|ANY, genre?: id (random only), exclude?: [ids]}` → up to 3 Market books + reasons |
| GET | `/api/users/<id>/` | Bearer | Someone's public profile (name, join date, counts — no email) |
| GET | `/api/users/<id>/listings/?library=SELL\|BUY&ordering=title` | Bearer | Their active Selling library / wishlist |
| GET | `/api/market/` | Bearer | Book Market: all active listings for sale, 30 per page (see below) |
| GET | `/api/isbn/<isbn>/` | Bearer | Look up a scanned ISBN on [Open Library](https://openlibrary.org), [Google Books](https://books.google.com) as backup → title, author, suggested genres, cover |
| GET | `/api/isbn/<isbn>/details/` | Bearer | A short "Details" text from the book's description (Gemini, or the description itself) |
| GET | `/api/conversations/` | Bearer | My chats (newest first) with last message + unread count |
| POST | `/api/conversations/` | Bearer | `{listing_id}` → message the seller (reuses the chat if it exists) |
| GET | `/api/conversations/<id>/` | Participant | One chat |
| DELETE | `/api/conversations/<id>/` | Participant | Delete the chat **for me only** |
| GET | `/api/conversations/<id>/messages/?before=<msg_id>` | Participant | 50 messages at a time, oldest first; marks the chat as read |
| POST | `/api/conversations/<id>/messages/` | Participant | `text` and/or `image` (multipart) |
| POST | `/api/conversations/<id>/read/` | Participant | Mark as read |
| POST | `/api/conversations/<id>/trade/` | Participant | Press **TRADE** (buyer or seller) |
| GET | `/api/trades/?open=true` | Bearer | My trades |
| POST | `/api/trades/<id>/respond/` | Asked user | `{accept: true\|false}` — Yes / No |
| POST | `/api/trades/<id>/select/` | Seller | `{listing_id}` — pick one of the matched books |
| POST | `/api/trades/<id>/confirm/` | Buyer | `{approve: true\|false}` |
| POST | `/api/trades/<id>/cancel/` | Participant | Withdraw an open trade |
| WS | `/ws/chat/?token=<access>` | JWT | Live events: `{"type": "message", ...}` and `{"type": "trade", ...}` |

**Add a listing** — `multipart/form-data` fields:
`library` (SELL/BUY), `title`, `author`, `condition` (NEW, LIKE_NEW, VERY_GOOD, GOOD, ACCEPTABLE),
`language` (EN, HE, RU, OTHER), `genres` (genre id, repeat for several), `price`,
`uploaded_photos` (1–10 image files), optional `details`, `isbn`.
**Wishlist books** need only `library=BUY`, `title`, `author`, `language`, `genres`, plus a `cover_url` chosen from
`GET /api/covers/search/?title=&author=` ([Open Library Covers API](https://openlibrary.org/dev/docs/api/covers))
or an uploaded photo; without either, the best Open Library match is used.
For a bundle: `is_bundle=true`, `title` = series name, and
`bundle_items` = JSON list such as `[{"title": "Book 1", "author": "..."}, {"title": "Book 2"}]` (at least 2).

Send the access token as a header: `Authorization: Bearer <access>`.
In development (`DEBUG=True`) you can also log in at `/admin/` and browse the API pages in the browser.

**Book Market** query parameters (combine freely; repeat a parameter for several values):

| Parameter | Example | Meaning |
|---|---|---|
| `search` | `search=two towers` | Title, series name or author — also matches books **inside bundles** |
| `language` | `language=HE&language=RU` | EN, HE, RU, OTHER |
| `genre` | `genre=7` | Genre id from `/api/genres/` |
| `condition` | `condition=NEW` | NEW, LIKE_NEW, VERY_GOOD, GOOD, ACCEPTABLE |
| `is_bundle` | `is_bundle=true` | Only bundles (`true`) or only single books (`false`) |
| `min_price`, `max_price` | `max_price=50` | Price range |
| `near_lat`, `near_lon`, `radius_km` | `near_lat=32.79&near_lon=34.99&radius_km=25` | Only sellers with a pickup city within that distance (1–200 km, default 25) |
| `ordering` | `ordering=price` | `price` (low→high), `-price` (high→low), `newest` (default) |
| `page` | `page=2` | 30 listings per page |

## The TRADE workflow

```
 Ben (buyer) or Sara (seller) presses TRADE in their chat about Sara's book
        │
        ▼
 PENDING ── the other one says No ──► DECLINED   ("Sara declined the trade request.")
        │ Yes
        ▼
 Match: Ben's books FOR SALE  ∩  Sara's WISHLIST   (same title, case/spaces ignored)
        │   • a book on Sara's wishlist found INSIDE one of Ben's bundles also matches:
        │     "match found in a bundle" — the whole bundle is offered (bundles can't be split)
        │ no matches ──► CANCELLED ("No matching books found…")
        ▼
 MATCHING ── Sara picks one of the matched books
        ▼
 AWAITING_BUYER ── Ben rejects ──► REJECTED
        │ Ben approves
        ▼
 CONFIRMED  ("Trade agreed! Sara gives “Dune” and Ben gives “The Hobbit”.")
```
Every step posts a message in the chat and is pushed live to both users. Either side can cancel an open trade.
Only one open trade per chat. Books are **not** marked sold automatically — each user does that in their profile.

## Bazz, the AI book agent

On **Explore My Stats**, press the waving mascot (*Ask Bazz for help*) next to the genre chart. Bazz asks what you want (*something I'll like*, *try a new genre* or *random books*: pick a genre or any genre, then 3 random Market books, no AI needed)
and in which language, then:

```
 your taste profile (wishlist titles/authors, genres you buy — no name or email)
        │
        ▼
 Gemini (free tier) ── calls the tool ──► search_market(text?, genre?)   runs a real Market search:
        │  ◄── listings for sale ───────    only your chosen language, never your own books
        │   (up to 4 searches)
        ▼
 recommend(message, picks[listing_id, reason])
        │
        ▼
 server check: every pick must have come from search_market, still be for sale, match the language,
 and (new genre) bring a genre you haven't read — anything else is dropped. The AI can't invent a book.
        │
        ▼
 up to 3 book cards with a reason each  ("Show me more" skips the ones already shown)
```
No key, quota used up, or no usable picks → the **built-in matcher** answers instead (wishlist titles, books inside
bundles, favorite genres and authors). The chat says which one picked the books. All of it is tested with a fake
Gemini (`backend/ai/tests/`), including "AI invented a book" and "free quota used up".
