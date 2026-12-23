# BookBazz: roadmap

What is done, what is being worked on and what comes next. Updated on 23 December 2026. The dates ahead are plans, not
promises. The project is handed in by **18 January 2027**.

## Done

| When (December 2026) | What |
|---|---|
| 14 | Accounts, listings with photos and bundles, the Market, live chat, TRADE, the React site |
| 15 | My stats, Bazz the book agent, pickup cities, wishlist covers, automatic checks, the live site |
| 16 to 17 | Hebrew and English, search that ignores accents and symbols, Try the demo, wishlist alerts |
| 19 to 20 | The bookshop design, wishlist books in several languages, 62 real demo books, photo backgrounds |
| 21 to 22 | Read the cover, Bazz as a chat, frontend tests, the live site updates only after the tests pass, block and report |

The details and the reasons are in the decisions log in [`CLAUDE.md`](../CLAUDE.md).

## Now: the specification spiral

Three turns around one feature: putting up many books from **one photo of a shelf**. Each turn has a specification that is
committed before its code, then the code, the tests, and what we learned.

| Turn | What it adds | When | Status |
|---|---|---|---|
| [1](spiral/turn-1.md) | Read the titles and authors on a photo of a shelf | 23 December | Done: 88 of 93 titles read in the last measurement, 1 wrong |
| [2](spiral/turn-2.md) | Correct the list and save the chosen books as private drafts | From 23 December | Specification committed; being built |
| 3 | Finish the drafts one after another and publish them | Early January | Planned; depends on turn 2 |

Turns 2 and 3 may change. What a turn teaches decides the next specification.

## Next

- [ ] **Forgot password**: an email with a link that works once. Needs an email service.
- [ ] **Profile picture**: upload, change or remove it.

## Before handing in

- [ ] Check every point in the [definition of done](framing.md#4-definition-of-done) by hand on the live site
- [ ] Check that a stranger can run the project from the README
- [ ] Bring `README.md`, `CLAUDE.md` and the files in `docs/` up to date

## Later, after the course

The branch [`real-site`](https://github.com/anitapek3r/BookBazz/tree/real-site) holds first work toward a site for real
users, such as confirming an email address, stronger account protection and browsing the Market without logging in. It has
its [own roadmap](https://github.com/anitapek3r/BookBazz/blob/real-site/docs/real-site-roadmap.md) and isn't part of what is
handed in.

## Not planned

Payments, shipping, price offers and a mobile app. The [intent](intent.md) and the [framing document](framing.md) say why.
