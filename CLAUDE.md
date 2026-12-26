# CLAUDE.md — BookBazz

Context file for Claude (and any developer) working on this repo. Read this first.
Keep it up to date: when a decision changes or a step is finished, edit this file in the same commit.

---

## 1. Project summary

**BookBazz** is a web platform for buying, selling and **trading** secondhand books.
It is a **3rd-year Computer Science school project**. The professor will review it through a
**public GitHub repo** (`anitapek3r/BookBazz`) **and** a public deployed link, so:

- The README must let someone clone and run it in a few commands.
- The deployed site must work for a stranger (seed/demo data, demo accounts).
- Code quality, structure, tests and docs are graded alongside features.

Owner: 3rd-year CS student (comfortable with code — explain decisions briefly, don't over-explain basics).
Original spec: `docs/BookBazzInfo.txt`.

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
| Emails | **Brevo** free plan (300 a day) over SMTP, only for "Forgot your password?"; printed in the terminal in dev |
| Maps (free) | **OpenStreetMap Nominatim** city search (pickup cities), proxied + cached by the backend, ≤1 req/s |
| Tests | `pytest` + `pytest-django` (backend), Vitest + Testing Library (frontend, `npm test`) |
| Lint/format | `ruff` + `black` (Python), ESLint + Prettier (JS) |
| Languages | **English + Hebrew** (RTL). Frontend: own tiny gettext-style `src/i18n` (`t("English text")`, `tn`, `N_`; Hebrew in `src/i18n/he.js`; `npm run i18n:check`). Backend: Django gettext + `LocaleMiddleware` (`Accept-Language`), `locale/he/LC_MESSAGES/django.po` → `.mo` via `scripts/compile_translations.py` (polib; .mo committed) |
| Hosting | **Render** (free, region Frankfurt), Blueprint `render.yaml`: `bookbazz-api` web service (Daphne), `bookbazz` static site, `bookbazz-redis` Key Value |
| Version control | Git + GitHub, public repo `bookbazz`, branch `main` |

---

## 3. Repository layout (target)

```
bookbazz/
├── CLAUDE.md
├── README.md                 # setup + run + demo accounts + live link (for the professor)
├── .gitignore
├── render.yaml               # Render Blueprint: API + static site + Key Value (deploy guide in README)
├── .github/workflows/ci.yml  # GitHub Actions: backend ruff + black + migrations check + pytest (Py 3.12 on SQLite,
│                             # Py 3.14 on PostgreSQL 16), frontend ESLint + Prettier check + build
├── docs/
│   ├── BookBazzInfo.txt      # original spec
│   ├── intent.md             # why the site exists, what must stay true (check new ideas against it)
│   ├── framing.md            # problem, users, definition of done, out of scope
│   ├── architecture.md       # how the parts fit together (update when a part is added or moved)
│   ├── roadmap.md            # done / now / next, in stages without dates (update when a step or turn is finished)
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
        ├── i18n/             # index.jsx (language switch, t/tn/N_), he.js (Hebrew)
        ├── pages/            # Landing (login/signup), Profile, Market, Messages
        ├── components/
        └── styles/
```

---

## 4. Features (from the spec)

### 4.1 Login / Sign Up (landing page)
- First page a visitor sees. BookBazz logo + short intro paragraph about the platform.
- Sign Up and Log In with **email + password**. Logged-in users are redirected to the Market/Profile.
- **Try the demo** (owner, 2026-12-17): button under Log in → `POST /api/auth/demo/` logs in as
  `settings.DEMO_LOGIN_EMAIL` (default Noa; `""` hides the button; the page asks `GET /api/auth/demo/` on load, which
  also wakes the server). No password in the frontend. Only POST is throttled (20/min per IP).
- **Forgot password** (owner, 2026-12-23): link under Log in → `/forgot-password` → email → `/reset-password#<user id>.<token>`
  (`pages/Passwords.jsx`, `users/passwords.py`). Django's own reset token: works once, 1 hour. The answer is always the same,
  so nobody learns who has an account; no email to demo readers (their addresses don't exist). A new password logs out
  every device: login tokens carry a fingerprint of the password (`CHECK_REVOKE_TOKEN`; the refresh endpoint and the chat
  socket check it too). Sent by **Brevo** (SMTP, port 2525 because Render free blocks 587) once `EMAIL_HOST_USER`,
  `EMAIL_HOST_PASSWORD` and `EMAIL_FROM` are set on Render, otherwise 503; locally the link is printed in the terminal.
- **"Waking up the server…"** (`components/ServerWaking.jsx`): `api/client.js` shows it when a request waits > 3.5 s
  and the server hasn't answered anything for 14 min (Render free sleeps after 15) — a slow Gemini answer from an
  awake server doesn't trigger it.

### 4.2 Profile
- **Profile picture** (owner, 2026-12-23): the camera button on my picture → choose a photo, drag and zoom it in the circle
  (`PictureEditor.jsx`, `lib/cropPicture.js`) → `users/pictures.py` writes a new 512 px square JPEG (nothing else from the
  file is kept, so no place where it was taken). None = the mascot's face; in a chat header the first letter. Seen on the
  reader's page and in the chat header (not on phones, no room). Moderators remove it in `/admin/` (Reports or Users);
  `seed_demo` removes what visitors put on the demo readers at every start.
- **Settings** (owner, 2026-12-23): the gear next to *Explore My Stats* → `/profile/settings` (`pages/Settings.jsx`,
  `users/accounts.py`): name, gender (moved here from the profile), language, email (shown, can't be changed), change password,
  blocked users (moved here), delete my account. Changing the password and deleting ask for the current password (10 tries
  an hour); a new password logs out every other device. Deleting erases the books, photos, wishlist and own messages; the
  people they chatted with keep their own messages next to "Deleted user". Not for staff. The demo readers' name and
  password can't be changed and they can't be deleted (`is_demo`), because all visitors share them.
- **Two libraries**: **Selling Library** (books I sell) and **Buying Library** (my wishlist).
- **Add Book**: user chooses the target library, then fills **required** fields:
  - **Selling library**: Title, Author, Condition, Language, Genre(s), Price, Photos (**min 1, max 10**); optional Details.
  - **Photo buttons** (add + edit): *Set as cover* and *Rotate* (a quarter to the right each press). New photos are
    turned in the browser (`lib/rotatePhoto.js`, always from the original), saved ones on the server.
  - **Background** button under each photo of a book for sale (optional, not for the wishlist): `BackgroundPicker.jsx` cuts
    the book out and puts it on white or one of the owner's four pictures (wood, marble, blue linen, stone), with a
    preview; "My own photo" keeps it as it is. Runs in the browser (`src/background/`: U²-Net "u2netp" model with
    `onnxruntime-web` in a Web Worker, about 8 MB on first use), so it's free and no outside service gets the photo.
    Fast because: the model gets a 192px copy (3x faster than 320, same cuts on all demo photos; 320 only when its own
    shape is used), the work starts when a photo is added (`getReady`), and all backgrounds are made in advance.
    The model alone picked drawings on a cover instead of the book, so `edges.js` looks for the book's four straight
    sides around what the model saw (Hough lines; `findBooks` finds each book in a photo of several); `shape.js` uses the model's shape only when there are none (e.g. an
    open book). Wrong cut → "Fix the corners" (`CornerEditor.jsx`): the seller drags the four corners of each book, adds
    or removes one.
  - **Wishlist**: only **cover, Title, Author, Genre(s), Language(s)**. One or more languages (chips); each extra language
    has its own optional Title + Author (`components/WishLanguages.jsx`; empty = the main ones). The cover is **chosen** from Open Library: typing the
    title (+ author) lists covers (`CoverPicker.jsx` → `GET /api/covers/search/`), click one; or upload your own photo.
    No price, condition, details, ISBN field or bundle option.
- **ISBN barcode scanner** (only for books for sale; removed from the wishlist form, owner 2026-12-19): scan with device camera → look up ISBN → pre-fill title/author (and genre if available).
  The form has no typed ISBN field (owner, 2026-12-21); the ISBN comes from the scanner only.
- **Bundle upload**: several books listed as one set (e.g. a full series), **cannot be bought separately**.
  Choosing "Bundle" asks for **Series Name** + the list of individual titles in it.
- **Library management**: open the full Selling or Buying library, sort **A–Z by Title or by Author**, delete listings.
- **Transactions**: mark a book as **Sold** (selling library) or **Bought** (buying library) and record the **final price**.
- **Stats dashboard** (auto-calculated):
  total money spent, total money earned, number of books bought, number of books sold, top favorite genre.

### 4.3 Book Market
- All **active** listings from the **Selling** libraries of all users (books + bundles).
- **28 listings per page** (7 full rows of 4; was 30).
- Search by **Book Title, Series Title, Author Name** — including titles/authors of books **inside bundles**
  (the bundle is returned as one result). Capitals, accents, Hebrew vowel points, spaces and symbols are ignored
  (`books/text.py`): "JRR tolkien" finds "J.R.R. Tolkien"; text is always shown as typed.
- Filters: **Language** (English, Hebrew, Russian, Other), **Genre**, **Condition**, **Bundles** (only bundles / exclude bundles).
- Sort by **price** low→high, high→low.
- From a listing, a user can **message the seller** (opens/creates a conversation linked to that listing).

### 4.4 Messages
- Conversation list with all active chats; a user can **delete a chat** (hides it for that user only).
- Text messages + **photos** (upload from device or take with camera — `<input type="file" accept="image/*" capture>`).
- Realtime via WebSocket.
- **TRADE workflow (core feature)** — see section 6.

### 4.5 Explore My Stats (owner's addition, 2026-12-15)
- Small **"Explore My Stats"** button under the name on my profile → `/profile/stats`. The profile header shows only
  the mascot + name; the stats bar moved to this page.
- Stats bar, **"Genres you've bought"** chart (books per genre, bundle = N) and next to it the **agent panel**,
  **history** tabs Bought / Sold / Removed (by a moderator) (final price + date, newest first, **10 per page**, numbered pages). Bought and Sold books have *Edit price* and *Delete*
  (owner, 2026-12-26; `FinalPriceDialog.jsx`, the same window that marks a book Sold / Bought).
- **Bazz, the AI book agent**: the waving mascot (`design/agent_mascot_wave.png`, "find me a book") sits in its own
  panel next to the genre chart; pressing it opens the chat in that same panel.
  Chat: *Something I'll like* (→ *which genres?* one or more, toggle chips + Next) / *Try a new genre* /
  *Random books* (→ *which genre?* Any genre or one from a list)
  → *which language?* (EN/HE/RU/Other/Any) → up to 3 Market books with reasons → *Show me more* (skips shown ones) /
  *Start over*. Only books for sale right now (section 8). Random books need no AI (`agent.random_suggest`).

### 4.6 Pickup cities + "near a city" (owner's addition)
- A seller adds **up to 5 pickup cities** on the profile (OpenStreetMap search, press *Find* — no search-as-you-type,
  Nominatim policy). Shown on the seller's listings ("Pickup: Haifa, Tel Aviv") and public profile.
- Market filter **"Near a city"**: pick a city + 10/25/50/100 km → sellers with any pickup city within that distance.

### 4.8 Site language: English / Hebrew (owner's addition, 2026-12-16)
- English / עברית in the profile menu (`ProfileMenu.jsx`) and in Settings; before logging in, a globe with the two
  languages (`LanguageSwitch.jsx`). The Market is called **מרקט** in Hebrew, not שוק (owner, 2026-12-25). Saved in the browser (`bookbazz.language`);
  the first visit follows the browser language. Switching re-mounts the app (`<App key={lang} />`), so every text and
  date is redrawn; `<html lang dir>` is set, and Hebrew mirrors the whole layout (CSS logical properties).
- What is translated: every UI text, condition/language/genre labels (genres are stored in English and translated
  when shown, sorted in the site language, "Other" last), dates (`he-IL` / `en-GB`), server errors (Accept-Language),
  Bazz's texts, the AI (`reply_language` in the request), OpenStreetMap city names, trade notes.
- **Trade/system notes** are stored with English `text` **plus** `payload.event` + `payload.values`; the browser
  writes the sentence in the reader's language (`components/chat/systemText.js`) — two people in one chat may use
  different languages. Old notes without `event` show their stored text.
- User content (titles, messages, names) is never translated; it keeps `dir="auto"` but aligns with the page.
- **Gender (owner, 2026-12-16)**: `User.gender` M/F (`""` = old account, not chosen). Required at sign-up
  (`GenderChoice.jsx` chips), changeable in Settings (`GenderSetting`), asked once in a modal (`GenderQuestion` in
  `Layout`) if empty. Only grammar: a `he.js` value may be `{ m, f }`; `t(text, values)` uses my gender
  (`setMyGender`, kept in sync by `AuthContext`), `t(text, values, person.gender)` someone else's. User summaries,
  public profiles and trade events (`values.gender` = gender of `{name}`) carry it; Gemini gets `reader_gender`.
  No "x/y" slash forms anywhere (`i18n:check` fails on them); texts that aren't about a person use plain Hebrew
  ("סופר", "המוכר") or a neutral wording. `seed_demo` fills in demo readers' genders if missing (live site).
- The logo is always `dir="ltr"`. Hebrew headings: Frank Ruhl Libre (section 9). Book covers mirror (spine on the right in Hebrew);
  ← → arrows and slideshow keys/swipes flip; the "2 / 4" counter stays `dir="ltr"`.

### 4.9 Wishlist alerts (owner's addition, 2026-12-17)
- Bell in the top bar (`components/AlertsBell.jsx`) with the number of unseen alerts; opening it lists them (newest
  first, max 30), marks them seen (`POST /api/alerts/read/`), "New" tags stay while open; click → the book. Live:
  WebSocket `{"type":"alert", alert, unseen_count}`. ✕ deletes one (`DELETE /api/alerts/<id>/`), "Clear all" all of
  them (`DELETE /api/alerts/`): only `dismissed_at` is set, so re-syncing the same pair doesn't bring it back; a new
  match later (e.g. sold, then listed again) is a new alert.
- `WishlistAlert(user, wish, listing, in_bundle, matched_title, seen_at)`; `books/alerts.py`: `match()` uses the TRADE
  rules (`books/wishes.py`: title + author + one of the wanted languages; wished book ↔ same title or inside a bundle; wished bundle ↔ same series), never own
  books. `sync_listing()` runs after create/edit (views) and close/reopen (services) for either side, so a new wish
  also finds books already for sale; deletes stale ones; both books must be ACTIVE. `seed_demo` creates the demo's
  alerts (`rebuild_all`), and on an existing database fills them once if there are none.
- Phones ≤580px: top bar shows only the logo's mascot.
- In Hebrew, placeholders with Latin letters are wrapped in Unicode isolates (FSI/PDI, `i18n/index.jsx` `isolate`),
  so an English title inside a Hebrew sentence keeps its quotes in place.

### 4.10 Block and report (owner, 2026-12-22)
- `safety/` app. **Block** (chat → More, or a reader's page): works both ways — no messages or trades, neither sees the
  other's books, an open trade is cancelled, the chat leaves the blocker's list. The other side isn't told. Unblock on their
  page or in Settings (*Blocked users*).
- **Report** a reader, a book or a message (`components/Safety.jsx`). Handled in `/admin/` → Reports: hide the book
  (`HIDDEN`), suspend the account (`is_active=False`), or dismiss. A report keeps a snapshot of what was reported.
- **Anything that lists books for a user goes through `Listing.objects.visible_to(user)`**; chat and trades call
  `chat/services.check_can_talk`. No emails (the site has none yet): an owner sees the book under
  *Removed* on Explore My Stats (next to Bought and Sold; owner, 2026-12-23), where it can be deleted. `seed_demo` (runs at every start) lifts the demo readers' blocks and, when a visitor
  used the sample chats, deletes and remakes them (`refresh_chats`), because visitors share that account.
- Brought over from the branch `real-site`; the migrations are the same files, so the branches can still be merged.

### 4.11 Protection against abuse (owner, 2026-12-24)
- **Photos** (`config/photos.py`): books, chat, profile pictures and what the AI gets are always decoded and written again as a new
  JPEG (≤2400 px), so the place where a photo was taken is never stored; over 50 million pixels is refused before decoding.
  A new photo field uses `PhotoField`. Deleting a book deletes its files, unless a report about it is still open.
- **Wrong passwords** (`users/logins.py`, a login backend, so `/admin/` too): 10 per account and address, 50 per address, then
  15 minutes of waiting. Not per account alone: a stranger could lock the owner out.
- **Who is a visitor** (`config/visitors.py`): `CF-Connecting-IP` on Render (Cloudflare refuses requests that bring their own),
  never `X-Forwarded-For`. Limits for people who aren't logged in inherit `VisitorThrottle`, not DRF's `AnonRateThrottle`.
- **Limits**: sign-ups 20/hour, messages 60/min, Bazz 100/day, covers 60/day, the whole site 1000 AI requests/day
  (`AI_REQUESTS_PER_DAY`), 50 books in a bundle, 5000 letters of details. On the shared demo account each address counts
  by itself. Counted in memory, so they start again when the server restarts.
- A new password or a deleted account closes the open chat sockets; the device that changed it reconnects with its new tokens.
- `X-Frame-Options: DENY` for the site is in `render.yaml`. All of it is tried in `config/tests/test_abuse.py`.

### 4.7 More AI (owner, 2026-12-21; the ISBN "Details writer" was removed the same day)
- **Read the cover** (Add Book, books for sale): a photo of the front cover → `POST /api/ai/read-cover/` → Gemini
  reads title, author, language, series (used for a bundle's name) and up to 3 of our genres. The photo is made smaller
  (≤1024 px JPEG) first; it also becomes the first photo if the listing has none. Needs AI: 503 without it.
- **Photo of a shelf** (on the site: *Add a bookshelf*; my profile → Selling library or Drafts → `/profile/shelf`, `pages/ShelfReader.jsx`, `ai/shelf.py`): the seller
  chooses a photo, turns it until the titles lie flat (sideways Hebrew is hardly read), presses *Read the shelf* → a list of
  title, author, language. Has its own stronger model (`OPENROUTER_SHELF_MODEL`, default
  `anthropic/claude-sonnet-5.6`, ~1.5 cents a photo, `effort="low"` because it refuses `none`); the rest of the AI stays on Haiku. Under 1200 px: a warning, not a refusal. 3/min and 20/day per user. The rules
  (R1–R14) and the measurements are in `docs/spiral/turn-1.md`.
  **Spiral: a turn's specification is committed before its code.** The test photos of shelves stay out of the repo.
- **Drafts** (turn 2, `docs/spiral/turn-2.md`, R15–R26; `components/ShelfList.jsx`, `books/drafts.py`): the seller corrects the
  list, unchecks / removes / adds books, and saves up to 40 as `Listing(library=SELL, status=DRAFT)`: title, maybe author and
  language, nothing else. **Private**: whatever shows books to others must ask for `ACTIVE` (`visible_to`). Close and reopen
  refuse a draft (reopen would put it up for sale with no photo or price). Books already owned start unchecked
  (`mark_owned`). Max 200 per account; `seed_demo` deletes the demo readers' drafts at every start. Profile → *Drafts*,
  a tab next to Selling library and Wishlist (address `?library=SELL&show=DRAFT`). *Add a book* there opens the usual form with
  *Save draft* (`/profile/add?library=SELL&draft=1`; single books only) (owner, 2026-12-26).
- **Finishing a draft** (turn 3, `docs/spiral/turn-3.md`, R27–R39; `pages/ListingForm.jsx`, `lib/drafts.js`): *Edit* opens the
  usual form with Cancel / Skip / Save draft / Publish. A save needs only a title; `drafts.publish` checks everything a book for
  sale needs, all or nothing, sets `created_at` to now and creates the alerts. Condition, price and genre are never filled in
  for the seller. After Publish or Skip the next draft opens, in the order of the seller's list (skipped ones don't come back).
- **Write to Bazz**: a chat box under Bazz's three buttons (each button explains itself on hover/focus), for two things
  (owner, 2026-12-22: the plain-words search moved here from the Market). `POST /api/agent/ask/` {question, history} →
  one Gemini request decides:
  - a **question about the site** → answered from `ai/site_help.SITE_GUIDE` (true facts only; keep it current).
  - a **book described in plain words** ("a fantasy series in Hebrew under 50") → Market filters, checked in
    `ai/market_query.clean` and run by the server: up to 3 books + a link to the same search in the Market.
  Only the AI answers (owner, 2026-12-22: the keyword FAQ and the built-in matcher were removed). No key / no credits /
  no answer → 503 "Bazz can't answer right now"; *Random books* never needs AI. The Market shows a price filter from
  such a link as a chip in Filters.
- **The Bazz pet** (owner, 2026-12-22; `components/BazzPet.jsx`): a little Bazz in the bottom corner of the logged-in
  pages; he breathes, waves every 14 s and on hover, and a click opens the chat (`BazzChat.jsx`, the same one as in the
  Explore My Stats panel) above him. The chat stays open from page to page; on phones it closes when a page opens. Not
  on Messages (Send button) nor on Explore My Stats (own panel there).
- **Services** (`ai/gemini.py`): all code speaks Gemini's format; when `OPENROUTER_API_KEY` is set, `ai/openrouter.py`
  translates to OpenRouter's chat format. Claude Haiku there can't be *forced* to call a tool (404 with
  `require_parameters`), so the agent reminds it and stops after `MAX_STEPS` requests. The model must support tools, images and structured outputs, and reasoning off.
  Tests never use the keys in `.env` (`conftest.no_real_ai`).

---

## 5. Data model (planned)

```
User (custom, AbstractUser, USERNAME_FIELD = "email")
  email (unique), display_name, gender ("M" | "F" | "" not chosen yet), picture ("" = the mascot), password (hashed), date_joined

PickupCity                            # users/models.py; max 5 per user
  user FK (related_name pickup_cities), name, full_name, latitude, longitude (Decimal 9,6), created_at
  UniqueConstraint (user, name)

Genre
  name (unique)                       # seeded fixed list

Listing                               # one row per book OR bundle
  owner          FK User
  library        "SELL" | "BUY"
  is_bundle      bool
  title          str                  # for bundles = series name
  author         str
  condition      "NEW" | "LIKE_NEW" | "VERY_GOOD" | "GOOD" | "ACCEPTABLE" | "" (wishlist)
  language       "EN" | "HE" | "RU" | "OTHER"
  genres         M2M Genre (≥1)
  price          Decimal(8,2), null for wishlist books (required for books for sale)
  details        text, optional
  isbn           str, optional
  search_text    text, not editable  # "|thehobbit|jrrtolkien|<bundle book keys>|" (books/text.py), set in save()
  title_key      str, indexed        # search key of the title alone ("thehobbit"), set in save()
  cover_url      url, blank           # wishlist (BUY): Open Library cover picked by the user (only covers.openlibrary.org
                                      # URLs accepted; rejected for SELL); if none picked + no photo, best match on save
  status         "ACTIVE" | "SOLD" | "BOUGHT" | "HIDDEN" (removed by a moderator) | "DRAFT" (private, unfinished)
  final_price    Decimal, nullable    # set when marked SOLD/BOUGHT
  closed_at      datetime, nullable
  created_at, updated_at

ListingPhoto
  listing FK Listing, image, position  # 1..10 per listing (validated in serializer)

BundleItem
  listing FK Listing (is_bundle=True), title, author (optional), position

WishlistAlert                         # books/models.py, logic in books/alerts.py
  user FK, wish FK Listing (BUY), listing FK Listing (SELL), in_bundle, matched_title, seen_at, dismissed_at, created_at
  UniqueConstraint (wish, listing)

WishTranslation                       # a wishlist book's other languages; Listing.language/title/author = the first one
  listing FK (related_name translations), language, title, author ("" = the listing's own), title_key
  UniqueConstraint (listing, language)

Conversation
  users          M2M User through Participant (exactly 2)
  listing        FK Listing, nullable (SET_NULL)  # the listing the chat started from; seller = its owner
  created_at, last_message_at

Participant                            # a user's private state in one chat
  conversation FK, user FK (unique together)
  hidden        bool                   # "delete chat" for this user only
  cleared_at    datetime, nullable     # set on delete; user only sees messages after it
  last_read_at  datetime               # unread_count = others' messages after this

Message
  conversation FK, sender FK User (null for system messages)
  kind   "TEXT" | "IMAGE" | "SYSTEM" | "TRADE_REQUEST" | "TRADE_MATCHES" | "TRADE_SELECTION" | "TRADE_CONFIRMED"
  text, image (optional), payload JSON (optional), created_at
  (image URL is the storage URL: "/media/..." locally — frontend prefixes the API host; full https on Cloudinary)

TradeRequest                           # chat/models.py; logic in chat/trades.py
  conversation FK, initiator FK User, buyer FK User, seller FK User
  seller_listing    FK Listing (SET_NULL)  # what the seller gives = the chat's listing at start time
  status  "PENDING" | "DECLINED" | "MATCHING" | "AWAITING_BUYER" | "CONFIRMED" | "REJECTED" | "CANCELLED"
  matched_listings  M2M Listing        # snapshot of matches at accept time
  match_details     JSON {"<listing id>": {"in_bundle": bool, "matched_titles": [...]}}
  selected_listing  FK Listing, nullable  # what the buyer gives
  UniqueConstraint: one open (PENDING/MATCHING/AWAITING_BUYER) trade per conversation
  created_at, updated_at

Block                                 # safety/models.py
  blocker FK User, blocked FK User, created_at      UniqueConstraint (blocker, blocked); not yourself

Report
  reporter FK, reported_user FK, kind "LISTING"|"MESSAGE"|"USER", listing FK, message FK (all SET_NULL)
  reason "SPAM"|"SCAM"|"OFFENSIVE"|"OTHER", details, snapshot JSON (what it looked like)
  status "OPEN"|"ACTED"|"DISMISSED", handled_at, handled_by
```

**Buyer / seller in a conversation**: the **seller** is the owner of the conversation's `listing`;
the **buyer** is the other participant. If a conversation has no listing, TRADE is disabled.

---

## 6. TRADE workflow (core feature — get this right)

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

## 7. API (planned)

Auth
```
POST /api/auth/register/          {email, display_name, gender: M|F, password}
POST /api/auth/login/             {email, password} -> {access, refresh}
POST /api/auth/refresh/           {refresh} -> {access}
GET  /api/auth/me/                PATCH {display_name?, gender?}
POST /api/auth/me/delete/         {current_password} -> 204, the account is gone for good
POST /api/auth/password/change/   {current_password, password} -> {access, refresh}
PUT  /api/auth/me/picture/        multipart {image} -> user   DELETE -> user   ("picture": url | null)
POST /api/auth/password/forgot/   {email} -> 204 always (503 = no email service)
POST /api/auth/password/reset/    {key, password} -> 204
GET  /api/auth/demo/              {available}     POST -> {access, refresh, user} of the demo reader
```
Profile & libraries
```
GET    /api/profile/stats/                       money_earned, money_spent, books_sold, books_bought, top_genre,
                                                 active_selling, active_wishlist, drafts, removed
GET    /api/listings/?library=SELL|BUY&status=&ordering=title|-title|author|-author|newest   (only MY listings)
POST   /api/listings/                            multipart (fields + uploaded_photos[] + bundle_items JSON string)
POST   /api/listings/{id}/photos/                {image}  (max 10)
DELETE /api/listings/{id}/photos/{photo_id}/     (min 1 must remain)
PATCH  /api/listings/{id}/photos/{photo_id}/     {image}  another picture in the same place (new background) -> the photo
POST   /api/listings/{id}/photos/{photo_id}/cover/    make it the first photo (= cover) -> all photos in order
POST   /api/listings/{id}/photos/{photo_id}/rotate/   a quarter to the right, saved as a new file -> the photo
GET    /api/listings/{id}/
PATCH  /api/listings/{id}/
DELETE /api/listings/{id}/
POST   /api/listings/{id}/close/                 {final_price} -> SOLD (SELL) or BOUGHT (BUY)
POST   /api/listings/{id}/final-price/           {final_price} corrects a SOLD / BOUGHT book; closed_at stays
POST   /api/listings/{id}/reopen/                undo Sold/Bought -> ACTIVE (final_price cleared)
POST   /api/listings/drafts/                     {books: [{title, author, language}]} (1-40, all or none) -> 201 {created, ids}
POST   /api/listings/{id}/publish/               a draft (+ last changes) -> ACTIVE; 400 per missing field, nothing saved
GET    /api/isbn/{isbn}/                         Open Library lookup -> {isbn, title, author, authors, genre_ids,
                                                 genre_names, subjects, cover_url, publish_date, number_of_pages}
GET    /api/genres/
GET    /api/covers/search/?title=&author=        Open Library covers to choose from (wishlist form) -> {results: [{cover_url,
                                                 thumb_url, title, author, year}]} (max 12); 503 if Open Library is down
POST   /api/ai/read-cover/                       multipart {image} -> {title, series, author, language, genre_ids,
                                                 genre_names}; 422 no cover read, 503 no AI          (ai app)
POST   /api/ai/read-shelf/                       multipart {image} -> {books: [{title, author, language, owned}]} (1-40);
                                                 422 no book read, 429 over the limit, 503 no AI
POST   /api/agent/ask/                           {question, history?} -> {answer,                (503 = no AI)
                                                 suggestions: [{listing, reason}], market_query}
GET    /api/profile/insights/                    stats + genres_bought [{genre, books}]
GET    /api/listings/?status=SOLD|BOUGHT&ordering=closed&page_size=10   history, newest first (page_size max 28)
GET    /api/profile/cities/   POST {name, full_name, latitude, longitude}   DELETE /api/profile/cities/{id}/   (max 5)
GET    /api/places/search/?q=                    OpenStreetMap cities [{name, full_name, latitude, longitude}]; 503 if down
POST   /api/agent/suggest/                       {mode: like|new|random, language: EN|HE|RU|OTHER|ANY,
                                                  genres?: [ids] (like), genre?: id|null (random only), exclude?: [ids]}
                                                 -> {source: ai|random, message, suggestions: [{listing, reason}]}
                                                 throttled 10/min per user
```
Wishlist alerts
```
GET    /api/alerts/                              {unseen_count, results: [{id, wish{id,title}, listing (market card), in_bundle,
                                                  matched_title, seen, created_at}]}  (30 newest, both books ACTIVE)
POST   /api/alerts/read/                         {ids?: [..]} (none = all) -> {unseen_count}
DELETE /api/alerts/<id>/   DELETE /api/alerts/   delete one / all of my alerts (dismissed_at) -> {unseen_count}
```
Public profiles (click a user's name)
```
GET    /api/users/{id}/                          {id, display_name, date_joined, selling_count, wishlist_count}  (no email)
GET    /api/users/{id}/listings/?library=SELL|BUY&ordering=title|-title|author|-author|newest
                                                 their ACTIVE listings, 28/page, market-card format
```
Market
```
GET /api/market/?page=&search=&language=&genre=&condition=&is_bundle=&min_price=&max_price=&near_lat=&near_lon=&radius_km=&ordering=price|-price|newest
    (language/genre/condition can repeat: ?language=HE&language=RU; requires login)
```
Chat
```
GET    /api/conversations/                       [{id, other_user, listing{...}, my_role SELLER|BUYER|null,
                                                  last_message{preview,...}, unread_count, last_message_at}]
POST   /api/conversations/                       {listing_id} -> 201 new / 200 existing (un-hides it)
GET    /api/conversations/{id}/
DELETE /api/conversations/{id}/                  hide + clear history for current user only
GET    /api/conversations/{id}/messages/?before=<message_id>   {results (oldest first, 50), has_more}; marks read
POST   /api/conversations/{id}/messages/         text and/or image (multipart) -> kind TEXT / IMAGE
POST   /api/conversations/{id}/read/
POST   /api/conversations/{id}/trade/            start trade (buyer or seller) -> TradeSerializer
GET    /api/trades/?open=true                    my trades
GET    /api/trades/{id}/                         {id, conversation, status, is_open, waiting_for (user id|null),
                                                  initiator, buyer, seller, seller_listing, matches[] (+in_bundle, matched_titles), selected_listing}
POST   /api/trades/{id}/respond/                 {accept: bool}    (the asked participant)
POST   /api/trades/{id}/select/                  {listing_id}      (seller; must be in matches and ACTIVE)
POST   /api/trades/{id}/confirm/                 {approve: bool}   (buyer)
POST   /api/trades/{id}/cancel/                  either participant, while open
       errors: 400 = wrong state / invalid, 403 = not your turn
GET    /api/blocks/   POST {user_id}   DELETE /api/blocks/{user id}/     readers I blocked
POST   /api/reports/                             {kind, id, reason, details?} (20/day)
WS     /ws/chat/?token=<access JWT>          ONE socket per user (group user_<id>), all chats.
                                                 server -> {"type":"message","conversation_id","message"}
                                                           {"type":"trade","conversation_id","trade"}  (every transition)
                                                           {"type":"alert","alert","unseen_count"}     (wishlist alert)
                                                 client -> {"type":"ping"} -> {"type":"pong"}; close code 4001 = bad/expired token
                                                 Messages are SENT via REST, not the socket.
```
Only owners can edit/delete/close their listings. `library` and `is_bundle` can't change after creation;
`status`/`final_price` are only set via `/close/`. Detail GET: all own listings + anyone's ACTIVE listing
(Selling **and** Buying libraries are public); closed (SOLD/BOUGHT) listings are private to the owner (404).
Market shows only `library=SELL, status=ACTIVE`.

---

## 8. Business rules & stats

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
- Gender: only for Hebrew grammar (section 4.8); never a slash form like "את/ה".
- Hebrew text: render user content with `dir="auto"` so Hebrew titles display right-to-left (translated texts — UI,
  trade notes written from an event, Bazz — follow the page direction instead; see 4.8).
- **AI book agent safety**: the AI only gets book data (wishlist/bought titles + authors, genre counts) — never name
  or email. It starts with up to 15 fitting books for sale (`agent.starting_books`). It may call `search_market` (language + "not my own books" enforced by the server) up to 4 times, then must
  call `recommend`. Every pick must be one of those books or an id returned by `search_market` in that conversation, still ACTIVE in someone
  else's Selling library, in the chosen language (and, mode `like`, one of the chosen genres — enforced in
  `market_candidates`, so the search tool never returns others), not already bought by the user, and (mode `new`) carry a genre the
  user hasn't got in their Buying library. Max 3. No valid pick → "I couldn't find…"; no key / 402 / 429 / network error → 503.
- **Pickup cities**: max 5 per user, unique name per user; Market "near" = bounding box in SQL, then haversine.
- Search keys are casefolded in Python, so Russian/Hebrew search is case-insensitive on SQLite too.

### Decisions log
- 2026-12-23: owner — **profile picture** (4.2). The browser cuts the chosen square, the server cuts again and writes its own file,
  so nothing hidden in a photo (like where it was taken) gets published.
- 2026-12-23: owner — **Photo of a shelf** in three spiral turns (professor's request). Turn 1 only reads and measures.
  Six AI models were compared on five photos: Haiku read 70% of the titles (19% of its list wrong), **Sonnet 5.6** 95% (1%), so
  the shelf reader uses Sonnet. Turn 2 lets the seller correct the list, turn 3 finishes and publishes the drafts.
- 2026-12-22: owner — **block and report** on `main` (4.10), the first part of `real-site` brought over, without its emails and
  account page.
- 2026-12-22: **bug fixes**, each with a test. Reloading after 30 minutes logged people out (`/auth/me/` now refreshes the
  token like any request; only a refused refresh token ends a login, a server that is down doesn't). A trade can't be
  accepted, chosen or confirmed when one of its books was sold or deleted meanwhile (rejecting and cancelling still work).
  The chat socket accepts before closing with 4001, because a browser sees 1006 otherwise. On Render even that gets lost,
  so the page checks the token's end time itself before connecting. After a lost connection pages
  get `{"type": "reconnected"}` and load what they missed. Deleted chats: old messages no longer count as unread or
  show in the list. Market: the box follows the search in the address, Clear filters clears it, a slow old answer is ignored,
  a page that doesn't exist opens the first one. `i18n:check` also refuses text written straight into the page.
- 2026-12-22: owner — **chat look** (after 21st.dev's "Chat thread", plain CSS): my bubbles green, the other's soft orange
  (`--orange-soft`), round orange send button. Messages of one person within 5 minutes join into one block with one time
  (`sameRun` in `ChatView.jsx`); a "New message" button when one arrives while reading older ones. Round shapes are
  wanted here only. No "Online" or typing dots: the server doesn't know either.
  A trade request has the Market's green beam running all the time until it is answered (`.trade-card.waiting`).
- 2026-12-22: owner — **a green beam runs around a Market book on hover** (after 21st.dev's Shine Border, plain CSS:
  `.book-card::before` in `global.css`, colour `--beam`). Market only, not on readers' shelves; still frame with reduced motion.
- 2026-12-22: owner — **Bazz answers only with AI**, through **OpenRouter** (cheap paid model, one key; the live site keeps
  using the Gemini key until `OPENROUTER_API_KEY` is set on Render). **Bazz is also a little pet** in the corner of the
  pages that opens the chat. The plain-words search moved from the Market into that chat.
- 2026-12-21: owner — **site style, part 2**: TRADE = orange button with rising dots (after 21st.dev's Floating Dots
  CTA, plain CSS); delete buttons fill red and Sold/Bought fill green from the pointer (origin-fill); the loading
  spinner = three gooey green blobs; library tabs = `PixelTabs.jsx` (a line of 40 dots that streams to the chosen
  tab); the agreed-trade card shows only the two books; no typed ISBN in the form. **Wishlist covers were slow**
  (Open Library ~3 s each) → shown through Cloudinary fetch (`cover_shown`), warmed on save and by `seed_demo`.
- 2026-12-20: owner — **change the background of a sale photo**: white or the owner's four pictures
  (`design/books background/`, small copies in `frontend/src/background/pictures/`).
- 2026-12-20: owner — **the demo sells 62 real books with the owner's photos** (`books/demo_books.py`, photos resized into
  `books/demo_photos/`, named person<n>_book<n>_<n>.jpg = which of the 8 demo readers sells it). The old demo books with
  drawn covers are gone: `seed_demo` rebuilds the demo readers once on a database that still has them (other people's
  books are untouched; demo readers' chats are recreated). History books show Open Library covers. Choose the cover +
  rotate buttons on listing photos; 28 listings per page.
- 2026-12-19: owner — **the new design replaced the original**: `new-design` merged into `main` (pull request 1), so it is
  the live site. The original is saved in the branch `original-design`.
- 2026-12-19: owner — **a wishlist book can be wanted in several languages**, each with its own title + author; alerts (and
  TRADE, kept on the same rules) need title + author + language. Migration 0008 deletes old alerts in another language or by
  another author. The alert says the book's language. Also: the Market keeps a **box per listing**; shelves are only on the
  login page and readers' pages.
- 2026-12-19: owner — **more professional look** (section 9), made on the branch `new-design` and merged later.
  Look only: same pages, features and texts. The Market search moved into a banner; the logged-in pages got a footer
  with links to existing pages.
- 2026-12-17: owner — **every screen size**: rem layout widths + bigger base text on big monitors (zoom-like, rather
  than CSS `zoom`, whose viewport units still differ between browsers); listing page re-laid for phones/tablets;
  Market heading no longer wraps at 430px; filter sidebar scales; Hebrew bundle list overflow fixed (section 9).
- 2026-12-17: owner — **Try the demo** button (server endpoint, so no password in the JS; `DEMO_LOGIN_EMAIL`), a
  **"Waking up the server…"** notice for Render's cold start, and **wishlist alerts** (4.9; bell + live push; TRADE's
  matching rules; alerts kept in sync on every change of either book instead of being computed per request, so the
  bell count is one cheap query). The phone top bar was already ~450px wide in English → logo mascot only + chat
  icon at ≤480px; the Market tools row also overflowed at 360px → own row. Hebrew sentences isolate Latin titles.
- 2026-12-17: owner — search ignores capitals, accents and symbols ("JRR tolkien" → "J.R.R. Tolkien", "Marquez" →
  "Márquez"). One `books/text.search_key` (NFKD, drop combining marks, casefold, letters/digits only — spaces too, so
  "J. R. R." = "JRR") used by the Market search, Bazz's `search_market`, TRADE title matching and Bazz's
  wishlist/bought comparison. Stored per listing in `search_text` (filled for existing rows by migration 0005) instead
  of DB functions, because SQLite and PostgreSQL differ on accents/Unicode case. Hebrew "Something I'll like" →
  "משהו שאוהב".
- 2026-12-16: owner — ask **male / female** at sign-up so Hebrew never shows "בחר/י"-style slash forms: gendered
  `he.js` entries `{m, f}`; trade notes, chat status and public profiles use the other person's gender. Visible to
  others (needed for "Noa דחתה"); never sent to Gemini with a name, only `reader_gender`. Unknown → masculine (Hebrew's
  default) + a one-time question. Also: the Bazz mode buttons were not translated (missing `t()`), and the book cover
  next to TRADE in the chat header was removed (owner).
- 2026-12-16: owner — **site language English / Hebrew** (4.8). Own small gettext-style i18n instead of a library
  (English text as the key, so code stays readable and a missing translation falls back to English); a check script
  keeps he.js complete and runs inside `npm run lint` (so CI checks it without touching ci.yml). Backend: Django
  gettext; GNU gettext isn't on Windows/Render, so .po is compiled with polib and the .mo is committed; a test fails if
  it is stale. DRF's Hebrew catalogue is almost empty → its common messages are in our .po too. The duplicate-email
  check is ours (`extra_kwargs email validators=[]`) for a clear translated message.
- 2026-12-15: owner — Bazz "Something I'll like" asks for one or more genres first (`genres` ids, server-enforced
  like the language; the built-in matcher ranks wishlist/taste matches first, then any book in the chosen genres).
  Listing photos = slideshow (`components/PhotoSlideshow.jsx`: small ‹ › arrows, "2 / 5", wraps, ← → keys, swipe,
  thumbnails). **Uploaded photos didn't show on the live site**: the Cloudinary URL carried the file's extension,
  which Cloudinary treats as a format conversion (".JPG", ".heic" broke) → URLs now have no extension + `f_auto,q_auto`.
- 2026-12-15: Step 11 — Render free (Blueprint) for the API, the static site and Key Value; **Neon** instead of Render
  Postgres (Render's free DB is deleted after 30 days + 14-day grace); Cloudinary via a small own Storage class
  (django-cloudinary-storage is unmaintained). Start command = migrate + seed_demo (skips itself if data exists) +
  Daphne, so a fresh database fills itself. The frontend gets the API URL from `RENDER_EXTERNAL_URL`
  (`fromService.envVarKey`); CORS + the WebSocket origin check allow `^https://bookbazz(-[a-z0-9]+)?\.onrender\.com$`
  (Render may add a suffix). The WebSocket used `AllowedHostsOriginValidator` (same host only) → replaced by
  `config/websocket.py`. **Bug found on PostgreSQL**: `select_for_update()` with `select_related` on a nullable FK
  is refused by Postgres (every TRADE step) → `of=("self",)`; CI now also runs the tests on PostgreSQL.
- 2026-12-15: Step 10 — dev tools live in `requirements-dev.txt` (server installs only `requirements.txt`); ruff for
  linting + black for formatting (as planned), both at 120 columns; CI tests Python 3.12 (school minimum) and 3.14
  (owner's version) with SQLite and no AI key, so it needs no secrets. The API reference moved to `docs/api.md`.
- 2026-12-15: owner — Bazz gets a third choice, **Random books**: pick a genre (or any) + a language → 3 random
  Market books (same rules: for sale now, not mine, not already bought). Drawn by the server, no Gemini call.
- 2026-12-15: owner — wishlist form = cover + title + author + genres + language only (price/condition nullable/blank
  for BUY); the user **chooses** the cover from Open Library results (or uploads a photo). Covers API only for the
  wishlist. Trade-agreed message: no emoji, no "Arrange the exchange…" sentence.
  **Images are PNG, not WebP**: copying files to the owner's computer adds a C2PA content-credentials chunk; inside a
  simple (VP8L) WebP that chunk is invalid and browsers refuse the image, while PNG keeps it as a harmless `caBX` chunk.
- 2026-12-15: owner — agent panel text "Ask Bazz for help" / "Bazz will pick and recommend you books from the market";
  hovering (or keyboard focus) swaps to `design/agent_mascot_wave2.png` (same frame, only the arm moves → waves).
  Page numbers between Previous/Next. **Wishlist books get their cover from the Open Library Covers API**, photos
  optional for the wishlist (still 1–10 for books for sale); `Listing.cover_url`; seed wishlist uses covers by ISBN.
- 2026-12-15: owner — money-by-month chart removed (and `money_by_month` from the API); the agent mascot takes its
  place as an inline panel (no floating button). Profile headers use `design/profile_pic.jpeg` (round avatar →
  `src/assets/profile-pic.png`). History 10 per page. Previous/Next arrows always shown when a list has items
  (disabled on a single page), in the Market, libraries and history.
- 2026-12-15: owner — Explore My Stats page (button under the name; stats bar moved there; genre + money charts;
  bought/sold history), Bazz the AI book agent (waving mascot is the button; asks mode then language; Gemini free tier
  with tool calling, server-validated picks, built-in fallback), ISBN → AI-written Details, Google Books as ISBN backup,
  pickup cities (max 5, OpenStreetMap) + Market "near a city" filter. Gemini over Groq: free tier doesn't expire,
  no billing account = nothing can be charged. Charts are plain CSS (no chart library).
- 2026-12-15: owner — new logo pose: mascot sits on the "o" with lower legs hanging and feet on the "o" (from the
  owner's logo picture); the hiding pose reuses the exact same legs so only the upper body changes.
- 2026-12-15: owner — logo shadows were blotchy/glitchy: outline rebuilt evenly + clean silhouette drop shadow;
  top bar uses the clean `reading_mascot.png`; my profile header shows only the mascot + name (no "since" line, no email).
- 2026-12-15: owner — everywhere without the logo uses the owner's standalone mascot drawings (reading by default,
  hiding on empty pages); the logo keeps its seated poses (`logo-mascot*.png`).
- 2026-12-15: owner — both poses now come from the owner's two logo pictures and are copied exactly: original orange
  with shading, outlines and each picture's shadow (replaces the flat-colour versions and the CSS shadow).
- 2026-12-14: frontend part 3 — trade buttons live inside the trade cards of the chat (current step only) plus a
  yellow "Trade in progress" bar with Cancel; after a finished trade the TRADE button is available again.
- 2026-12-14: owner — when the mascot hides its face only the pose may change (no fade); superseded 2026-12-15 by the
  owner's own shaded pictures.
- 2026-12-14: frontend part 2 — profile manages both libraries in rows (not cards); scanner offers camera, barcode
  photo upload and typed ISBN (works on desktops without a camera); scanner JS is lazy-loaded (~370 KB).
- 2026-12-14: mascot hides its face behind its book while the password box is focused or hovered (owner's second
  drawing); both poses recoloured to orange #F5A04A with a black #1A1A1A outline (owner's choice).
- 2026-12-14: owner feedback — new landing copy ("Sell the books that sit and collect dust at home…" + Sell/Buy/Trade
  points), less rounded corners everywhere (6–10px, no pills), new mascot: after two drawn attempts the owner supplied their own drawing — used exactly as is,
  sitting on the first "o" of the BookBazz wordmark.
- 2026-12-14: frontend part 1 — fonts self-hosted (no Google Fonts); currency ₪; demo covers are generated patterns
  without text (Pillow can't draw Hebrew/Russian); mobile landing hides the 3 bullet points to keep the form visible.
- 2026-12-14: libraries are **public**: clicking a user's name shows their active Selling + Buying libraries
  (`/api/users/<id>/`, `/api/users/<id>/listings/`); email and sold/bought history stay private.
- 2026-12-14: TRADE — a wished single book found **inside** a buyer's bundle is a match ("match found in a bundle";
  whole bundle offered). Bundle ↔ bundle by series name; a single book never matches a wished bundle.
- 2026-12-14: TRADE — added **cancel** (either side, while open) so a chat can't get stuck;
  TRADE_MATCHES/CONFIRMED are system messages (sender null).
- 2026-12-14: chat — one WebSocket per user instead of per conversation (simpler frontend, live unread badges);
  deleting a chat hides it + clears history for that user; a new message makes it reappear.
- 2026-12-14: owner can **reopen** a Sold/Bought listing (mistake / deal cancelled); closed listings can't be edited.
- 2026-12-14: photos required (1–10) for all listings incl. wishlist; bundle counts as N books in stats,
  shown as 1 card in market and found by its inner titles; Sold/Bought is set manually by the owner only.

---

## 9. Design

- **Mascot / logo**: the **owner's own drawings, copied exactly** (their orange with its darker shading, outlines and
  each picture's own shadow), in two poses that share one frame (261 x 391) and line up on the same legs
  (knees up, lower legs hanging down, feet resting on the "o"):
  - `reading` — `design/mascot_reading_logo.jpg` → `frontend/src/assets/logo-mascot.png` (looks at you, closed book)
  - `hiding` — `design/mascot_hiding_logo.jpg` → `frontend/src/assets/logo-mascot-hiding.png` (face behind an open book);
    scaled x1.04 so its legs match the reading pose.
  Cut from the pictures with the original pixel colours (no recolouring). The outer outline is rebuilt as an even
  ~5px ring around the coloured area (letter outlines that touched it in the pictures are gone), and each image
  carries a clean soft shadow: the mascot's own silhouette moved 9px down / 3px right at 35% black, only near the
  bottom, so it lies flush on the "B"/"o".
  Transparent PNG. These two are used **only in the logo** (`Wordmark.jsx`).
- **Mascot on its own (everywhere without the logo)**: the owner's standalone drawings, `components/Mascot.jsx`
  (`<img>` with `pose`, `size` = height px):
  - `reading` (default) — `design/reading_mascot.png` (clean, transparent) → `src/assets/mascot.png`: top bar logo
    (`Wordmark placement="end"`), profile pictures, book cards without a photo, chat list, favicons
    (`public/favicon.png` 64px, `public/apple-touch-icon.png` 180px)
  - `hiding` — `design/cover_face_mascot.jpg` (cut from its green background, ground shadow kept) →
    `src/assets/mascot-hiding.png`: empty pages (`EmptyState`: no results, page not found)
  - `agent` — `design/agent_mascot_wave.png` (waving, "find me a book" speech bubble) → `src/assets/agent-mascot.png`:
    the button in the agent panel on Explore My Stats that opens Bazz the book agent; on hover/focus it waves with
    `design/agent_mascot_wave2.png` → `src/assets/agent-mascot-wave.png` (same frame, arm raised differently),
    taking turns so it keeps waving
  - waving (`components/WavingMascot.jsx`, owner 2026-12-19): the reading mascot on the Market banner and the About page
    waves while the mouse is over it. Only the raised arm is cut from `agent_mascot_wave.png` / `agent_mascot_wave2.png`
    (`src/assets/mascot-arm-a.png`, `-b.png`), without the "find me a book" bubble, which belongs to Bazz.
- **Top bar** (owner, 2026-12-25): Market (a word), then icons: the person, messages, alerts bell. Their names stay as tooltips
  and for screen readers. The person opens a menu (`components/ProfileMenu.jsx`): picture, name and email (→ my profile), the
  language, Log out. The number of new messages / alerts is a gold circle on the icon's corner (`.with-count`).
  Settings on the profile is a gear.
- **Profile picture**: `design/profile_pic.jpeg` (round orange face in a green ring) → cut to a transparent circle,
  `src/assets/profile-pic.png` (240px): next to the name on my profile and on public profiles,
  when the reader has no picture of their own.
- **Logo = `components/Wordmark.jsx`**: the word "BookBazz" (Lilita One) with the mascot **sitting on top of the first
  "o", its back towards the "B", feet hanging over the "o"** (owner's pictures). Positioned in em (measured from the font:
  top of "o" = 0.73em above the text box bottom; image height 1.045em, bottom 0.592em, left -0.09em = feet 0.1em into
  the "o", shadow below them), so it scales with font size.
  Two placements: `placement="seat"` (landing page, mascot on the "o") and `placement="end"` (top bar: the clean
  standalone reading mascot right after "BookBazz", feet on the baseline, no pose swap).
  `hiding` prop swaps to the hiding pose (both images stacked; instant swap, **no fade**). **Landing page: the mascot
  hides its face while the password box is focused (typing) or hovered.**
  History: original jpeg -> SVG bookworm -> SVG fluffy reader -> owner's drawing (2026-12-14) -> owner's logo pictures
  with hanging legs, shading and shadows (final, 2026-12-15).
- **Font reference**: `design/font1.jpeg` — **"Ellak"** by Ideal Eksis, a chunky hand-drawn all-caps display font.
  It is a **commercial font** — only use it if the owner has a license file. Fallback for headings:
  a free Google Font with a similar feel (e.g. *Lilita One* or *Luckiest Guy*); body text: a readable sans (e.g. *Nunito*).
  Use the display font for logo/headings only.
- **Calm bookshop look (owner, 2026-12-19; on `main` and live, the earlier cartoon look is kept in the branch `original-design`)** — after
  `design/desgin_idea2.jpg`, look only, no features changed. Tokens in `frontend/src/styles/global.css`:
  - Green `#14382f` (headings, main buttons, top bar, stats strip, Market banner, footer, login side), hover `#23594a`, mint `#eaf3ee`
    (quiet surfaces), page `#fdfcf9`, white cards, gold `#eeb044` (the accent: badges, the tabs' dot line; TRADE is orange `#ec9b36`).
  - Thin 1px lines (`--line`; `--line-control` for inputs/buttons, 3:1), soft shadows (`--shadow`, `--shadow-lg`).
    Corners: `--radius` 10px (panels), `--radius-sm` 6px (controls), 3px covers; **no pill shapes** (owner).
  - Fonts, self-hosted via `@fontsource`: headings **Frank Ruhl Libre** (Latin + Hebrew; Lora for Cyrillic), text
    **Rubik**, **Lilita One only in the wordmark** (the mascot's seat is measured from it). "Bazz" in the logo is gold.
  - Prices are plain bold figures (`.price`), in ₪ (`formatPrice` in `src/lib/labels.js`). No price stickers.
  - `components/Icon.jsx` = all small line icons (no emoji or ✕ ← → characters as icons);
    `components/BookStack.jsx` = the drawn pile of books (Market banner, under the mascot).
  - **The shelf** (2026-12-19): `components/Bookshelf.jsx` (login page: a drawn row of books, edge to edge; books near the
    mouse slide up; a low still shelf on phones) and readers' pages (`.book-grid.on-shelves`: a green shelf line under
    every row of covers, no boxes). The **Market keeps a box around each listing** (owner). CSS: `styles/bookshelf.css`.
  - `components/Footer.jsx`: small green bar (owner): logo, links in 3 tight columns, "© <year> BookBazz™ by Nitush". The idea of
    the site and the sources (GitHub, Open Library, OpenStreetMap) are on `/about` (`pages/About.jsx`). Only true
    information: no invented contact details, policies or social links.
  - Motion: short (≤ 0.25s) and only for feedback; `prefers-reduced-motion` respected.
  Sentence-case headings, no all-caps labels. Page CSS files are imported after `global.css` (see `main.jsx`).
- **Screen sizes (owner, 2026-12-17)**: checked at 360/390/430 (phones), 768 (tablet), 1024/1366 (laptops),
  1920 and 2560 (monitors), both languages, no sideways scrolling on any page. Layout widths are in **rem**
  (`--page: 73.75rem`, cards, sidebar, panels), and big monitors raise the base text size (`html` font-size 17px at
  ≥1600, 19px at ≥1880, 22px at ≥2300), so the whole site grows like a zoom instead of sitting in a strip; phones to
  laptops keep 16px. Listing page: photo column `min(26rem, 44%)`; ≤640px one column with a smaller centred photo
  (title + price on the first screen). Market tools get their own row ≤480px. Login page ≤860px: the language
  button sits in the top corner of the green area (it used to overlap the login card on phones). New fixed widths: use rem, not px
  (borders, shadows, icons may stay px). Bundle book rows use `<bdi>` for the title (an LTR `<li>` in a Hebrew page
  pushed its number off the screen).
  **2026-12-19:** `styles/responsive.css` (imported last in `main.jsx`) holds the device rules: fingers
  (`pointer: coarse` → tap targets about 44px), phones held sideways (low top bar, one-line Market banner, login form beside the
  green area), 320px phones. The compact phone top bar starts at ≤580px. 4K without scaling (≥3200px wide and
  ≥1500px high) uses a 32px base. Covers, icons and the mascot are sized in rem too (the `size` props are px at 16px text).

---

## 10. Conventions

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
  A Hebrew text about a person uses `{ m, f }` and the right gender (4.8), never "x/y".
- **Lint/format before pushing** (CI fails otherwise): backend `ruff check .` + `black .`; frontend `npm test`
  + `npm run lint` + `npm run format`. Line length 120 everywhere. `react-hooks/set-state-in-effect` is off (our data-loading
  effects reset loading/error state on purpose).
- Commits: small, descriptive, present tense ("Add listing photo validation"). Every push to `main` goes live
  once CI passes (Render waits for it: `autoDeployTrigger: checksPass`), so do bigger changes on a branch first.
- Never commit: `.env`, `db.sqlite3`, `media/`, `node_modules/`, `venv/`, `__pycache__/`, `dist/`.
- Owner is on **Windows** (PowerShell) — give Windows commands (`py`, `.\venv\Scripts\activate`).

---

## 11. Local development (target commands)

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

## 12. Roadmap / status

- [x] **Step 1** — Check Git/Python/Node, create public GitHub repo, first push
- [x] **Step 2** — Django project skeleton, custom User (email login), JWT auth endpoints (register/login/refresh/me), 8 tests, `.gitignore`, README
- [x] **Step 3** — Books app: Genre (24 seeded via migrations, Manga added in 0009, Fiction in 0010), Listing, ListingPhoto, BundleItem; add/edit/delete listing,
  photos (1–10, add/remove endpoints), bundles (`bundle_items` JSON, ≥2), libraries + A–Z sorting; 28 tests (36 total)
- [x] **Step 4** — `books/services.py`: close (Sold/Bought + final price), reopen (undo), user stats;
  `POST /api/listings/{id}/close/`, `/reopen/`, `GET /api/profile/stats/`; closed listings can't be edited; 14 tests (50 total)
- [x] **Step 5** — `GET /api/market/` (`MarketView`, `books/filters.py`): search incl. bundle items (bundle once),
  filters language/condition/genre (multi-value), is_bundle, min/max price; ordering price/-price/newest (+ id tiebreak);
  30/page; compact `MarketListingSerializer` (cover photo); no N+1; 18 tests (68 total)
- [x] **Step 6** — `GET /api/isbn/<isbn>/` (`books/isbn.py`): ISBN-10/13 checksum validation, Open Library Books API
  (`jscmd=data`, stdlib urllib, 6 s timeout, User-Agent), subjects → our genres by keyword, cached 24 h;
  400 invalid / 404 not found / 503 Open Library down; tests mock the HTTP call; max 3 genres ranked by subject hits; 20 tests (88 total)
- [x] **Step 7** — `chat` app: Conversation / Participant (hidden, cleared_at, last_read_at) / Message models;
  REST (start-or-reuse chat from listing, list with unread + last message in constant queries, messages paging
  `?before=`, text + photo, delete-for-me, read); Channels + Daphne, JWT WebSocket middleware (`?token=`),
  one socket per user (`user_<id>` group), broadcast after commit; Redis layer if `REDIS_URL`; 23 tests (111 total)
- [x] **Step 8** — TRADE: `TradeRequest` model (DB constraint: one open trade per chat; `seller_listing` snapshot),
  `chat/trades.py` (find_matches, start/respond/select/confirm/cancel with row lock + who/status checks),
  `/api/conversations/<id>/trade/`, `/api/trades/...`; `active_trade` on conversations; live `{"type":"trade"}` WS event;
  400 wrong state / 403 not your turn; matches inside bundles (`match_details`); 34 tests (145 total)
  + public profiles/libraries (`UserLibraryView`, `PublicProfileView`); 7 tests (152 total)
- [x] **Step 9** — React frontend (in parts)
  - [x] **Part 1** — Vite + React 19 app (`frontend/`): axios client with JWT refresh-and-retry (`src/api/client.js`),
    `AuthContext`, protected routes, top bar; Landing (log in / sign up), Market (search-as-you-type, filters in URL,
    sort, 30/page), listing page (gallery, bundle contents, "Message <seller>"), public profile (`/users/:id`,
    Selling / Wishlist tabs + sort); mascot + `Wordmark` logo (owner's drawing, `src/assets/mascot.png`);
    `seed_demo` command (4 demo readers, 22 listings, generated text-free covers)
  - [x] **Part 2** — My profile (`pages/Profile.jsx`): stats panel, Selling / Wishlist tabs, For sale|Sold (Still
    wanted|Bought) filter, A–Z sort, management rows with Sold/Bought (final-price modal), Reopen, Edit, Delete (confirm
    modal), toasts. `pages/ListingForm.jsx` = add (`/profile/add?library=`) + edit (`/listings/:id/edit`): library +
    single/bundle choice, bundle book rows, genre chips, photos with previews (1–10, 5 MB, first = cover; on edit
    photos upload/delete immediately), client-side validation. `components/IsbnScanner.jsx` (lazy-loaded, html5-qrcode
    EAN-13): camera scan, upload a photo of the barcode, or type the ISBN → `/api/isbn/` fills title/author/genres/ISBN.
    `components/Modal.jsx` (native `<dialog>`). On phones ≤480px "Log out" moves from the top bar to the profile page.
  - [x] **Part 3** — `realtime/RealtimeContext.jsx`: one WebSocket per user (auto-reconnect with back-off, token
    refresh on close 4001, ping every 25 s), `useRealtime(handler)`, live unread badge on "Messages"; the open chat is
    marked read as messages arrive. `pages/Messages.jsx` = chat list + chat (`/messages/:id`; one column on phones).
    `components/chat/ChatView.jsx`: header (other user → profile, book → listing, **TRADE** button), trade status bar
    with Cancel, timeline (load earlier, auto-scroll), composer (Enter sends, photo from device/camera, 5 MB),
    delete chat (confirm). `components/chat/MessageItem.jsx`: bubbles, system notes, trade cards — Yes/No, Choose
    (with "Found in a bundle" tag), Approve/Reject buttons appear only on the current step for the user whose turn it is.
    Backend: the user who makes a trade move has its message marked read (`trades._done_by`); 1 test (155 total).
    Tested live with two browsers (Daniel ↔ Noa: message, photo, TRADE → Sapiens → confirmed, delete chat).
- [x] **Step 9b** (owner's additions) — `ai` app (`gemini.py` REST client, `agent.py` tool-calling agent + validation +
  built-in fallback, `details.py`), `/api/agent/suggest/`, `/api/isbn/<isbn>/details/`, Google Books backup in
  `books/isbn.py`, `PickupCity` + `users/places.py` (Nominatim proxy, cache, 1 req/s) + Market `near_*` filter,
  `/api/profile/insights/`; seed: pickup cities, Noa's sold/bought history, 4 demo chats at different TRADE steps.
  Frontend: `pages/ExploreStats.jsx` (+ `styles/stats.css`), `components/BookAgent.jsx`, `StatsBar.jsx`,
  `CityPicker.jsx`, `PickupCities.jsx`; Market "Near a city"; ISBN fills Details.
  + Open Library covers for wishlist books (`books/covers.py`, `Listing.cover_url`, `components/BookCover.jsx`),
  numbered pagination, shared `backend/conftest.py` (fresh cache per test, no real cover lookups). 207 tests.
- [x] **Step 10** — `backend/pyproject.toml` (ruff: E/W/F/I/B/UP/DJ/SIM/C4; black), `requirements-dev.txt`;
  ESLint 9 + react-hooks + Prettier (`npm run lint`, `format`, `format:check`); whole codebase formatted, lint clean
  (fixed: duplicate `price`/`condition` keys in the edit form, a ref written during render, `raise … from e`);
  `.github/workflows/ci.yml`; `docs/api.md` (full API reference, moved out of the README); README: CI badge,
  feature list, dev setup + code-quality commands. 219 tests.
- [x] **Step 11 (code)** — production settings (WhiteNoise, Cloudinary storage, Render hosts, proxy HTTPS, console
  logging), `config/websocket.py`, `render.yaml`, Postgres row-lock fix, CI on PostgreSQL, README deploy guide;
  tested locally in production mode (PostgreSQL 16 + Redis + DEBUG=False + built frontend on another origin). 233 tests.
- [x] **Step 12** (owner's addition) — English / Hebrew site (4.8): `src/i18n` (+ `he.js`, 386 texts,
  `scripts/i18n-check.mjs`), `LanguageSwitch.jsx`, `chat/systemText.js`, RTL CSS; backend `LocaleMiddleware`,
  `locale/he` (124 texts), `scripts/compile_translations.py`, trade notes with `event`/`values`, Gemini
  `reply_language`, Nominatim in the site language; `config/tests/test_i18n.py`. 252 tests.
  + gender for Hebrew grammar (`User.gender`, `GenderChoice`/`GenderSetting`, `{m, f}` entries), 255 tests.
  + search that ignores capitals/accents/symbols (`books/text.py`, `Listing.search_text`), 268 tests.
- [x] **Step 13** (owner's additions) — Try the demo (`/api/auth/demo/`), `ServerWaking`, wishlist alerts
  (`WishlistAlert`, `books/alerts.py`, `/api/alerts/`, `AlertsBell.jsx`, WS `alert`), phone top bar. 286 tests.
  + delete alerts (✕ / Clear all, `dismissed_at`), 290 tests.
- [x] **Step 14** (owner's additions) — new design (section 9), About page + footer, wishlist books in several languages
  (`WishTranslation`, `books/wishes.py`), Manga genre, waving mascots; merged into `main`. 311 tests.
- [x] **Step 11 (deploy)** — Neon (Frankfurt) + Cloudinary + Render Blueprint created by the owner; live at
  https://bookbazz.onrender.com (API https://bookbazz-api.onrender.com). First deploy failed: CLOUDINARY_URL still had
  Cloudinary's `<your_api_key>` placeholders → seed_demo's photo upload was refused; fixed in Render's Environment tab.
- [x] **Step 15** — **Forgot password** (4.1): `users/passwords.py`, `pages/Passwords.jsx`, tests in both. 463 tests + 89 frontend.
- [x] **Step 16** — **Block and report** (4.10): `safety` app, `components/Safety.jsx`, `tests/safety.test.jsx`. 357 tests.
- [x] **Step 17** — **Photo of a shelf, turn 1** (4.7): `ai/shelf.py`, `ShelfReader.jsx`, `tests/shelf.test.jsx`. 378 tests + 55 frontend.
- [x] **Step 18** — **Photo of a shelf, turn 2** (4.7): drafts (`books/drafts.py`, migration 0012), `ShelfList.jsx`, the
  Drafts tab. Measured (`docs/spiral/turn-2.md`, section 8); one listing by hand takes about 40 s, 15 drafts from a photo under a minute. 406 tests + 68 frontend.
- [x] **Step 19** — **Photo of a shelf, turn 3** (4.7): edit and publish drafts one after the other, `POST /publish/`,
  `tests/draft.test.jsx`. 437 tests + 82 frontend. Measured (`docs/spiral/turn-3.md`, section 8):
  5 books in 2:40 from pressing Add a bookshelf, 3:05 by hand, no mistakes; the target of two thirds was missed.
- [x] **Step 20** — **Profile picture** (4.2): `users/pictures.py`, `PictureEditor.jsx`, `ProfilePicture.jsx`. 479 tests + 96 frontend.
- [x] **Step 21** — **Settings** (4.2): `users/accounts.py`, `pages/Settings.jsx`, tests in both. 489 tests + 104 frontend.
- [x] **Step 22** — **Ten security and bug fixes** (4.11): `config/photos.py`, `config/visitors.py`, `users/logins.py`. The tests use a quick
  password hasher (`conftest.py`): 43 seconds instead of 10 minutes in parallel. 514 tests + 107 frontend.
- [x] **Step 23** — **Icons in the top bar and the profile menu** (section 9): `ProfileMenu.jsx`, `tests/profile-menu.test.jsx`. 514 tests + 112 frontend.
- [x] **Step 24** — **Before handing in**: the definition of done checked on the live site with two accounts (2026-12-26), a new clone
  run from the README, the documents brought up to date.
- [x] **Step 25** — **Correct or delete a sold / bought book** in My Stats (4.5), Add a book before Add a bookshelf, Add a book in
  Drafts (4.7). 527 tests + 119 frontend.

**Environment facts (fill in):**
- GitHub username: `anitapek3r`
- Repo URL: https://github.com/anitapek3r/BookBazz (public, branch `main`)
- Local folder: `C:\Users\qaz\Desktop\BookBazz` (Windows, uses `cmd`/PowerShell)
- git 2.52.0 / Python 3.14.1 / Node 26.15.0
- Live URL: https://bookbazz.onrender.com (API: https://bookbazz-api.onrender.com; Render free, sleeps after 15 min)
