# BookBazz: data model

Every table, its fields and the rules the database keeps. Change it in the same commit as a migration.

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
  traded         bool                 # sold / bought for another book: final_price is 0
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
