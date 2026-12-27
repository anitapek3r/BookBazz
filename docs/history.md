# BookBazz: what was built, step by step

The finished steps, oldest first, with the number of tests after each. What comes next is in [`roadmap.md`](roadmap.md), and the
reasons are in [`decisions.md`](decisions.md). Numbers in brackets, such as (4.2), are parts of [`features.md`](features.md);
"section 9" is [`design.md`](design.md).

- [x] **Step 1** — Check Git/Python/Node, create public GitHub repo, first push
- [x] **Step 2** — Django project skeleton, custom User (email login), JWT auth endpoints (register/login/refresh/me), 8 tests, `.gitignore`, README
- [x] **Step 3** — Books app: Genre (23 seeded via migrations, Manga added in 0009, Fiction in 0010: 25), Listing, ListingPhoto, BundleItem; add/edit/delete listing,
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
- [x] **Step 26** — **Traded instead of a price** (4.5; migration 0013), `docs/spec.md` and `docs/decisions.md`. 532 tests + 120 frontend.
- [x] **Step 27** — **A second check of everything** (4.11): limits on new books, photos and ISBN lookups, reported photos stay for the
  moderators, rotating keeps a photo's colours, HTTPS only (HSTS), a few messages that were missing in Hebrew. 537 tests + 121 frontend.
- [x] **Step 28** — **The film "How BookBazz works"** (4.1): `src/intro/`, `tests/intro.test.jsx`. 537 tests + 128 frontend.
- [x] **Step 29** — **A voice and music for the film** (4.1): `src/intro/voice.js`, `music.js`. 537 tests + 137 frontend.
- [x] **Step 30** — **The new About page** (section 9): `pages/About.jsx`, `lib/scrollReveal.js`, `tests/about.test.jsx`, and *Contact us* by email: `users/contact.py`,
  `ContactDialog.jsx`. 549 tests + 143 frontend.
- [x] **Step 31** — **A short `CLAUDE.md`**: from 826 lines to under 300; the details moved to `features.md`, `data-model.md`, `design.md` and this file.
