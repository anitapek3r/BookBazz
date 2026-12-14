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
| Database | **SQLite** in dev, **PostgreSQL** in production (`dj-database-url`) |
| Images | `ImageField`; **Cloudinary** storage in production (`django-cloudinary-storage`), local `media/` in dev |
| Config | Environment variables (`.env`, loaded with `django-environ`); never commit secrets |
| Filtering | `django-filter` + DRF `SearchFilter` / `OrderingFilter` |
| CORS | `django-cors-headers` |
| Frontend | **React + Vite** (JavaScript), `react-router-dom`, `axios` |
| Barcode scanner | `html5-qrcode` (camera, EAN-13) → ISBN → backend `/api/isbn/` → **Open Library Books API** (`/api/books?bibkeys=ISBN:…&jscmd=data`) |
| Tests | `pytest` + `pytest-django` (backend), Vitest (frontend, optional) |
| Lint/format | `ruff` + `black` (Python), ESLint + Prettier (JS) |
| Hosting | **Render** (free tier): Django web service + PostgreSQL + Redis; React built as a static site |
| Version control | Git + GitHub, public repo `bookbazz`, branch `main` |

---

## 3. Repository layout (target)

```
bookbazz/
├── CLAUDE.md
├── README.md                 # setup + run + demo accounts + live link (for the professor)
├── .gitignore
├── docs/
│   ├── BookBazzInfo.txt      # original spec
│   └── api.md                # endpoint reference
├── design/
│   ├── logo_mascot.jpeg
│   └── font1.jpeg            # font reference sheet ("Ellak")
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/               # Django project: settings, urls, asgi, wsgi
│   ├── users/                # custom User, register/login/me, profile stats
│   ├── books/                # Listing, Photo, BundleItem, Genre; libraries + market
│   └── chat/                 # Conversation, Message, TradeRequest; REST + WebSocket consumers
└── frontend/
    ├── package.json
    ├── .env.example          # VITE_API_URL, VITE_WS_URL
    └── src/
        ├── api/              # axios client + JWT refresh interceptor
        ├── pages/            # Landing (login/signup), Profile, Market, Messages
        ├── components/
        └── styles/
```

---

## 4. Features (from the spec)

### 4.1 Login / Sign Up (landing page)
- First page a visitor sees. BookBazz logo + short intro paragraph about the platform.
- Sign Up and Log In with **email + password**. Logged-in users are redirected to the Market/Profile.

### 4.2 Profile
- **Two libraries**: **Selling Library** (books I sell) and **Buying Library** (my wishlist).
- **Add Book**: user chooses the target library, then fills **required** fields:
  Title, Author, Condition, Language, Genre(s), Price, Photos (**min 1, max 10**).
  Optional: Details (free text).
- **ISBN barcode scanner**: scan with device camera → look up ISBN → pre-fill title/author (and genre if available).
- **Bundle upload**: several books listed as one set (e.g. a full series), **cannot be bought separately**.
  Choosing "Bundle" asks for **Series Name** + the list of individual titles in it.
- **Library management**: open the full Selling or Buying library, sort **A–Z by Title or by Author**, delete listings.
- **Transactions**: mark a book as **Sold** (selling library) or **Bought** (buying library) and record the **final price**.
- **Stats dashboard** (auto-calculated):
  total money spent, total money earned, number of books bought, number of books sold, top favorite genre.

### 4.3 Book Market
- All **active** listings from the **Selling** libraries of all users (books + bundles).
- **30 listings per page.**
- Search by **Book Title, Series Title, Author Name** — including titles/authors of books **inside bundles**
  (the bundle is returned as one result).
- Filters: **Language** (English, Hebrew, Russian, Other), **Genre**, **Condition**, **Bundles** (only bundles / exclude bundles).
- Sort by **price** low→high, high→low.
- From a listing, a user can **message the seller** (opens/creates a conversation linked to that listing).

### 4.4 Messages
- Conversation list with all active chats; a user can **delete a chat** (hides it for that user only).
- Text messages + **photos** (upload from device or take with camera — `<input type="file" accept="image/*" capture>`).
- Realtime via WebSocket.
- **TRADE workflow (core feature)** — see section 6.

---

## 5. Data model (planned)

```
User (custom, AbstractUser, USERNAME_FIELD = "email")
  email (unique), display_name, password (hashed), date_joined

Genre
  name (unique)                       # seeded fixed list

Listing                               # one row per book OR bundle
  owner          FK User
  library        "SELL" | "BUY"
  is_bundle      bool
  title          str                  # for bundles = series name
  author         str
  condition      "NEW" | "LIKE_NEW" | "VERY_GOOD" | "GOOD" | "ACCEPTABLE"
  language       "EN" | "HE" | "RU" | "OTHER"
  genres         M2M Genre (≥1)
  price          Decimal(8,2)
  details        text, optional
  isbn           str, optional
  status         "ACTIVE" | "SOLD" | "BOUGHT"
  final_price    Decimal, nullable    # set when marked SOLD/BOUGHT
  closed_at      datetime, nullable
  created_at, updated_at

ListingPhoto
  listing FK Listing, image, position  # 1..10 per listing (validated in serializer)

BundleItem
  listing FK Listing (is_bundle=True), title, author (optional), position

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
     matched on normalized **title** (case-insensitive, trimmed, extra spaces collapsed):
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

All transitions are validated **server-side** (correct user, correct current status).
Each transition is a REST endpoint; after saving, the server broadcasts the new message over the
participants' `user_<id>` WebSocket groups (after DB commit) so both users see it instantly.
Confirming a trade does **not** change any listing's status (decided by owner — the trade may still fall through).
Users mark their own books Sold/Bought manually.

---

## 7. API (planned)

Auth
```
POST /api/auth/register/          {email, display_name, password}
POST /api/auth/login/             {email, password} -> {access, refresh}
POST /api/auth/refresh/           {refresh} -> {access}
GET  /api/auth/me/
```
Profile & libraries
```
GET    /api/profile/stats/                       money_earned, money_spent, books_sold, books_bought, top_genre,
                                                 active_selling, active_wishlist
GET    /api/listings/?library=SELL|BUY&status=&ordering=title|-title|author|-author|newest   (only MY listings)
POST   /api/listings/                            multipart (fields + uploaded_photos[] + bundle_items JSON string)
POST   /api/listings/{id}/photos/                {image}  (max 10)
DELETE /api/listings/{id}/photos/{photo_id}/     (min 1 must remain)
GET    /api/listings/{id}/
PATCH  /api/listings/{id}/
DELETE /api/listings/{id}/
POST   /api/listings/{id}/close/                 {final_price} -> SOLD (SELL) or BOUGHT (BUY)
POST   /api/listings/{id}/reopen/                undo Sold/Bought -> ACTIVE (final_price cleared)
GET    /api/isbn/{isbn}/                         Open Library lookup -> {isbn, title, author, authors, genre_ids,
                                                 genre_names, subjects, cover_url, publish_date, number_of_pages}
GET    /api/genres/
```
Public profiles (click a user's name)
```
GET    /api/users/{id}/                          {id, display_name, date_joined, selling_count, wishlist_count}  (no email)
GET    /api/users/{id}/listings/?library=SELL|BUY&ordering=title|-title|author|-author|newest
                                                 their ACTIVE listings, 30/page, market-card format
```
Market
```
GET /api/market/?page=&search=&language=&genre=&condition=&is_bundle=&min_price=&max_price=&ordering=price|-price|newest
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
WS     /ws/chat/?token=<access JWT>          ONE socket per user (group user_<id>), all chats.
                                                 server -> {"type":"message","conversation_id","message"}
                                                           {"type":"trade","conversation_id","trade"}  (every transition)
                                                 client -> {"type":"ping"} -> {"type":"pong"}; close code 4001 = bad/expired token
                                                 Messages are SENT via REST, not the socket.
```
Only owners can edit/delete/close their listings. `library` and `is_bundle` can't change after creation;
`status`/`final_price` are only set via `/close/`. Detail GET: all own listings + anyone's ACTIVE listing
(Selling **and** Buying libraries are public); closed (SOLD/BOUGHT) listings are private to the owner (404).
Market shows only `library=SELL, status=ACTIVE`.

---

## 8. Business rules & stats

- Photos: **every listing** (Selling **and** Buying library) needs **at least 1 and at most 10** photos.
  Images only, max ~5 MB each.
- Price ≥ 0. Genres ≥ 1. Bundle needs a series name + ≥ 2 titles.
- **Money earned** = sum of `final_price` of the user's SELL listings with status SOLD.
- **Money spent** = sum of `final_price` of the user's BUY listings with status BOUGHT.
- **Books sold / bought** = count of books in those listings, where **a bundle counts as the number of
  books inside it** (a single book = 1, a 7-book bundle = 7).
- **Top favorite genre** = most frequent genre across the user's BOUGHT + BUY-library listings (tie → alphabetical).
- **Bundles in the Market**: a bundle is shown as **one card** (one listing). Its detail page lists every book inside it.
  **Search also matches the books inside a bundle**: searching for a title or author that is, e.g., the 2nd book of a
  bundle returns the bundle. (Search fields: `title`, `author`, `bundle_items__title`, `bundle_items__author`;
  use `.distinct()` so the bundle appears once.)
- **Sold / Bought is manual only.** Nothing (not a confirmed trade, not a chat) changes a listing's status
  automatically — the deal may still be cancelled. Only the listing's owner presses **Sold** / **Bought**
  on their own listing and enters the final price.
- Market pagination: `PageNumberPagination`, `page_size = 30`.
- Hebrew text: render user content with `dir="auto"` so Hebrew titles display right-to-left.
- Note: SQLite's case-insensitive search only folds ASCII (Russian `Война` ≠ `война` locally); PostgreSQL in production handles it.

### Decisions log
- 2026-12-14: frontend part 3 — trade buttons live inside the trade cards of the chat (current step only) plus a
  yellow "Trade in progress" bar with Cancel; after a finished trade the TRADE button is available again.
- 2026-12-14: owner — when the mascot hides its face only the pose may change, not the colour: both poses flattened
  to identical flat colours, fade removed.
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

- **Mascot / logo**: the **owner's own drawings**, used exactly as drawn, in two poses that share one frame:
  - `reading` — `design/mascot_original.jpg` → `frontend/src/assets/mascot.webp` (looks at you, holds a closed book)
  - `hiding` — `design/mascot_hiding.png` → `frontend/src/assets/mascot-hiding.webp` (hides its face behind an open book)
  Colours (owner's choice): fur **#F5A04A** (mascot orange), outline **#1A1A1A** (ink, like the rest of the UI),
  book #FFFDF4 — both poses recoloured from the drawings' original orange/red and **flattened to exactly these 3
  colours** (the drawings' shading removed; only edge anti-aliasing kept), so the two poses are identical in colour.
  Cut out of the dark backgrounds, transparent, 360px wide, lossless WebP (~48 KB each). `components/Mascot.jsx` is an `<img>` with `pose`.
  Favicons: `public/favicon.png` (64px), `public/apple-touch-icon.png` (180px).
- **Logo = `components/Wordmark.jsx`**: the word "BookBazz" (Lilita One) with the mascot **sitting on top of the first
  "o", its back towards the "B"** (owner's request). Positioned in em (measured from the font: top of "o" = 0.73em above
  the text box bottom; mascot at bottom 0.76em / left -0.12em = a hair above the "o"), so it scales with font size.
  Two placements: `placement="seat"` (landing page, mascot on the "o") and `placement="end"` (top bar, mascot
  standing right after "BookBazz", feet on the baseline).
  `hiding` prop swaps to the hiding pose (both images stacked; instant swap, **no fade**, only the pose changes). **Landing page: the mascot hides
  its face while the password box is focused (typing) or hovered.**
  History: original jpeg -> SVG bookworm -> SVG fluffy reader -> owner's drawing (final, 2026-12-14).
- **Font reference**: `design/font1.jpeg` — **"Ellak"** by Ideal Eksis, a chunky hand-drawn all-caps display font.
  It is a **commercial font** — only use it if the owner has a license file. Fallback for headings:
  a free Google Font with a similar feel (e.g. *Lilita One* or *Luckiest Guy*); body text: a readable sans (e.g. *Nunito*).
  Use the display font for logo/headings only.
- **Palette (taken from the references)**:
  - Green `#2F8A43` (primary), dark green `#1E5E34`
  - Cream `#F2F0C4` (background / text on green)
  - Yellow `#F7C51E` (accents, buttons)
  - Mascot orange `#F5A04A`, outline black `#1A1A1A`
- Friendly, playful, rounded UI; mobile-friendly (the scanner and chat camera are used on phones).
- **Implemented (frontend):** tokens in `frontend/src/styles/global.css`. Fonts are self-hosted via `@fontsource`
  (Lilita One for logo/headings, Rubik for body — Rubik has Hebrew + Cyrillic). Corners: `--radius` 10px (panels), `--radius-sm` 6px (buttons, inputs, tabs, stickers, badges) — **no pill shapes**
  (owner asked for less rounded). Signature elements: 2px ink outlines,
  hard offset shadow (`--pop`) only on pressable things, **yellow rotated price stickers** on every book,
  book-shaped covers (squarer spine side). Prices shown in ₪ (`formatPrice` in `src/lib/labels.js`).
  Sentence-case headings, no all-caps labels. Page CSS files are imported after `global.css` (see `main.jsx`).

---

## 10. Conventions

- Backend apps: `users`, `books`, `chat`. Business logic (matching, stats, trade transitions) lives in
  `services.py` per app (and `chat/trades.py`, `books/isbn.py`), not in views — keeps it testable.
- Every API view has permission classes; default `IsAuthenticated`, except register/login.
- In DEBUG, SessionAuthentication is also on (log in at /admin/, then browse the API); production = JWT only.
- Write tests for: auth, listing validation, market filters/pagination, stats, **every trade transition**.
- Commits: small, descriptive, present tense ("Add listing photo validation"). Push to `main` after each step.
- Never commit: `.env`, `db.sqlite3`, `media/`, `node_modules/`, `venv/`, `__pycache__/`, `dist/`.
- Owner is on **Windows** (PowerShell) — give Windows commands (`py`, `.\venv\Scripts\activate`).

---

## 11. Local development (target commands)

```powershell
# backend
cd backend
py -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_demo        # demo readers + books (password bookbazz-demo); --reset to recreate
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
- [x] **Step 3** — Books app: Genre (23 seeded via migration), Listing, ListingPhoto, BundleItem; add/edit/delete listing,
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
    Selling / Wishlist tabs + sort); mascot + `Wordmark` logo (owner's drawing, `src/assets/mascot.webp`);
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
- [ ] Step 10 — Seed/demo data, tests, lint
- [ ] Step 11 — Deploy to Render (Postgres, Redis, Cloudinary), put live link + demo accounts in README

**Environment facts (fill in):**
- GitHub username: `anitapek3r`
- Repo URL: https://github.com/anitapek3r/BookBazz (public, branch `main`)
- Local folder: `C:\Users\qaz\Desktop\BookBazz` (Windows, uses `cmd`/PowerShell)
- git 2.52.0 / Python 3.14.1 / Node 26.15.0
- Live URL: _TBD_
