# BookBazz: specification

What the site does, page by page: a platform for buying, selling and trading secondhand books.

Last updated: 26 December 2026. The first version is in the repository's first commit (as `BookBazzInfo.txt`, this file's
name until then). Why the site exists is in [`intent.md`](intent.md), the definition of done in [`framing.md`](framing.md).
The shelf feature has its own specifications, written before the code: turns [1](spiral/turn-1.md), [2](spiral/turn-2.md)
and [3](spiral/turn-3.md).

## Main pages

1. Login / Sign Up

2. Profile

3. Book Market

4. Messages

5. Explore My Stats (opened from the Profile page)

Smaller pages: Settings (section 2), other readers' pages, a book's own page, and About (the idea of the site,
each part of it with a picture that is uncovered while scrolling, its sources and how to contact us).

## 1. Login / Sign up

- Serves as the landing page when entering the website.

- Displays the BookBazz logo alongside a brief introductory paragraph explaining the platform.

- Provides options to either Sign Up for a new account or Log In using an email address and password.

- "Forgot your password?" sends an email with a link to choose a new password. The link works once, for an hour, and
  the new password logs the user out on every device.

- "Try the demo" logs in as a demo reader without signing up (see "Try the demo" below).
- A short film in a pop-up shows how the site works: buy, chat, trade, and Bazz. It opens by itself right after
  the first login, and later with "How it works" (on the login page and the About page). It has play / pause, sound on / off, a time line and a button for each part.
  A voice reads it, in English or Hebrew, with quiet music under it. Everything it says is also written in the film.

## 2. Profile

- Dual Libraries: Divided into two distinct sections: a Selling Library and a Buying Library (wishlist).

- Add Book Feature: Users select which library to upload a listing to and provide the following required fields:

  - Book Title

  - Author Name

  - Condition

  - Language

  - Genre(s)

  - Price

  - Photos (minimum of 1 photo, up to 10 photos). On the listing page several photos are shown as a slideshow
    with small back / forward arrows (also keyboard arrows and swiping on a phone) and thumbnails.
    On each photo of a book for sale: "Set as cover", "Rotate" and "Background" (cuts the book out and puts it on white,
    wood, marble, linen or stone; this runs in the user's browser).

  Adding a book to the Buying Library (wishlist) is simpler: only a cover picture, the book name, the author,
  the genre(s) and one or more languages (each extra language can have its own title and author). While typing the title
  (or title + author), the site shows covers from the Open Library Covers API and the user chooses one (or uploads their
  own picture). The Open Library covers are used only for the wishlist.

  - Details Text Box: An optional description field for additional notes about the listing.

- ISBN Barcode Scanner (books for sale): An option to scan a book's barcode using a device camera, upload a photo of the
  barcode, or type the number, to automatically populate the title, author and genres.
  The book is looked up on Open Library, with Google Books as a backup (better for Hebrew and Russian books).

- Read the Cover (books for sale): the user takes a photo of the front cover and the AI fills in the title, author,
  language and genres. The user checks them before saving. The photo is also added to the listing.

- Add a Bookshelf (books for sale): the user uploads one photo of a shelf or a pile of books, and the AI lists the titles
  and authors it can read on the spines. The user corrects the list, removes or adds books, and saves up to 40 as drafts.

- Drafts: unfinished books that only their owner sees. They come from the photo of a shelf, or from "Add a
  book" in Drafts. The user opens a draft, adds the missing details and photos and presses Publish; then the next draft
  opens. A book can be published only when it has everything a book for sale needs.

- Profile Picture: the user can upload, change or remove a picture, and drag and zoom it in a circle before saving.
  Without a picture the site shows the mascot's face.

- Settings: a gear next to "Explore My Stats". Here the user can change the name, gender, language and password, see
  the email, unblock readers and delete the account. Changing the password and deleting the account ask for the
  current password.

- Pickup Cities: A seller can add up to 5 cities where buyers can pick up their books, found with OpenStreetMap
  city search. The cities are shown on the seller's books and public profile.

- Bundle Upload Feature: Allows sellers to list multiple books together as a single set (such as a complete book series) that cannot be purchased individually. Selecting the Bundle option prompts the user to enter the Series Name along with the individual titles included in the bundle.

- Library Management & Sorting: Users can open either their full Selling or Buying Library and sort listings alphabetically (A–Z) by Book Title or Author Name, as well as delete existing listings.

- Transaction Tracking & User Statistics: Users can mark specific books as Sold or Bought and record the final transaction price. A book that was traded for another one is marked "Traded" instead: it counts as a book, but not as money. The profile dashboard automatically calculates and displays personal analytics, including:

  - Total money spent and total money earned

  - Total number of books bought and sold

  - Top favorite genre

  These numbers are shown on the Explore My Stats page (section 5). Under the user's name on the profile there is
  a small "Explore My Stats" button, and next to it "Settings".

## 3. Book Market

- Displays all active books and bundles listed for sale across the platform, paginated at 28 listings per page.

- Search: Users can search listings by Book Title, Series Title, or Author Name.
  (Added) Capital letters, accents and symbols don't matter: "george rr martin" finds "George R.R. Martin" and
  "renee ahdieh" finds "Renée Ahdieh"; the book still shows the name as the seller typed it.
  TRADE matching and Bazz compare titles the same way.

- Filtering & Sorting:

  - Language: English, Hebrew, Russian, and Other

  - Genre

  - Condition

  - Price Sort: Low to High, and High to Low

  - Bundles: only bundles, or no bundles

  - Previous / Next page arrows under the results (28 listings per page), with the page numbers between them
    (1 2 3 4 5 … 10 — the numbers follow the page you're on, so you can jump to any page)

  - Near a city: pick a city (OpenStreetMap search) and a distance (10, 25, 50 or 100 km) to see only books
    from sellers with a pickup city that close

## 4. Messages

- Chat Overview: Displays all active conversations, with an option to delete any chat thread.

- Media Sharing: Users can upload existing photos or take new photos directly within a chat.

- The TRADE Workflow (Core Feature):

  1. Either the buyer or the seller can click the TRADE button inside a chat to send an interactive trade request.

  2. The recipient can respond by clicking Yes or No:

     - If No: An automated message is posted in the chat stating that the user declined the trade request.

     - If Yes: The system automatically cross-references the Buyer's Selling Library against the Seller's Buying Library and posts all matching books directly into the chat. A match needs the same title and author, in one of the languages the seller wants. A wished book inside one of the buyer's bundles also matches, and then the whole bundle is offered.

  3. The seller selects a desired book from the matched list, which sends a final confirmation prompt to the buyer.

  4. Once the buyer approves the selection, a confirmation message is sent in the chat finalizing the trade agreement.

  Either side can cancel while the trade is open. An agreed trade does not mark any book as sold: each user does that.

- Sales are between users: the buyer writes to the seller, they agree in the chat, and the seller marks the book as Sold.
  The site has no checkout, payments or shipping.

## 5. Explore My Stats

- Opened with the small "Explore My Stats" button under the user's name on the Profile page.

- Stats bar: total money earned and spent, number of books sold and bought, top favorite genre.

- Graph: Genres you've bought — a bar for every genre of the books the user bought (a bundle counts as its books).

- History: the list of every book the user bought and sold, with the final price and the date (newest first),
  10 books per page with arrows for the previous and next page. A third list shows books that a moderator removed.
  A book that was traded shows "Traded" instead of a price.
  The user can correct the final price of a sold or bought book here, or delete the book; the statistics follow.

- AI Book Agent ("Bazz"): the waving mascot ("find me a book") sits in a panel next to the genre graph and opens a chat.
  On the other pages (except Messages) a little Bazz stands in the bottom corner; clicking him opens the same chat.

  In the chat the user can write freely, or press one of three buttons (each explains itself on hover).

  Writing: a question about the site ("How do I trade a book?") gets an answer, and a book described in plain words
  ("a fantasy book in Hebrew up to 50 shekels") gets up to 3 books from the Market and a link to the same search there.

  The buttons:

  1. Bazz asks what the user wants: "Something I'll like" (the user first picks one or more genres, then the
     language; Bazz suggests books in those genres that fit their wishlist and the genres they buy)
     or "Try a new genre" (a genre they haven't read yet), or "Random books": Bazz asks for a genre
     (a specific genre or any genre) and then the language, and shows 3 random books from the Market in that
     genre and language (picked at random by the server, no AI needed; "Show me more" draws 3 others).

  2. Bazz asks in what language they want the book: English, Hebrew, Russian, Other or Any.

  3. The AI chooses from the books in the Market and suggests up to 3 that are for sale right now, each with a short
     reason. It gets the user's wishlist, bought books and genres, but never their name or email. It can only suggest
     books it actually found in the Market: the server checks every suggestion and drops anything else.

  4. "Show me more" suggests other books; "Start over" begins again. Each suggestion opens the listing, where
     the user can message the seller.

  5. Only the AI answers (through OpenRouter). If it isn't available, Bazz says he can't answer right now. "Random books"
     and the rest of the site work without it.

## Wishlist alerts (added later)

- A bell in the top bar shows how many new alerts I have. An alert means: a book from my wishlist (Buying Library)
  is now for sale in the Book Market by another user. It also finds a wished book that is inside a bundle for sale,
  and a wished series that is for sale as a bundle. The title, the author and the language must match; capitals,
  accents and symbols don't matter.
- Alerts arrive live (no reload). Opening the bell lists them, newest first, and marks them as seen; clicking one
  opens the book. Adding a book to my wishlist also checks the books already for sale.
- An alert disappears when the book is sold or deleted, or when I mark my wished book as bought.
- I can delete an alert (✕) or all of them ("Clear all"). A deleted alert doesn't come back for the same book,
  but if the book is sold and listed again later, that is a new alert.

## Block and report (added later)

- A user can block another reader, from the chat or from the reader's page. Then neither can write to the other or trade,
  neither sees the other's books, and an open trade between them is cancelled. The other reader isn't told.
- A user can report a reader, a book or a message. The site's moderators see the reports in the admin panel and can
  hide the book, suspend the account or dismiss the report.

## Try the demo (added later)

- The login page has a "Try the demo" button: it logs in as a demo reader (with books, chats and trades) without
  signing up. A real site can turn it off (DEMO_LOGIN_EMAIL="").
- The free server sleeps after 15 minutes without visitors; while it wakes up (up to a minute) the site shows
  "Waking up the server…" instead of looking broken.

## Site language (added later)

- The whole site can be used in English or in Hebrew. The menu under the person icon in the top bar (or the
  globe on the login page) switches between them; the choice is remembered in the browser. In Hebrew the layout is right-to-left.
- Everything the site writes is translated: buttons, labels, genres, dates, error messages, the answers of Bazz and
  the trade messages in the chat (each user sees those in their own language, even when the other user uses the
  other language). What users write themselves (book titles, messages) is shown as written.
- Sign up asks whether the user is male or female (can be changed in Settings; older accounts are asked once
  after logging in). It is used only for Hebrew grammar: the site writes "את מוכרת" or "אתה מוכר" instead of
  "את/ה מוכר/ת", and trade messages use the other person's form ("נועה דחתה", "דניאל דחה").
