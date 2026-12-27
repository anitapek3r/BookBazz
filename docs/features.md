# BookBazz: how each feature works

Notes for whoever changes a feature: what it does, how it was built and why. What the site does for a reader, page by page, is
in [`spec.md`](spec.md). When a feature changes, change its part here in the same commit.

## 4.1 Login / Sign Up (landing page)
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
- **The film "How BookBazz works"** (owner, 2026-12-26; `src/intro/`): 49 seconds in a pop-up: buy, chat, TRADE, Bazz. Not a video
  file: `Film.jsx` draws it, `timeline.js` is its script (one Web Animations track per element, times in ms), so it is small, in
  both languages, and tall on phones. Play / pause, a time line and a button per part. Opens by itself after
  a reader's first login, sign-up or Try the demo in a browser (owner; `IntroAfterLogin.jsx`, `bookbazz.intro.<user id>`), and from *How it works* (an orange button) on the login page and About. With "reduced motion" it
  waits for Play. A voice reads it in both languages (`voice-en.mp3`, `voice-he.mp3`, made by the owner with ElevenLabs): `voice.js` plays each sentence at
  its own time (Web Audio), so when a scene moves, its sentences move too. Music under all of it (a soft electronic beat, less than half as loud while he speaks): `music.js` holds the notes, a worker turns them into sound when the film opens (no file, no
  copyright). Sound button for both, remembered in the browser (`bookbazz.intro.sound`). The book covers in it are drawn, of old classics. When a feature it shows changes, change the film too.
- **"Waking up the server…"** (`components/ServerWaking.jsx`): `api/client.js` shows it when a request waits > 3.5 s
  and the server hasn't answered anything for 14 min (Render free sleeps after 15) — a slow Gemini answer from an
  awake server doesn't trigger it.

## 4.2 Profile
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

## 4.3 Book Market
- All **active** listings from the **Selling** libraries of all users (books + bundles).
- **28 listings per page** (7 full rows of 4; was 30).
- Search by **Book Title, Series Title, Author Name** — including titles/authors of books **inside bundles**
  (the bundle is returned as one result). Capitals, accents, Hebrew vowel points, spaces and symbols are ignored
  (`books/text.py`): "JRR tolkien" finds "J.R.R. Tolkien"; text is always shown as typed.
- Filters: **Language** (English, Hebrew, Russian, Other), **Genre**, **Condition**, **Bundles** (only bundles / exclude bundles).
- Sort by **price** low→high, high→low.
- From a listing, a user can **message the seller** (opens/creates a conversation linked to that listing).

## 4.4 Messages
- Conversation list with all active chats; a user can **delete a chat** (hides it for that user only).
- Text messages + **photos** (upload from device or take with camera — `<input type="file" accept="image/*" capture>`).
- Realtime via WebSocket.
- **TRADE workflow (core feature)** — see the TRADE workflow in [`CLAUDE.md`](../CLAUDE.md).

## 4.5 Explore My Stats (owner's addition, 2026-12-15)
- Small **"Explore My Stats"** button under the name on my profile → `/profile/stats`. The profile header shows only
  the mascot + name; the stats bar moved to this page.
- Stats bar, **"Genres you've bought"** chart (books per genre, bundle = N) and next to it the **agent panel**,
  **history** tabs Bought / Sold / Removed (by a moderator) (final price + date, newest first, **10 per page**, numbered pages). Bought and Sold books have *Edit price* and *Delete*
  (owner, 2026-12-26; `FinalPriceDialog.jsx`, the same window that marks a book Sold / Bought). Its checkbox
  *I traded this book for another one* (`Listing.traded`) replaces the price: a book in the stats, 0 in the money.
- **Bazz, the AI book agent**: the waving mascot (`design/agent_mascot_wave.png`, "find me a book") sits in its own
  panel next to the genre chart; pressing it opens the chat in that same panel.
  Chat: *Something I'll like* (→ *which genres?* one or more, toggle chips + Next) / *Try a new genre* /
  *Random books* (→ *which genre?* Any genre or one from a list)
  → *which language?* (EN/HE/RU/Other/Any) → up to 3 Market books with reasons → *Show me more* (skips shown ones) /
  *Start over*. Only books for sale right now (`CLAUDE.md`, business rules). Random books need no AI (`agent.random_suggest`).

## 4.6 Pickup cities + "near a city" (owner's addition)
- A seller adds **up to 5 pickup cities** on the profile (OpenStreetMap search, press *Find* — no search-as-you-type,
  Nominatim policy). Shown on the seller's listings ("Pickup: Haifa, Tel Aviv") and public profile.
- Market filter **"Near a city"**: pick a city + 10/25/50/100 km → sellers with any pickup city within that distance.

## 4.7 More AI (owner, 2026-12-21; the ISBN "Details writer" was removed the same day)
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

## 4.8 Site language: English / Hebrew (owner's addition, 2026-12-16)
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
- The logo is always `dir="ltr"`. Hebrew headings: Frank Ruhl Libre ([`design.md`](design.md)). Book covers mirror (spine on the right in Hebrew);
  ← → arrows and slideshow keys/swipes flip; the "2 / 4" counter stays `dir="ltr"`.

## 4.9 Wishlist alerts (owner's addition, 2026-12-17)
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

## 4.10 Block and report (owner, 2026-12-22)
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

## 4.11 Protection against abuse (owner, 2026-12-24)
- **Photos** (`config/photos.py`): books, chat, profile pictures and what the AI gets are always decoded and written again as a new
  JPEG (≤2400 px), so the place where a photo was taken is never stored; over 50 million pixels is refused before decoding.
  A new photo field uses `PhotoField`. Deleting a book deletes its files, unless a report about it is still open;
  then changing or removing its photos (or a reported profile picture) keeps the old files too. A removed book's photos can't be changed.
- **Wrong passwords** (`users/logins.py`, a login backend, so `/admin/` too): 10 per account and address, 50 per address, then
  15 minutes of waiting. Not per account alone: a stranger could lock the owner out.
- **Who is a visitor** (`config/visitors.py`): `CF-Connecting-IP` on Render (Cloudflare refuses requests that bring their own),
  never `X-Forwarded-For`. Limits for people who aren't logged in inherit `VisitorThrottle`, not DRF's `AnonRateThrottle`.
- **Limits**: sign-ups 20/hour, messages 60/min, Bazz 100/day, covers 60/day, the whole site 1000 AI requests/day
  (`AI_REQUESTS_PER_DAY`), 60 new books and 300 photos an hour, 50 books in a bundle, 5000 letters of details. A limit for
  logged-in readers inherits `ReaderThrottle` (`config/visitors.py`). On the shared demo account each address counts
  by itself. Counted in memory, so they start again when the server restarts.
- A new password or a deleted account closes the open chat sockets; the device that changed it reconnects with its new tokens.
- `X-Frame-Options: DENY` for the site is in `render.yaml`. All of it is tried in `config/tests/test_abuse.py`.
