# CLAUDE.md — BookBazz

The briefing for Claude (and any developer) working on this repo. Read this first, then only the document your task needs (section 4).
Keep it short: rules, structure and commands stay here, details go to `docs/`. When something changes, edit the right file in the same commit.

---

## 1. Project summary

**BookBazz** is a web platform for buying, selling and **trading** secondhand books.
It is a **3rd-year Computer Science school project**. The professor will review it through a
**public GitHub repo** (`anitapek3r/BookBazz`) **and** a public deployed link, so:

- The README must let someone clone and run it in a few commands.
- The deployed site must work for a stranger (seed/demo data, demo accounts).
- Code quality, structure, tests and docs are graded alongside features.

Owner: 3rd-year CS student (comfortable with code — explain decisions briefly, don't over-explain basics).
Specification: `docs/spec.md`. Decisions and their reasons: `docs/decisions.md`.

---

## 2. Tech stack (decided)

| Layer | Choice |
|---|---|
| Language (backend) | **Python 3.12+** (required by the school; owner has 3.14) |
| Web framework | **Django 6.1** |
| API | **Django REST Framework** (JSON REST API under `/api/`) |
| Auth | Custom `User` model, **email + password** login, **JWT** via `djangorestframework-simplejwt` (access + refresh tokens) |
| Realtime chat / TRADE | **Django Channels** + **Daphne** (ASGI), WebSockets under `/ws/` |
| Channel layer | In-memory in dev, **Redis** in production |
| Database | **SQLite** in dev, **PostgreSQL** in production on **Neon** (free, never expires), via `env.db()` + psycopg 3 |
| Images | `ImageField`; **Cloudinary** in production (`config/storage.py`, own Storage on the official SDK), local `media/` in dev |
| Static files | **WhiteNoise** in production (admin CSS/JS; only when `DEBUG=False`) |
| Config | Environment variables (`.env`, loaded with `django-environ`); never commit secrets |
| Filtering | `django-filter` + DRF `SearchFilter` / `OrderingFilter` |
| CORS | `django-cors-headers` |
| Frontend | **React + Vite** (JavaScript), `react-router-dom`, `axios` |
| Barcode scanner | `html5-qrcode` (camera, EAN-13) → ISBN → backend `/api/isbn/` → **Open Library Books API** (`/api/books?bibkeys=ISBN:…&jscmd=data`), **Google Books API** as backup |
| AI | **OpenRouter** (`OPENROUTER_API_KEY`, paid from prepaid credits, model `OPENROUTER_MODEL`, default `anthropic/claude-haiku-5.5`; the shelf reader: `OPENROUTER_SHELF_MODEL`, `anthropic/claude-sonnet-5.6`), else **Google Gemini API** free tier (`GEMINI_API_KEY`, `GEMINI_MODEL`); REST with the stdlib only, no SDK: tool-calling **book agent**, **site questions** and **books described in plain words** (Bazz), **read a cover photo**. Only the AI answers: without it Bazz says he can't answer right now (503) |
| Emails | **Brevo** free plan (300 a day) over SMTP, for "Forgot your password?" and *Contact us*; printed in the terminal in dev |
| Maps (free) | **OpenStreetMap Nominatim** city search (pickup cities), proxied + cached by the backend, ≤1 req/s |
| Tests | `pytest` + `pytest-django` (backend), Vitest + Testing Library (frontend, `npm test`) |
| Lint/format | `ruff` + `black` (Python), ESLint + Prettier (JS) |
| Languages | **English + Hebrew** (RTL). Frontend: own tiny gettext-style `src/i18n` (`t("English text")`, `tn`, `N_`; Hebrew in `src/i18n/he.js`; `npm run i18n:check`). Backend: Django gettext + `LocaleMiddleware` (`Accept-Language`), `locale/he/LC_MESSAGES/django.po` → `.mo` via `scripts/compile_translations.py` (polib; .mo committed) |
| Hosting | **Render** (free, region Frankfurt), Blueprint `render.yaml`: `bookbazz-api` web service (Daphne), `bookbazz` static site, `bookbazz-redis` Key Value |
| Version control | Git + GitHub, public repo `bookbazz`, branch `main` |

---

## 3. Repository layout

```
bookbazz/
├── CLAUDE.md
├── README.md                 # setup + run + demo accounts + live link (for the professor)
├── .gitignore
├── render.yaml               # Render Blueprint: API + static site + Key Value (deploy guide in README)
├── .github/workflows/ci.yml  # GitHub Actions: backend ruff + black + migrations check + pytest (Py 3.12 on SQLite,
│                             # Py 3.14 on PostgreSQL 16), frontend ESLint + Prettier check + build
├── docs/
│   ├── spec.md               # what the site does, page by page (BookBazzInfo.txt until 2026-12-26)
│   ├── decisions.md          # what was decided, when and why (add new decisions here)
│   ├── intent.md             # why the site exists, what must stay true (check new ideas against it)
│   ├── framing.md            # problem, users, definition of done, out of scope
│   ├── architecture.md       # how the parts fit together (update when a part is added or moved)
│   ├── roadmap.md            # done / now / next, in stages without dates (update when a step or turn is finished)
│   ├── history.md            # the finished steps, one by one, with test counts
│   ├── features.md           # how each feature works inside, and why
│   ├── data-model.md         # every table and field
│   ├── design.md             # mascot, logo, colours, fonts, screen sizes
│   ├── spiral/turn-<n>.md    # specification spiral: the spec is committed BEFORE its code
│   └── api.md                # endpoint reference
├── design/
│   ├── logo_mascot.jpeg
│   └── font1.jpeg            # font reference sheet ("Ellak")
├── backend/
│   ├── manage.py
│   ├── requirements.txt      # what the server needs
│   ├── requirements-dev.txt  # + pytest, ruff, black, polib (pinned) — use this locally and in CI
│   ├── locale/he/LC_MESSAGES/ # django.po (Hebrew server texts) + compiled django.mo (committed)
│   ├── scripts/compile_translations.py  # .po → .mo with polib; --check for CI
│   ├── pyproject.toml        # ruff + black settings (line length 120, migrations excluded)
│   ├── .env.example
│   ├── config/               # Django project: settings, urls, asgi, wsgi; storage.py (Cloudinary),
│   │                         # websocket.py (which sites may open the chat socket)
│   ├── users/                # custom User, register/login/me, forgotten passwords, profile pictures and stats
│   ├── books/                # demo_books.py + demo_photos/ = the demo's 62 real books; Listing, Photo, BundleItem, Genre, WishlistAlert; libraries + market;
│   │                         # text.py (search keys), alerts.py (wishlist alerts)
│   ├── safety/               # Block, Report; blocking, reporting, the moderators' screen in /admin/
│   ├── chat/                 # Conversation, Message, TradeRequest; REST + WebSocket consumers
│   └── ai/                   # gemini.py (client), openrouter.py (the same calls through OpenRouter), agent.py (book agent), site_help.py (questions about the site), cover.py
│                             # (read a cover photo), shelf.py (read a photo of a shelf), market_query.py (books described in plain words)
└── frontend/
    ├── package.json          # scripts: dev, build, test, lint, format, format:check
    ├── tests/                # Vitest: login, add-book, trade, chat; server.js = pretend API (only its answers are fake)
    ├── eslint.config.js      # ESLint 9 flat config + react-hooks; Prettier: .prettierrc.json (width 120)
    ├── scripts/i18n-check.mjs  # every t()/tn()/N_() text has Hebrew in src/i18n/he.js (part of npm run lint)
    ├── .env.example          # VITE_API_URL, VITE_WS_URL
    └── src/
        ├── api/              # axios client + JWT refresh interceptor (sends Accept-Language)
        ├── intro/            # the film about the site: Film.jsx, timeline.js (its script), voice.js + 2 recordings, music.js, IntroDialog.jsx, IntroButton.jsx
        ├── i18n/             # index.jsx (language switch, t/tn/N_), he.js (Hebrew)
        ├── pages/            # Landing (login/signup), Profile, Market, Messages
        ├── components/
        └── styles/
```

---

## 4. Which document to read, and to keep current

| Before you… | Read | Afterwards |
|---|---|---|
| add or change a feature | its part of [`docs/features.md`](docs/features.md), [`docs/intent.md`](docs/intent.md) | update that part, `docs/spec.md`, and `SITE_GUIDE` in `backend/ai/site_help.py` (what Bazz knows) |
| touch a model or a migration | [`docs/data-model.md`](docs/data-model.md) | update it |
| touch an endpoint | [`docs/api.md`](docs/api.md) | update it |
| change how something looks | [`docs/design.md`](docs/design.md) | update it |
| add a part to the system | [`docs/architecture.md`](docs/architecture.md) | update it |
| decide something | [`docs/decisions.md`](docs/decisions.md) | add a line, newest first |
| finish a step | [`docs/roadmap.md`](docs/roadmap.md) | update it, and add the step to [`docs/history.md`](docs/history.md) |

### Rules that must never break

- **Deals are between two readers**: no checkout, payments or price offers.
- **Whatever lists books for a user goes through `Listing.objects.visible_to(user)`**; chat and trades call `chat/services.check_can_talk`.
- **Drafts are private**: whatever shows books to others asks for `ACTIVE`.
- **Every uploaded photo goes through `config/photos.py`** (a new photo field uses `PhotoField`).
- **Limits**: logged-in readers → `ReaderThrottle`, visitors → `VisitorThrottle` (`config/visitors.py`), never DRF's own.
- **Only the AI answers in Bazz's chat**; without it he says so (503). The server checks everything the AI returns.
- **The owner's email address and every key stay out of the code**, the pages and the answers (environment variables only).
- **Only true information** on the site and in the documents.
- **Specification spiral**: a turn's specification is committed before its code.

---

## 5. TRADE workflow (core feature — get this right)

State machine on `TradeRequest`:

1. **Request** — buyer *or* seller clicks **TRADE** in the chat → `TradeRequest(status=PENDING)` and a
   `TRADE_REQUEST` message with **Yes / No** buttons is shown to the other participant.
   Only one open (non-final) trade request per conversation at a time.
2. **Response** — only the recipient can answer.
   - **No** → `DECLINED`, system message: "<name> declined the trade request."
   - **Yes** → match:
     **buyer's SELLING library (ACTIVE) ∩ seller's BUYING library (ACTIVE)**,
     matched on normalized **title** (`books/text.search_key`: capitals, accents, spaces, symbols ignored):
       and (2026-12-19, `books/wishes.py`, shared with the alerts) on **author** (`text.same_author`: "J.R.R. Tolkien" =
       "Tolkien", "J.K. Rowling" = "Joanne Rowling") and **language** (one of the seller's wanted languages):
       single ↔ wished single (same title); bundle ↔ wished bundle (same series name);
       **bundle ↔ wished single when a book INSIDE the bundle has that title** → "match found in a bundle",
       the whole bundle is offered (bundles can't be split). Details stored in `TradeRequest.match_details`.
     Post a `TRADE_MATCHES` message listing the matching books → status `MATCHING`.
     If there are **no matches** → system message "No matching books found", status `CANCELLED`.
3. **Selection** — only the **seller** picks one book from the matched list →
   `TRADE_SELECTION` message with a confirm prompt to the buyer → status `AWAITING_BUYER`.
4. **Confirmation** — only the **buyer** approves (or rejects):
   - Approve → `CONFIRMED`, `TRADE_CONFIRMED` message finalizing the agreement.
   - Reject → `REJECTED`, system message.

All transitions are validated **server-side** (correct user, correct current status, both books still for sale).
Each transition is a REST endpoint; after saving, the server broadcasts the new message over the
participants' `user_<id>` WebSocket groups (after DB commit) so both users see it instantly.
Confirming a trade does **not** change any listing's status (decided by owner — the trade may still fall through).
Users mark their own books Sold/Bought manually.

---

## 6. Business rules & stats

- Photos: books **for sale** need **1–10** photos; **wishlist** books 0–10 — their cover is found on Open Library
  (`search.json` by ISBN, else title + author → `cover_i` → `https://covers.openlibrary.org/b/id/<id>-L.jpg`), on create
  and whenever title/author/ISBN change; "" if none. Shown cover = first photo, else `cover_url` (served as `cover_shown`: on the live site through
  Cloudinary's fetch cache, `books/covers.fast_url`, because Open Library takes ~3 s per cover), else the mascot
  (`BookCover.jsx` also falls back to the mascot if the image fails to load). Images only, max ~5 MB each.
- Price ≥ 0 (books for sale; wishlist books have none). Genres ≥ 1. Bundle needs a series name + ≥ 2 titles.
- **Open Library covers are only for the wishlist** (BUY). Books for sale always show the seller's own photos.
- **Money earned** = sum of `final_price` of the user's SELL listings with status SOLD.
- **Money spent** = sum of `final_price` of the user's BUY listings with status BOUGHT.
- **Books sold / bought** = count of books in those listings, where **a bundle counts as the number of
  books inside it** (a single book = 1, a 7-book bundle = 7).
- **Top favorite genre** = most frequent genre across the user's BOUGHT + BUY-library listings (tie → alphabetical).
- **Bundles in the Market**: a bundle is shown as **one card** (one listing). Its detail page lists every book inside it.
  **Search also matches the books inside a bundle**: searching for a title or author that is, e.g., the 2nd book of a
  bundle returns the bundle. (`Listing.search_text` holds the search keys of title, author and every bundle book;
  `Listing.save()` and `BundleItem.save()` keep it current; `filter_search` = every query word `contains`, so no join
  and the bundle appears once.)
- **Sold / Bought is manual only.** Nothing (not a confirmed trade, not a chat) changes a listing's status
  automatically — the deal may still be cancelled. Only the listing's owner presses **Sold** / **Bought**
  on their own listing and enters the final price.
- Market pagination: `PageNumberPagination`, `page_size = 28`. Frontend `Pagination.jsx` (owner, 2026-12-20): plain
  numbers in a row, ‹ › arrows at the ends, page numbers between (first, last, and the pages next to the current one, "…" for gaps,
  always 7 places: `1 2 3 4 5 … 10`, `1 … 5 6 7 … 10`), the current page green; shown whenever a list
  has items.
- Gender: only for Hebrew grammar (`docs/features.md`, 4.8); never a slash form like "את/ה".
- Hebrew text: render user content with `dir="auto"` so Hebrew titles display right-to-left (translated texts — UI,
  trade notes written from an event, Bazz — follow the page direction instead).
- **AI book agent safety**: the AI only gets book data (wishlist/bought titles + authors, genre counts) — never name
  or email. It starts with up to 15 fitting books for sale (`agent.starting_books`). It may call `search_market` (language + "not my own books" enforced by the server) up to 4 times, then must
  call `recommend`. Every pick must be one of those books or an id returned by `search_market` in that conversation, still ACTIVE in someone
  else's Selling library, in the chosen language (and, mode `like`, one of the chosen genres — enforced in
  `market_candidates`, so the search tool never returns others), not already bought by the user, and (mode `new`) carry a genre the
  user hasn't got in their Buying library. Max 3. No valid pick → "I couldn't find…"; no key / 402 / 429 / network error → 503.
- **Pickup cities**: max 5 per user, unique name per user; Market "near" = bounding box in SQL, then haversine.
- Search keys are casefolded in Python, so Russian/Hebrew search is case-insensitive on SQLite too.
- **Who may do what**: Only owners can edit/delete/close their listings. `library` and `is_bundle` can't change after creation;
  `status`/`final_price` are only set via `/close/`, `/final-price/` and `/reopen/`. Detail GET: all own listings + anyone's ACTIVE listing
  (Selling **and** Buying libraries are public); closed (SOLD/BOUGHT) listings are private to the owner (404).
  Market shows only `library=SELL, status=ACTIVE`.

---

## 7. Design in short

- Green `#14382f` for headings, main buttons and bars, gold `#eeb044` as the accent, orange `#ec9b36` for TRADE. Tokens: `frontend/src/styles/global.css`.
- Thin lines, soft shadows, no pill shapes, sentence case, small line icons (`components/Icon.jsx`), no emoji as icons.
- The mascot is the owner's own drawing: never redraw or recolour it.
- Every page works from 360px phones to 4K, in both directions (LTR and RTL). Widths in rem, CSS logical properties.
- Motion is short and only for feedback (the About page and the film are the exceptions); `prefers-reduced-motion` respected.

---

## 8. Conventions

- Backend apps: `users`, `books`, `chat`, `ai`, `safety`. Business logic (matching, stats, trade transitions) lives in
  `services.py` per app (and `chat/trades.py`, `books/isbn.py`), not in views — keeps it testable.
- Every API view has permission classes; default `IsAuthenticated`, except register/login.
- In DEBUG, SessionAuthentication is also on (log in at /admin/, then browse the API); production = JWT only.
- Write tests for: auth, listing validation, market filters/pagination, stats, **every trade transition**. Frontend tests (`frontend/tests/`):
  what a user does and sees; when adding one, break the code on purpose once to see that it fails.
- **Every visible text goes through translation**: frontend `t("…")` / `tn()` / `N_()` for labels in constant lists
  (then add the Hebrew to `src/i18n/he.js`); backend `_("…")` / `ngettext` with `.format(...)` placeholders (never
  f-strings in a translated text), then add it to `locale/he/LC_MESSAGES/django.po` and run
  `python scripts/compile_translations.py`. Hebrew prefixes before a name/city get a maqaf: `ל־{name}`.
  A Hebrew text about a person uses `{ m, f }` and the right gender (`docs/features.md`, 4.8), never "x/y".
- **Lint/format before pushing** (CI fails otherwise): backend `ruff check .` + `black .`; frontend `npm test`
  + `npm run lint` + `npm run format`. Line length 120 everywhere. `react-hooks/set-state-in-effect` is off (our data-loading
  effects reset loading/error state on purpose).
- Commits: small, descriptive, present tense ("Add listing photo validation"). Every push to `main` goes live
  once CI passes (Render waits for it: `autoDeployTrigger: checksPass`), so do bigger changes on a branch first.
- Never commit: `.env`, `db.sqlite3`, `media/`, `node_modules/`, `venv/`, `__pycache__/`, `dist/`.
- Owner is on **Windows** (PowerShell) — give Windows commands (`py`, `.\venv\Scripts\activate`).

---

## 9. Local development

```powershell
# backend
cd backend
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_demo        # demo readers, books, cities, history, chats (password bookbazz-demo); --reset
# optional: OPENROUTER_API_KEY=... (or GEMINI_API_KEY=...) in backend/.env for Bazz and Read the cover
python manage.py runserver        # http://127.0.0.1:8000  (admin at /admin)

# frontend (new terminal)
cd frontend
npm install
copy .env.example .env
npm run dev                       # http://localhost:5173
```

---

## 10. Status

All planned steps are finished ([`docs/history.md`](docs/history.md)); what comes next is in [`docs/roadmap.md`](docs/roadmap.md).
Tests: 549 in the backend, 143 in the frontend.

**Environment facts:**
- GitHub username: `anitapek3r`
- Repo URL: https://github.com/anitapek3r/BookBazz (public, branch `main`)
- Local folder: `C:\Users\qaz\Desktop\BookBazz` (Windows, uses `cmd`/PowerShell)
- git 2.52.0 / Python 3.14.1 / Node 26.15.0
- Live URL: https://bookbazz.onrender.com (API: https://bookbazz-api.onrender.com; Render free, sleeps after 15 min)
