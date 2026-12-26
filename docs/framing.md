# BookBazz: framing document

Written on 22 December 2026, after the first version of the site was already built. It describes the problem the site
solves, how we know it is done, and what it does not try to do.

## 1. The problem

People have books at home they no longer read, while other readers are looking for those same books. On a general
second-hand site a book is one more item among furniture and phones, and nothing tells two readers that **each of them has
a book the other one wants**. They would have to find that out by themselves, by asking.

## 2. Who it is for

Readers in Israel who want to sell, buy or trade used books in Hebrew, English, Russian or other languages.

- **The seller** wants to list a book quickly and be contacted by someone who is interested.
- **The buyer** wants to find a certain book, or be told when it is for sale.
- **The trader** would rather swap a book than pay for one.

## 3. The main idea

Every reader has two lists: the books they sell and the books they want. When two readers agree to try a trade, the site
compares the buyer's books for sale with the seller's wishlist and shows the books that match.

## 4. Definition of done

The project is done when all of these are true. Each one can be checked by a person on the live site, and those with a
test file are also checked automatically on every push.

| # | Done means | How to check it | Automatic tests (in `backend/`) |
|---|---|---|---|
| 1 | A new user can sign up and log in with email and password. A wrong password is refused. | Create an account, log out, log in again | `users/tests/test_auth.py` |
| 2 | A user can list a book with a title, author, condition, language, genre, price and 1 to 10 photos. A listing without a photo is refused. | Profile → Add a book to sell | `books/tests/test_listings.py` |
| 3 | Another user can find that book by title or author. | Log in as someone else and search in the Market | `books/tests/test_market.py` |
| 4 | The buyer can write to the seller about the book, and the seller gets the message. | Open the book → message the seller | `chat/tests/test_conversations.py` |
| 5 | The seller can record a sale with the final price. The book leaves the Market and the seller's statistics change. | Profile → Sold | `books/tests/test_close_and_stats.py` |
| 6 | Two users can complete a trade: request, yes, matching books, the seller's choice, the buyer's approval. Nobody can do the other side's step. | Press TRADE in a chat, with two accounts | `chat/tests/test_trades.py` |
| 7 | Everything is saved in the database: after logging out and in again, the books, messages and trades are still there. | Repeat the check after logging in again | By hand |
| 8 | A stranger can use the site from a public link, with sample users and books. | Press "Try the demo" on https://bookbazz.onrender.com | `books/tests/test_seed_demo.py` |
| 9 | All automatic tests pass. | The CI badge in the README is green | `pytest` |

## 5. Out of scope

- Buying from the site, a checkout or payments. BookBazz is not a shop: it connects two readers, and they agree on the
  price and the payment between themselves.
- Shipping. They meet in one of the seller's pickup cities.
- A mobile app. The site works in a phone's browser instead.
- Checking that a user or a book is what it claims to be, ratings and reviews.
- Splitting a bundle: a series listed as one set is sold or traded as one set.

## 6. Decisions and limits

- **Sales are between users.** The buyer writes to the seller, they agree in the chat, and the seller marks the book as
  Sold with the final price. The site never sells anything and never handles money.
- **A trade does not mark books as sold.** The meeting can still be cancelled, so each owner marks their own book.
- **Readers can protect themselves.** They can block another reader, and report a reader, a book or a message. A person
  looks at the reports in the admin; nothing is removed automatically.
- **The AI is an extra.** Bazz, the book helper, uses an AI service. Everything in the definition of done works without it.
- **Free hosting.** The server sleeps when nobody uses it, so the first visit can take about a minute.
