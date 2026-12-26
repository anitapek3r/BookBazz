# BookBazz: roadmap

What is done, what is being worked on and what comes next, in stages. The project is handed in by **18 January 2027**.

## Done

| Stage | What |
|---|---|
| 1. The core | Accounts, listings with photos and bundles, the Market, live chat, TRADE, the React site |
| 2. Help and going live | My stats, Bazz the book agent, pickup cities, wishlist covers, automatic checks, the live site |
| 3. For everyone | Hebrew and English, search that ignores accents and symbols, Try the demo, wishlist alerts |
| 4. The look | The bookshop design, wishlist books in several languages, 62 real demo books, photo backgrounds |
| 5. More AI and safety | Read the cover, Bazz as a chat, frontend tests, the live site updates only after the tests pass, block and report |

The details and the reasons are in the decisions log in [`CLAUDE.md`](../CLAUDE.md).

## Done: stage 6, the specification spiral

Three turns around one feature: putting up many books from **one photo of a shelf**. Each turn has a specification that is
committed before its code, then the code, the tests, and what we learned.

| Turn | What it adds | Status |
|---|---|---|
| [1](spiral/turn-1.md) | Read the titles and authors on a photo of a shelf | Done: 88 of 93 titles read in the last measurement, 1 wrong |
| [2](spiral/turn-2.md) | Correct the list and save the chosen books as private drafts | Done: 1 correction for 31 books on two new photos |
| [3](spiral/turn-3.md) | Finish the drafts one after another and publish them | Done: 5 books in 2:40 instead of 3:05, no mistakes; the time target was missed |

What each turn taught us is in section 8 of its file.

## Done: stage 7, accounts

- [x] **Forgot password**: an email with a link that works once, for an hour.
- [x] **Profile picture**: upload, change or remove it.
- [x] **Settings**: name, gender, language, password, blocked users, deleting the account.

## Done: stage 8, before handing in

- [x] Check every point in the [definition of done](framing.md#4-definition-of-done): by hand on the live site with two
  accounts, a sale and a full trade
- [x] Check that a stranger can run the project from the README: a new clone, installed step by step, with all tests passing
- [x] Bring `README.md`, `CLAUDE.md` and the files in `docs/` up to date

## Later, after the course

The branch [`real-site`](https://github.com/anitapek3r/BookBazz/tree/real-site) holds first work toward a site for real
users, such as confirming an email address, stronger account protection and browsing the Market without logging in. It has
its [own roadmap](https://github.com/anitapek3r/BookBazz/blob/real-site/docs/real-site-roadmap.md) and isn't part of what is
handed in.

## Not planned

Payments, shipping, price offers and a mobile app. The [intent](intent.md) and the [framing document](framing.md) say why.
