# BookBazz API reference

JSON REST API under `/api/`, plus one WebSocket for live chat. Backend code: `backend/` (Django REST Framework).
In development the base URL is `http://127.0.0.1:8000`.

## Conventions

- **Language**: send `Accept-Language: en` or `he` (the website does, from its language switch). Error messages and
  Bazz's answers come back in that language; anything else falls back to English. Trade notes in chat carry
  `payload.event` + `payload.values` (e.g. `{"event": "declined", "values": {"name": "Noa", "gender": "F"}}`) so each
  reader's browser writes them in its own language; `text` keeps an English version. `gender` is that of `{name}`
  (Hebrew verbs differ: דחתה / דחה).
- **Gender** (`"M"` / `"F"`, `""` = not chosen yet, accounts from before 2026-12-16): asked at sign-up, only for
  Hebrew grammar (אתה / את). It is part of every user summary (`{id, display_name, gender}`) and public profile.

- **Auth**: log in with `POST /api/auth/login/` → `{access, refresh, user}`. Send `Authorization: Bearer <access>` on
  every other request. The access token is short-lived; get a new one with `POST /api/auth/refresh/ {refresh}`
  (the frontend does this automatically in `src/api/client.js`). Everything except register, login, refresh,
  the demo login, the forgotten-password pair, health and the genre list needs a token. A new password ends every login made with the
  old one: both tokens are refused from then on.
- In development (`DEBUG=True`) you can also log in at `/admin/` and browse the API pages in the browser.
- **Errors**: `400` with field errors (`{"price": ["This field is required."]}`) or `{"detail": "..."}`;
  `401` not logged in / expired token; `403` not allowed (e.g. not your turn in a trade); `404` not found
  (also for other people's closed listings); `429` too many requests, always with a `detail` to show (Bazz 10-12/min and 100/day, read a
  cover 6/min and 60/day, a shelf 3/min and 20/day, cover search 30/min, ISBN and city search 30 and 20/min, new books 60/hour, photos
  300/hour, profile pictures 30/hour, chat messages 60/min, reports 20/day, sign-ups
  20/hour per address, password links 20/hour per address and 3/hour per email, 10 wrong passwords on one account or 50 on
  any accounts from one address: wait 15 minutes);
  `503` an outside service (Open Library, OpenStreetMap) is down.
- **Photos** (JPG, PNG, WebP, GIF, BMP or TIFF, max 5 MB and 50 million pixels) are stored as a new JPEG of at most 2400 px,
  without anything else that was in the file, such as the place where it was taken.
- **Pages**: lists come as `{"count", "next", "previous", "results": [...]}` — 28 per page by default
  (`?page=2`; the history allows `?page_size=` up to 28). Chat messages page backwards: `?before=<message id>` →
  `{"results", "has_more"}`.
- **Who** in the tables: *Owner* = the listing's owner, *Participant* = one of the two users in the chat,
  *Seller* / *Buyer* / *Asked user* = that role in the trade.

## Endpoints

| Method | URL | Auth | Description |
|---|---|---|---|
| GET | `/api/health/` | – | Health check |
| POST | `/api/auth/register/` | – | `{email, display_name, gender: M\|F, password}` → user + tokens |
| POST | `/api/auth/login/` | – | `{email, password}` → `{access, refresh, user}` |
| POST | `/api/auth/refresh/` | – | `{refresh}` → new `access` token |
| GET / POST | `/api/auth/demo/` | – | GET `{available}`: is there a demo account? POST → `{access, refresh, user}` of the demo reader (`DEMO_LOGIN_EMAIL`; `""` = off). POST limited to 20/min |
| GET / PATCH | `/api/auth/me/` | Bearer | Current user `{id, email, display_name, gender, picture, is_demo, date_joined}` / change display name or gender (can't be cleared) |
| POST | `/api/auth/me/delete/` | Bearer | Delete my account for good: `{current_password}` → 204. Not for staff or demo readers (403) |
| POST | `/api/auth/password/change/` | Bearer | `{current_password, password}` → new `{access, refresh}`; every other device is logged out. 10 tries an hour, together with deleting |
| PUT / DELETE | `/api/auth/me/picture/` | Bearer | My profile picture: `{image}` (multipart, max 5 MB; stored as a 512 px square) / remove it → the current user. `picture` is `null` without one; it is also in public profiles and chats. 30/hour |
| POST | `/api/auth/password/forgot/` | – | `{email}` → `204`, whether or not there is such an account; its owner gets an email with a link to `/reset-password#<key>` (once, 1 hour). 503 no email service |
| POST | `/api/auth/password/reset/` | – | `{key, password}` → `204`; `400` `{"detail"}` = the link is old or used, `{"password"}` = too weak |
| GET | `/api/genres/` | – | List of genres |
| GET | `/api/covers/search/?title=&author=` | Bearer | Open Library covers to choose from for a wishlist book |
| GET | `/api/listings/?library=SELL\|BUY&ordering=title\|author\|-title\|-author\|newest&status=` | Bearer | My Selling or Buying library |
| POST | `/api/listings/` | Bearer | Add a book or bundle (multipart form, see below) |
| GET | `/api/listings/<id>/` | Bearer | One listing (mine, or anyone's active listing, unless one of us blocked the other) |
| PATCH / DELETE | `/api/listings/<id>/` | Owner | Edit / delete my listing (its photo files too) |
| POST | `/api/listings/<id>/photos/` | Owner | Add a photo (field `image`, max 10 per listing) |
| PATCH | `/api/listings/<id>/photos/<photo_id>/` | Owner | Put another picture in its place (field `image`, e.g. a new background) → the photo |
| DELETE | `/api/listings/<id>/photos/<photo_id>/` | Owner | Remove a photo (min 1 must stay) |
| POST | `/api/listings/<id>/photos/<photo_id>/cover/` | Owner | Make it the cover → all photos in their new order |
| POST | `/api/listings/<id>/photos/<photo_id>/rotate/` | Owner | Turn it a quarter to the right → the photo (new `image` address) |
| POST | `/api/listings/<id>/close/` | Owner | `{final_price}`, or `{traded: true}` for a book given for another one (its price is 0) → marks **Sold** (Selling) or **Bought** (Buying) |
| POST | `/api/listings/<id>/final-price/` | Owner | `{final_price}` or `{traded: true}` → corrects the price of a sold / bought book; its date stays. 400 if it is neither |
| POST | `/api/listings/<id>/reopen/` | Owner | Undo Sold/Bought (deal fell through) |
| GET | `/api/profile/stats/` | Bearer | Money earned/spent, books sold/bought, top genre, and how many books I have for sale, on the wishlist, as drafts and removed by a moderator |
| GET | `/api/profile/insights/` | Bearer | Explore My Stats: the stats + `genres_bought` |
| GET | `/api/listings/?status=SOLD\|BOUGHT&ordering=closed&page_size=10` | Bearer | My sold / bought history, newest first (`page_size` up to 28) |
| GET / POST | `/api/profile/cities/` | Bearer | My pickup cities (max 5) / add one `{name, full_name, latitude, longitude}` |
| DELETE | `/api/profile/cities/<id>/` | Bearer | Remove a pickup city |
| GET | `/api/places/search/?q=haifa` | Bearer | Find a city on [OpenStreetMap](https://www.openstreetmap.org) (Nominatim) |
| POST | `/api/agent/suggest/` | Bearer | AI book agent: `{mode: like\|new\|random, language: EN\|HE\|RU\|OTHER\|ANY, genres?: [ids] (like: one or more chosen genres), genre?: id (random only), exclude?: [ids]}` → up to 3 Market books + reasons; 503 no AI (`random` needs none) |
| GET | `/api/users/<id>/` | Bearer | Someone's public profile (name, join date, counts — no email) |
| GET | `/api/users/<id>/listings/?library=SELL\|BUY&ordering=title` | Bearer | Their active Selling library / wishlist |
| GET | `/api/market/` | Bearer | Book Market: all active listings for sale, 28 per page (see below) |
| GET | `/api/alerts/` | Bearer | Wishlist alerts: `{unseen_count, results: [30 newest]}`, see below |
| POST | `/api/alerts/read/` | Bearer | `{ids?: [..]}` → mark those (or all) as seen → `{unseen_count}` |
| DELETE | `/api/alerts/<id>/` | Bearer | Delete one of my alerts → `{unseen_count}` (404 if not mine) |
| DELETE | `/api/alerts/` | Bearer | Delete all my alerts ("Clear all") → `{unseen_count}` |
| GET | `/api/isbn/<isbn>/` | Bearer | Look up a scanned ISBN on [Open Library](https://openlibrary.org), [Google Books](https://books.google.com) as backup → title, author, suggested genres, cover |
| POST | `/api/ai/read-cover/` | Bearer | Multipart `{image}`: the AI reads a front-cover photo → `{title, series, author, language, genre_ids, genre_names}`; 422 no cover read, 503 no AI |
| POST | `/api/ai/read-shelf/` | Bearer | Multipart `{image}`: the AI lists the books it can read on a photo of a shelf → `{books: [{title, author, language, owned}]}` (1–40; `author` and `language` can be `""`; `owned` = I already have it for sale or as a draft). Nothing is saved. 422 not a picture or no book read, 429 over 3 a minute or 20 a day, 503 no AI |
| POST | `/api/listings/drafts/` | Bearer | `{books: [{title, author, language}]}` (1–40, all or none; `author` and `language` can be `""`): saves them as private drafts in my Selling library → 201 `{created, ids}` (the ids in the order sent); 400 a book without a title, or over 200 drafts. My drafts: `GET /api/listings/?library=SELL&status=DRAFT`. `PATCH /api/listings/<id>/` on a draft needs only a title; whatever is filled in must be valid |
| POST | `/api/listings/<id>/publish/` | Bearer | Put my draft up for sale: the same fields as a PATCH (optional, saved together with publishing) → the listing, `ACTIVE`; 400 with a message per field while something a book for sale needs is missing (nothing is saved), 400 `{detail}` if it isn't a draft, 404 if not mine |
| POST | `/api/agent/ask/` | Bearer | Bazz's chat box: `{question, history?: [{from: me\|bazz, text}]}` → `{answer, suggestions: [{listing, reason}], market_query}`. Answers a question about the site, or finds up to 3 books described in plain words (`market_query` = the `/market` address with all of them, `""` if no more); 503 no AI |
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
| GET | `/api/blocks/` | Bearer | The readers I blocked: `[{id, display_name, created_at}]` |
| POST | `/api/blocks/` | Bearer | `{user_id}` — block a reader (see below) |
| DELETE | `/api/blocks/<user id>/` | Bearer | Unblock |
| POST | `/api/reports/` | Bearer | `{kind: LISTING\|MESSAGE\|USER, id, reason: SPAM\|SCAM\|OFFENSIVE\|OTHER, details?}` — tell the moderators |
| POST | `/api/contact/` | Bearer | `{title, message, email}` → 204: emailed to the owner of the site, whose address is never shown (5 an hour; 503 if emails can't be sent) |
| WS | `/ws/chat/?token=<access>` | JWT | Live events: `{"type": "message", ...}`, `{"type": "trade", ...}` and `{"type": "alert", ...}` (see below) |

## Details

**Add a listing** — `multipart/form-data` fields:
`library` (SELL/BUY), `title`, `author`, `condition` (NEW, LIKE_NEW, VERY_GOOD, GOOD, ACCEPTABLE),
`language` (EN, HE, RU, OTHER), `genres` (genre id, repeat for several), `price`,
`uploaded_photos` (1–10 image files), optional `details`, `isbn`.
**Wishlist books** need only `library=BUY`, `title`, `author`, `language`, `genres` (wanted in more languages: `translations` =
JSON list such as `[{"language": "HE", "title": "...", "author": "..."}]`; an empty title/author = the main one; each language
once; in a PATCH the list replaces the old one), plus a `cover_url` chosen from
`GET /api/covers/search/?title=&author=` ([Open Library Covers API](https://openlibrary.org/dev/docs/api/covers))
or an uploaded photo; without either, the best Open Library match is used.
For a bundle: `is_bundle=true`, `title` = series name, and
`bundle_items` = JSON list such as `[{"title": "Book 1", "author": "..."}, {"title": "Book 2"}]` (at least 2).

Send the access token as a header: `Authorization: Bearer <access>`.
In development (`DEBUG=True`) you can also log in at `/admin/` and browse the API pages in the browser.

**Book Market** query parameters (combine freely; repeat a parameter for several values):

| Parameter | Example | Meaning |
|---|---|---|
| `search` | `search=jrr tolkien` | Title, series name or author — also matches books **inside bundles**. Every word must match; capitals, accents and symbols are ignored (`JRR tolkien` finds "J.R.R. Tolkien", `Garcia Marquez` finds "García Márquez") |
| `language` | `language=HE&language=RU` | EN, HE, RU, OTHER |
| `genre` | `genre=7` | Genre id from `/api/genres/` |
| `condition` | `condition=NEW` | NEW, LIKE_NEW, VERY_GOOD, GOOD, ACCEPTABLE |
| `is_bundle` | `is_bundle=true` | Only bundles (`true`) or only single books (`false`) |
| `min_price`, `max_price` | `max_price=50` | Price range |
| `near_lat`, `near_lon`, `radius_km` | `near_lat=32.79&near_lon=34.99&radius_km=25` | Only sellers with a pickup city within that distance (1–200 km, default 25) |
| `ordering` | `ordering=price` | `price` (low→high), `-price` (high→low), `newest` (default) |
| `page` | `page=2` | 28 listings per page |

## Trade object

`GET /api/trades/<id>/` (also returned by every trade action and pushed over the WebSocket):

```json
{
  "id": 7, "conversation": 3, "status": "MATCHING", "is_open": true,
  "waiting_for": 12,
  "initiator": 15,
  "buyer": {"id": 15, "display_name": "Ben", "gender": "M"}, "seller": {"id": 12, "display_name": "Sara", "gender": "F"},
  "seller_listing": {"id": 40, "title": "Dune", "...": "..."},
  "matches": [{"id": 51, "title": "The Lord of the Rings", "in_bundle": true, "matched_titles": ["The Two Towers"]}],
  "selected_listing": null,
  "created_at": "2026-12-15T10:02:11Z", "updated_at": "2026-12-15T10:05:40Z"
}
```

`status`: `PENDING` → `MATCHING` → `AWAITING_BUYER` → `CONFIRMED`, or `DECLINED` / `CANCELLED` / `REJECTED`.
`waiting_for` = the user id whose move it is (`null` when the trade is finished). The full state machine is in the
[README](../README.md#the-trade-workflow).

## Wishlist alerts

A book for sale (someone else's, ACTIVE) that answers a book on my wishlist (ACTIVE), matched like TRADE by
**title + author + one of the wanted languages** (capitals, accents, symbols and initials ignored): a wished book ↔ a book with that title or a bundle with that book inside it;
a wished bundle ↔ a bundle with that series name. Worked out when either book is added, edited, sold/bought or
reopened (`books/alerts.py`); gone when either is sold, bought or deleted.

```json
{
  "id": 4, "wish": {"id": 31, "title": "The Two Towers"},
  "listing": {"id": 18, "title": "The Lord of the Rings", "price": "120.00", "owner": {"id": 2, "display_name": "Daniel", "gender": "M", "...": "..."}, "...": "Market card"},
  "in_bundle": true, "matched_title": "The Two Towers", "seen": false, "created_at": "2026-12-17T15:02:11Z"
}
```

## Blocking and reporting

- **A block works both ways**: neither side sees the other's books (Market, profile, alerts, Bazz) or can write or trade,
  and an open trade between them is cancelled. The blocked reader isn't told: the blocker's page is `404` for them, and a
  message gets the same `400` for both. The chat disappears from the blocker's list. `can_message` on a conversation is
  `false` then (also when the other account is suspended); `blocked_by_me` is on `/api/users/<id>/`.
- **A report** can only be about something the reporter can see and that isn't theirs. It keeps a copy of what was
  reported. Reporting the same thing again updates the open report.
- **Moderators** work in `/admin/` → Reports: *hide the listing* (status `HIDDEN`: only its owner still sees it, and can
  only delete it; the photos of a reported book and a reported profile picture stay for the moderators even if their
  owner changes them), *suspend the account* (can't log in, its books disappear) or *dismiss*. To let someone back in, tick
  *Active* on the user again.

## WebSocket

`ws://127.0.0.1:8000/ws/chat/?token=<access token>` — one socket per user for all their chats.

| Direction | Message |
|---|---|
| server → client | `{"type": "message", "conversation_id": 3, "message": {...same as the messages API...}}` |
| server → client | `{"type": "trade", "conversation_id": 3, "trade": {...trade object...}}` (every trade step) |
| server → client | `{"type": "alert", "alert": {...same as /api/alerts/...}, "unseen_count": 2}` (new wishlist alert) |
| client → server | `{"type": "ping"}` → `{"type": "pong"}` (keep-alive) |

Messages are **sent** through the REST API (`POST /api/conversations/<id>/messages/`), never through the socket.
The socket opens and then closes with code **4001** when the token is missing or expired: refresh the token and reconnect.
