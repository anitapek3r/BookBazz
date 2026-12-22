# BookBazz 📚

[![CI](https://github.com/anitapek3r/BookBazz/actions/workflows/ci.yml/badge.svg)](https://github.com/anitapek3r/BookBazz/actions/workflows/ci.yml)

A web platform for **buying, selling and trading secondhand books**.
Users keep a **Selling Library** and a **Buying Library** (wishlist), browse the **Book Market**,
chat with each other, and use the **TRADE** feature: the site matches the books one user sells
with the books the other user wants.

Also: **Explore My Stats** (genre chart + purchase/sale history), **Bazz the AI book agent** that suggests books
for sale in the Market right now and answers questions about the site, **read a cover photo** to fill in a
book, a chat that finds books **described in plain words**, and **pickup cities** with a
"near a city" Market filter.

> 3rd-year Computer Science project.
> Full feature spec: [`docs/BookBazzInfo.txt`](docs/BookBazzInfo.txt)

**Live site:** **https://bookbazz.onrender.com** — press **Try the demo** on the login page (no sign-up), or log in
with a demo account below (password `bookbazz-demo`). The free server sleeps when nobody uses it, so the first visit
can take about a minute to wake it up (the site says so while it waits).
API: https://bookbazz-api.onrender.com/api/health/

## Features

- **Libraries** — a Selling Library (photos, condition, price, optional details) and a wishlist (title, author,
  genres, language + a cover you pick from Open Library). Sort A–Z by title or author, mark books **Sold** / **Bought**
  with the final price, undo it.
- **ISBN scanner** — scan a barcode with the camera (or upload a photo / type the number) to fill in the book.
- **Bundles** — a whole series as one listing; search and TRADE also find the books inside it.
- **Book Market** — every book for sale, 28 per page; search by title, series or author (capitals, accents and
  symbols don't matter: "JRR tolkien" finds "J.R.R. Tolkien"); filter by language, genre,
  condition, bundles, price and **near a city**; sort by price.
- **Wishlist alerts** — a bell in the top bar tells you, live, when someone lists a book from your wishlist (also a
  book inside a bundle); adding a wish also finds books already for sale. Delete one alert or clear them all.
- **Messages** — live chat with photos (camera on phones) and the **TRADE** workflow (below).
- **Explore My Stats** — money earned/spent, books sold/bought, favorite genre, genre chart, history.
- **Bazz, the book agent** — a little mascot in the corner of the pages that opens a chat: recommends books for sale
  right now, finds a book you describe in your own words, answers questions about the site (AI), or picks 3 random books.
- **Read the cover** — a photo of the front cover fills in the title, author, language and genres (AI).
- **English or Hebrew** — one button in the top bar switches the whole site, right-to-left layout included; error
  messages, Bazz's answers and trade notes follow (each person in a chat sees them in their own language).
  Sign-up asks male / female, so Hebrew addresses each person correctly ("את מוכרת" / "אתה מוכר", "Noa דחתה")
  instead of "את/ה".
- **Accounts** — confirm your email, reset a forgotten password by email, change email or password, log out on all
  devices, download your data, delete your account. Wrong passwords are limited.
- **Safety** — block a user; report a book, a message or a user; moderators handle reports in `/admin/` (remove a
  book, suspend an account). Uploaded photos are re-encoded, so the place where they were taken is not kept.
- Public profiles with pickup cities; Hebrew and Russian titles shown right-to-left / in their own script.

## Tech stack

| Layer | Technology |
|---|---|
| Backend / API | Python, Django, Django REST Framework |
| Images | Pillow (validation); local `media/` folder in development, Cloudinary in production |
| Authentication | Email + password, hashed passwords, JWT (access + refresh tokens) |
| Database | SQLite (development), PostgreSQL on Neon (production) |
| Realtime chat | Django Channels + Daphne (WebSockets), Redis in production |
| Hosting | Render (free): API web service, static React site, Key Value (Redis) — see [`render.yaml`](render.yaml) |
| Frontend | React 19 + Vite, React Router, Axios; fonts bundled with `@fontsource` (Lilita One, Rubik) |
| AI | OpenRouter (any cheap model with tools, images and JSON answers) or Google Gemini's free tier: tool-calling book agent, chat, cover reading |
| Outside APIs (free) | Open Library (ISBN lookup, descriptions, wishlist covers) + Google Books, OpenStreetMap Nominatim (city search) |

## Project structure

```
backend/    Django project (config/) and apps (users/, books/, chat/, ai/)
frontend/   React app
docs/       Spec (BookBazzInfo.txt) and API reference (api.md)
.github/    CI workflow (tests + lint on every push)
design/     Logo and font references
```

## Demo accounts

After `python manage.py seed_demo`, log in with any of these (password **`bookbazz-demo`**):

| Email | Has |
|---|---|
| `noa@demo.bookbazz.app` | Selling: Hebrew books. Wishlist: The Song of Achilles, The Housemaid, The Little Prince. Has a sold/bought history, so **Explore My Stats** is full |
| `daniel@demo.bookbazz.app` | Selling: Throne of Glass and Nikki Heat bundles, A Little Life… Wishlist: Sapiens (English or Hebrew) |
| `maya@demo.bookbazz.app` | Selling: Pride and Prejudice, Outlander… Wishlist: Crown of Midnight, Circe |
| `alex@demo.bookbazz.app` | Selling: The Song of Achilles, The Odyssey… Wishlist: Pride and Prejudice |

There are 4 more readers with books (`tamar`, `yoav`, `shira`, `omer`): 62 real books for sale, with real photos.
Every demo reader has pickup cities (Haifa, Tel Aviv, Jerusalem, Be'er Sheva…) and there are 4 demo
chats waiting at different TRADE steps — e.g. log in as **Noa** → Messages → Daniel: approve or reject the trade.

Try the AI book agent: log in as **Noa** → Profile → **Explore My Stats** → press the waving mascot.

## Running locally (Windows)

Requirements: Python 3.12+, Node.js 22+, Git.

```powershell
git clone https://github.com/anitapek3r/BookBazz.git
cd BookBazz\backend
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements-dev.txt   # the app + tests + lint tools (the server only needs requirements.txt)
copy .env.example .env                # then put a random SECRET_KEY in .env
python manage.py migrate
python manage.py seed_demo            # demo readers and books (optional, recommended)
python manage.py runserver
```

On macOS/Linux use `python3 -m venv venv`, `source venv/bin/activate` and `cp` instead of `copy`.

- API: http://127.0.0.1:8000/api/
- Admin panel: http://127.0.0.1:8000/admin/

`python manage.py seed_demo --reset` recreates the demo data; `python manage.py createsuperuser` makes an admin login.

### Frontend (second terminal)

```powershell
cd BookBazz\frontend
npm install
copy .env.example .env
npm run dev
```
Open **http://localhost:5173** — the backend must be running too.

To try the live chat and TRADE, open a second browser window in **private/incognito mode** and log in there as another
demo reader (e.g. Daniel in one window, Noa in the other).

### AI features (optional)

Bazz (the chat in the corner, book picks) and "Read the cover" need an AI key. Without one, everything else works and
Bazz says he can't answer right now. Use one of these in `backend\.env`, then restart the backend:

- **OpenRouter** (paid from prepaid credits, a fraction of a cent per answer): sign up at
  [openrouter.ai](https://openrouter.ai), buy credits, create a key with a credit limit →
  `OPENROUTER_API_KEY=your-key`. Another model: `OPENROUTER_MODEL=...`
- **Google Gemini's free tier**: [aistudio.google.com](https://aistudio.google.com) → **Get API key** →
  `GEMINI_API_KEY=your-key`. Used only when there is no OpenRouter key.

### Tests and code quality

```powershell
cd backend
pytest                 # 402 tests: auth, listings, market, stats, every TRADE step, chat, AI agent, both languages
ruff check .           # lint
black .                # format
pip-audit -r requirements.txt   # known security problems in our packages (CI runs it; npm audit for the frontend)

cd ..\frontend
npm test               # 24 tests: log in / sign up, add a book, whose turn it is in a trade, the chat
npm run lint           # every text has a Hebrew translation (npm run i18n:check), then ESLint
npm run format         # Prettier
```

### Translations (English / Hebrew)

- **Website** — the English text is the key: `t("Log out")`; its Hebrew is in `frontend/src/i18n/he.js`.
  `npm run i18n:check` lists any text without Hebrew. A text that depends on gender gets both forms,
  `{ m: "אתה מוכר…", f: "את מוכרת…" }`: the logged-in user's gender is used, or pass someone else's:
  `t(text, values, other.gender)`. Slash forms like "בחר/י" are refused by the check.
- **Server** (error messages, Bazz) — `_("…")` in Python; Hebrew in `backend/locale/he/LC_MESSAGES/django.po`.
  After editing it run `python scripts/compile_translations.py` (writes `django.mo`, which is committed).

**GitHub Actions** (`.github/workflows/ci.yml`) runs all of this on every push to `main` — the backend on
Python 3.12 and 3.14 — and the badge at the top shows the result.

## Deploy (Render, free)

Everything runs on free plans with no credit card: **Render** (API, website, Redis), **Neon** (PostgreSQL — Render's
free database is deleted after 30 days, Neon's never expires) and **Cloudinary** (photos — a free Render server
forgets its files on every restart). The whole setup is described in [`render.yaml`](render.yaml).

1. **Database — [neon.com](https://neon.com)**: sign up (GitHub works) → create a project named `bookbazz`,
   region **AWS Europe Central (Frankfurt)** → **Connect** → copy the connection string
   (`postgresql://…neon.tech/neondb?sslmode=require`).
2. **Photos — [cloudinary.com](https://cloudinary.com)**: sign up (free plan) → Dashboard → **API Keys** → copy the
   **API environment variable**: everything after `CLOUDINARY_URL=`, i.e. `cloudinary://<key>:<secret>@<cloud name>`.
3. **Render — [render.com](https://render.com)**: sign up with GitHub → **New → Blueprint** → choose this repository.
   Render reads `render.yaml` and asks for these values:
   - `DATABASE_URL` = the Neon connection string
   - `CLOUDINARY_URL` = the Cloudinary value
   - `OPENROUTER_API_KEY` and/or `GEMINI_API_KEY` = the AI key for Bazz, or leave them empty

   → **Apply**. The first deploy takes about 5–10 minutes. Then open the **bookbazz** static site's URL.

On its first start the API creates the tables and the demo readers by itself (see the start command in
`render.yaml`). Every push to `main` redeploys automatically, but only after all
GitHub Actions checks pass (`autoDeployTrigger: checksPass`): a push with a failing test never reaches the live site.

Good to know (free plan):
- The API **sleeps after 15 minutes** without visitors; the next visit wakes it in about a minute.
- The demo accounts are public: anyone can change their books. To reset them, put the Neon string in your local
  `backend\.env` as `DATABASE_URL` and run `python manage.py seed_demo --reset` (then remove it again).
- Secrets live only in Render's dashboard (Environment tab), never in the repository.

### Demo site or real site

The same code runs as the class demo or as a real site, chosen by one setting, `DEMO_MODE`:

| | Demo site (`DEMO_MODE=true`) | Real site (`DEMO_MODE=false`) |
| --- | --- | --- |
| Demo readers (Noa, Daniel, Maya, Alex) | added when the server starts | never |
| "Try the demo" on the login page | shown | hidden |
| Sign-up with an `@demo.bookbazz.app` address | refused | refused |
| New accounts must confirm their email (`REQUIRE_CONFIRMED_EMAIL`) | no | yes |

`render.yaml` sets `DEMO_MODE=true` (the class demo). Locally it is on by default (`DEBUG`); in production it is
off unless set. A real site needs its **own** Neon database, `SECRET_KEY` and `CLOUDINARY_FOLDER` (e.g.
`bookbazz-live`), never the demo's. A custom domain goes in `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` and
`CSRF_TRUSTED_ORIGINS` (see `backend/.env.example`).

A real site also needs an email service (`EMAIL_HOST` and the settings next to it) and `FRONTEND_URL`, its own
address for the links in emails. To try this on your computer, put `REQUIRE_CONFIRMED_EMAIL=true` in `backend\.env`
and sign up: the email is printed in the `runserver` terminal, and you open the link from there.

### Running a real site safely

- **Domain**: the website and the API need the same domain, e.g. `bookbazz.com` and `api.bookbazz.com`. The long-lived
  login token then sits in an HTTP-only cookie (`REFRESH_COOKIE`) that scripts on a page can't read.
- **Admin**: `python manage.py createsuperuser`, then `python manage.py admin_2fa you@example.com` shows a QR code for
  an authenticator app and ten backup codes. Put your own address in `ADMIN_URL`.
- **Backups**: `python manage.py backup_db` saves the database to `backend\backups\` (run it with `DATABASE_URL` set
  to the live database). `python manage.py restore_db <file>` loads it into a new, empty one after `migrate`. The file
  holds everyone's data: keep it private. Photos are not in it; they are on Cloudinary.
- **Contact**: build the website with `VITE_CONTACT_EMAIL` set, or the contact page has no address. The privacy policy and
  terms are in `frontend/src/legal/`; have someone who knows the law read them first.
- **Errors**: with `SENTRY_DSN` set, errors are reported to Sentry without personal data.
- **Is the site up?** Let an uptime service open `/api/health/`. It doesn't touch the database, so Neon can sleep.

## API

Full reference — every endpoint, error codes, paging, the trade object and the WebSocket: **[`docs/api.md`](docs/api.md)**.

## The TRADE workflow

```
 Ben (buyer) or Sara (seller) presses TRADE in their chat about Sara's book
        │
        ▼
 PENDING ── the other one says No ──► DECLINED   ("Sara declined the trade request.")
        │ Yes
        ▼
 Match: Ben's books FOR SALE  ∩  Sara's WISHLIST   (same title, author and a wanted language)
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

Click the little Bazz in the corner of any page (or the waving one on **Explore My Stats**) and write to him, or press a button. Bazz asks what you want (*something I'll like*: pick one or more genres; *try a new genre*; or *random books*: pick a genre or any genre, then 3 random Market books, no AI needed)
and in which language, then:

```
 your taste profile (wishlist titles/authors, genres you buy — no name or email) + up to 15 fitting books for sale
        │
        ▼
 the AI model ── calls the tool ──► search_market(text?, genre?)   runs a real Market search:
        │  ◄── listings for sale ───────    only your chosen language, never your own books
        │   (up to 4 searches)
        ▼
 recommend(message, picks[listing_id, reason])
        │
        ▼
 server check: every pick must be one of the books it was given, still be for sale, match the language,
 and (new genre) bring a genre you haven't read — anything else is dropped. The AI can't invent a book.
        │
        ▼
 up to 3 book cards with a reason each  ("Show me more" skips the ones already shown)
```
No key, no credits or no answer → Bazz says he can't answer right now (random books still work). All of it is tested with
a fake AI (`backend/ai/tests/`), including "AI invented a book" and "no credits left".

## How AI was used to build this project

BookBazz was built with an AI coding agent (Claude Code), and this section says how.

**What I did**
- Chose the idea, who the site is for, what it does and what is out of scope ([`docs/framing.md`](docs/framing.md),
  [`docs/BookBazzInfo.txt`](docs/BookBazzInfo.txt)).
- Provided the mascot and logo drawings and the photos of the 62 demo books.
- Decided how it should look and work: I tried the changes on the site, and asked to fix, change or remove what I
  didn't like. For example, sales stay between users with no checkout, and only the AI answers in Bazz's chat.
- Set up the accounts, the keys and the hosting.

**What the agent did**
- Wrote most of the code, the tests and the documentation from my requests, and suggested technical solutions.

**How the work is kept under control**
- [`CLAUDE.md`](CLAUDE.md) is the agent's context file: the stack, the rules, the data model and a log of decisions with
  dates. It has been in the repository since the first commit and is updated with the project.
- Automatic checks run on every push, and the live site updates only after they pass.
- The frontend tests were tried against 9 bugs put in on purpose, and caught all 9.
- AI makes mistakes. For example, on the live site Bazz once mixed up who chooses the book in a trade. His instructions
  were corrected and he was asked again.

The site also **uses** AI while it runs (Bazz and "Read the cover"); see [the section above](#bazz-the-ai-book-agent).
