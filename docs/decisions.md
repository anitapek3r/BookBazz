# BookBazz: decisions

What was decided, when and why, newest first. "Owner" marks what the student decided; the rest are technical choices made while
building. Numbers in brackets, such as (4.2), are parts of [`features.md`](features.md), and section 9 is [`design.md`](design.md). The short version of the most
important technical choices is in [`architecture.md`](architecture.md#decisions-worth-knowing).

- 2026-12-27: owner — **a short `CLAUDE.md`**: the agent reads it at the start of every session, so it keeps only the rules, the structure and
  the commands. The details moved to `features.md`, `data-model.md`, `design.md` and `history.md`, read only when a task needs them.
- 2026-12-27: owner — **a longer About page that uncovers itself while scrolling**, after a component from 21st.dev, rewritten with our
  own CSS and a small hook instead of Tailwind and an animation library. *Contact us* sends an email through
  the server, which is the only one that knows my address (an environment variable, because this repository is public).
- 2026-12-27: owner — **quiet music under the whole film**, a soft electronic beat that goes down when he speaks. The tune is written in code and the browser plays it, so there is no
  file to download and no licence to ask for.
- 2026-12-26: owner — **a voice for the film**, one recording for each language, made with ElevenLabs. Cut into sentences that each
  start when their words are on the screen, so the voice stays in time after a pause or a jump. About 700 KB, only the reader's
  language, and only when the film opens. Everything it says is also written, so the film works without sound.
- 2026-12-26: owner — **a short film about the site** in a pop-up (buy, chat, TRADE, Bazz), in the site's colours. Drawn by the
  browser instead of a video file: a few KB, sharp on every screen, and the same film in English and Hebrew.
- 2026-12-26: **Limits on new books (60 an hour), photos (300 an hour) and ISBN lookups (30 a minute)**: everyone can enter the
  demo account, so without them one visitor could fill the free photo storage. **What was reported stays for the moderators**:
  if the owner changes or removes the photos of a reported book, or a reported profile picture, the old files are kept.
- 2026-12-26: owner — **a traded book is marked as traded** instead of being given a price. It counts as a book sold / bought, but
  as 0 in the money, so the totals show only real money. A flag on the listing (`Listing.traded`), not a new status: everything
  that asks for SOLD or BOUGHT keeps working.
- 2026-12-26: owner — the final price of a sold / bought book can be **corrected**, and the book **deleted**, in My Stats. The date of
  the deal stays. *Add a book* in Drafts saves a book by hand as a draft.
- 2026-12-26: the specification (`docs/spec.md`) and this log got files of their own, so they are easy to find.
- 2026-12-25: owner — **icons in the top bar**, and a menu under the person with the name, the language and Log out: the bar was
  crowded. A page's button filled with orange was tried and dropped. The Market is called מרקט in Hebrew.
- 2026-12-24: **protection against abuse** (4.11), after a check of the whole site: photos are always written again, and passwords,
  sign-ups, messages and the AI have limits.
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
