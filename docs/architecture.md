# BookBazz: architecture

How the parts of BookBazz fit together, and why. Every endpoint is in [`api.md`](api.md), and the commands to run the
project are in the [README](../README.md).

## The whole system

```mermaid
flowchart LR
    B["Browser<br/>React site"]
    subgraph Render
        S["Static files<br/>bookbazz"]
        A["Django + Daphne<br/>bookbazz-api"]
        R[("Redis<br/>chat messages in transit")]
    end
    D[("PostgreSQL<br/>Neon")]
    C["Cloudinary<br/>photos"]
    X["Open Library, Google Books,<br/>OpenStreetMap"]
    E["Brevo<br/>emails"]
    AI["AI service<br/>OpenRouter or Gemini"]

    S -- "the site's files" --> B
    B -- "REST, JSON" --> A
    B -- "WebSocket" --> A
    B -- "photos" --> C
    A --> D
    A --> R
    A --> C
    A --> X
    A --> AI
    A --> E
```

The site and the server are separate: the React site is only files, and everything it knows comes from the API. The
browser never talks to the AI, so the key stays on the server.

| | On your computer | Live |
|---|---|---|
| Database | SQLite | PostgreSQL (Neon) |
| Photos | `backend/media/` | Cloudinary |
| Live messages between users | In memory | Redis |
| The forgotten-password email | Printed in the terminal | Brevo |
| The site | Vite's development server | Static files on Render |

The same code runs in both. The differences are settings read from the environment (`backend/config/settings.py`).

## The server (`backend/`)

| App | Responsible for | Main models |
|---|---|---|
| `users` | Sign-up, login, forgotten passwords, account settings, public profiles and pictures, pickup cities | `User`, `PickupCity` |
| `books` | Both libraries, photos, bundles, the Market, statistics, wishlist alerts | `Listing`, `ListingPhoto`, `BundleItem`, `Genre`, `WishTranslation`, `WishlistAlert` |
| `chat` | Conversations, messages, TRADE, the WebSocket | `Conversation`, `Participant`, `Message`, `TradeRequest` |
| `safety` | Blocking and reporting, the moderators' screen in the admin | `Block`, `Report` |
| `ai` | Bazz, Read the cover and Add a bookshelf | none |
| `config` | Settings, addresses, photo storage, who may open the WebSocket | none |

A request passes through the same layers everywhere:

1. **View**: who is asking, and is the request complete? Every endpoint needs a login unless it says otherwise.
2. **Serializer**: are the values valid?
3. **Service** (`services.py`, `trades.py`, `alerts.py`): the rules of the site. They are kept out of the views, so tests
   can call them directly.
4. **Model**: the data, with database constraints for what must never happen, such as two open trades in one chat.

## The site (`frontend/src/`)

| Folder | What is in it |
|---|---|
| `pages/`, `components/` | One file per page, and the parts they share |
| `api/` | The only place that talks to the server; it renews an expired login by itself |
| `auth/` | Who is logged in |
| `realtime/` | The one WebSocket, and its reconnecting |
| `i18n/` | English and Hebrew |
| `background/` | Cuts the book out of a photo. Runs in the browser, so the photo isn't sent anywhere for this |

## How the main things work

**Login.** The server gives two tokens: one for 30 minutes that goes with every request, and one for 7 days that is only
used to get a new short one.

**Live messages.** A message is *sent* with a normal API request, saved, and only then pushed over the WebSocket to both
readers. If the connection drops, nothing is lost: the page reconnects and loads what it missed. Each user has one
WebSocket for all chats, trades and alerts.

**TRADE.** Each step is a function in `chat/trades.py`. It locks the trade in the database, and checks that this is the
right step and the right person and that the books are still for sale.

```mermaid
stateDiagram-v2
    [*] --> PENDING: either side asks
    PENDING --> DECLINED: the other side says no
    PENDING --> MATCHING: yes, and books match
    PENDING --> CANCELLED: yes, but nothing matches
    MATCHING --> AWAITING_BUYER: the seller chooses a book
    AWAITING_BUYER --> CONFIRMED: the buyer approves
    AWAITING_BUYER --> REJECTED: the buyer rejects
    note right of MATCHING: Either side can cancel while a trade is open
```

**Matching books.** The same rules (`books/wishes.py`) decide a match in TRADE and in wishlist alerts: title, author and
language. Titles are compared without capitals, accents, spaces or symbols (`books/text.py`), so the result is the same
in SQLite and PostgreSQL.

**AI.** `ai/gemini.py` is the only way to the AI, and it uses OpenRouter when that key is set. The server checks each
answer. For example, Bazz can only recommend a book that is really for sale. Without AI the endpoint answers 503 and the
rest of the site keeps working.

**Forgotten passwords.** The emailed link carries Django's reset token (`users/passwords.py`). It is made from the current
password, so it stops working once a new one is chosen. Login tokens carry a fingerprint of the password for the same
reason: a new password logs out every device. The page never says whether an email has an account.

**Blocked users.** Every list of other readers' books goes through `Listing.objects.visible_to(user)`, so a new page can't
forget the rule.

## From a commit to the live site

A push to `main` starts the checks on GitHub (`.github/workflows/ci.yml`): style, missing migrations, the server tests on
SQLite and on PostgreSQL, the frontend tests, missing translations and a build. Render updates the live site only if they
all pass. When the server starts, it applies the migrations and prepares the demo data.

## Decisions worth knowing

| Decision | Why |
|---|---|
| Messages are sent with the API and only received over the WebSocket | One place checks permissions, and a lost connection loses nothing |
| Search text is prepared when a book is saved | SQLite and PostgreSQL treat accents and capitals differently |
| Neon instead of Render's database | Render deletes free databases after 30 days |
| Photos on Cloudinary | A free Render server loses its files when it restarts |
| Our own small translation code, no library | The English text is the key, and a check finds missing Hebrew |
| Plain CSS | One set of colours and sizes in `global.css`, and nothing more to learn |

**Protection.** Every uploaded photo is written again as a new file (`config/photos.py`), so the place where it was taken is
never stored. Wrong passwords (`users/logins.py`, also for `/admin/`), sign-ups, chat messages and the AI have limits.
Visitors without a login are counted by the address Cloudflare reports (`config/visitors.py`), which they can't make up.
A new password also closes the chat connections that are open. `config/tests/test_abuse.py` tries all of this.

**Known limits.** The free server sleeps after 15 minutes without visitors. The limits on how often a user can do
something, such as asking the AI, are counted in the server's memory, so they start again when it restarts.
