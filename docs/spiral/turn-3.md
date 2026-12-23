# Turn 3: Finish the drafts and publish them

Specification written on 23 December 2026, before any code for this turn. It builds on what [turn 2](turn-2.md) taught us.

## 1. The problem

After turn 2, one photo of a shelf becomes a list of private drafts in about a minute. Then the seller is stuck: a
draft can only be deleted.

Turn 2 taught us two things about this:

- The owner looked for an **Edit** button on the drafts right away.
- Reading and checking is no longer the slow part. One full listing in the normal form took about 40 seconds, so 15 books
  take about 10 minutes. Finishing each draft has to be as short as possible.

## 2. What we build

1. Every draft has an **Edit** button. It opens the same form as for any other book, with the title, author and language
   already filled in.
2. The seller adds what is missing: at least one photo, the condition, the price and at least one genre.
3. **Publish** puts the book up for sale. It leaves Drafts and appears in the Selling library and the Market.
4. After publishing, the next draft opens by itself, so a whole shelf can be finished in one go. The page says how many
   drafts are left. After the last one, the seller lands in the Selling library.
5. **Skip** goes to the next draft and leaves this one as it is.
6. **Save draft** keeps what was filled in so far, for a seller who wants to finish later.

## 3. Rules

The numbers continue from turn 2.

| # | Rule |
|---|---|
| R27 | A draft can be edited by its owner only. For anyone else it doesn't exist, as in R16. |
| R28 | **Save draft** needs only a title. The other fields can stay empty, but what is filled in must be valid: a price can't be negative, for example. |
| R29 | **Publish** needs everything a book for sale needs today: title, author, condition, language, price, 1 to 10 photos and at least one genre. If something is missing, nothing is published, and every missing field is marked. |
| R30 | A draft stays private until it is published. Saving it or adding photos to it never shows it to others. R16 still holds. |
| R31 | Publishing works once. A second press, or a second open tab, gets a clear message and changes nothing. |
| R32 | A published book is a normal book for sale: it can be edited, sold and deleted like the others, and readers who wish for it get an alert. The alert comes when the book is published, not before. |
| R33 | In the Market, a published book counts as new from the moment it was published, not from the moment the draft was saved. |
| R34 | The condition, price and genre are never filled in for the seller. They describe this copy, and a guess would put a false statement in the Market. |
| R35 | The next draft is the next one in the list that the seller sees. Skipped drafts aren't opened again in the same round. |
| R36 | If something was changed and not saved, the page asks before Skip or Cancel throws it away. |
| R37 | A draft can lose all its photos. A book for sale must keep at least one, as today. |
| R38 | Sold and Reopen still refuse a draft (R17). Edit no longer does. |
| R39 | Everything works in English and Hebrew, on a phone and with the keyboard. |

## 4. API

`PATCH /api/listings/<id>/` on a draft saves it as a draft (R28). On a book for sale it works as before.

`POST /api/listings/<id>/publish/` takes the same fields as the form, saves them and publishes the book in one step:

| Answer | When |
|---|---|
| 200, the listing | The book is for sale |
| 400, a message for each field | Something is missing or not valid; the draft didn't change |
| 400 `{"detail": …}` | It isn't a draft (any more) |
| 404 | The draft doesn't exist, or belongs to someone else |

Photos use the addresses that exist already (`/api/listings/<id>/photos/…`).

## 5. How we check it

**Automatic tests.**

- Backend: one or more tests for every rule from R27 to R33, R37 and R38. The privacy checks of R16 run again on a draft
  that has photos and a price, because such a draft looks almost like a book for sale.
- Frontend: edit and save a draft; publish it and arrive at the next one; a missing field is marked and nothing is sent to
  the Market; Skip; the last draft; the question before changes are thrown away.

**A measurement with real books.** Turn 2 has only one time to compare with, for one book. This turn measures both ways.

1. The owner makes 5 listings in the normal Add Book form, and we record the time.
2. The owner finishes 5 drafts in a row, with a real photo for each, and we record the time.
3. The owner looks at the 5 published books in the Market and counts the mistakes: a wrong title, author or language.

**The targets, set before measuring:**

| What | Target |
|---|---|
| Time for each draft, compared with the normal form | At most two thirds |
| Mistakes found in the published books | 0 of 5 |
| Drafts that others can see before they are published | None |

## 6. Not in this turn

- Changing the price, condition or genre of several drafts at once.
- Publishing several drafts with one press. Every book needs its own photo, so the seller has to open each one anyway.
- Turning a draft into a bundle, or joining several drafts into one.
- Cutting the photo of each book out of the shelf photo. A spine doesn't show a buyer the condition of the book.

## 7. Open questions

- Is typing really what takes the time, or is it taking the photo? If it is the photo, this turn saves less than we hope.
- Do sellers finish a whole shelf in one go, or stop after a few books and come back?
- Does choosing the genre again and again for similar books annoy the seller enough to need a shortcut?

## 8. What we learned, and what changed in the specification

### The measurement (23 December 2026)

The owner put up 5 books each way and timed them by hand: one try each way, so the times are rough.

| Way | 5 books | Each book |
|---|---|---|
| Normal Add Book form | 3:05 | 37 s |
| With the photo of the shelf, from pressing Add a bookshelf to the last Publish | 2:40 | 32 s |

The second time includes choosing the photo, the AI reading it and checking the list. The plan in section 5 was to time only
the finishing of the drafts, so the first target can't be answered exactly.

| What | Target | Result |
|---|---|---|
| Time for each draft, compared with the normal form | At most two thirds | 86% for the whole way: **not met**. Finishing the drafts alone wasn't timed |
| Mistakes found in the published books | 0 of 5 | 0 of 5: met |
| Drafts that others can see before they are published | None | None, in the automatic tests: met |

An estimate for the drafts alone: in turns 1 and 2, choosing a photo took about 13 s, the AI 6 to 13 s, and checking the list
10 to 25 s. Without those 29 to 51 seconds, finishing the drafts took 59% to 71% of the normal time, so it is close to the
target, on one side or the other. Turn 2's photos had 15 and 16 books, so this is only a rough guess.

### What changed in the specification

No rule changed. After trying it, the owner asked for changes to the look: Publish, Edit and Add a bookshelf got the same
fill effect as the site's other buttons.

### What we learned

- **For 5 books, the shelf photo saves little: 25 seconds.** Part of what the drafts save is spent on the photo of the shelf.
- **It should pay off more with more books.** The photo is taken once, however many books are on it, so its time is shared
  by all of them. We measured only 5 books, so this still has to be tried with a full shelf.
- **The books came out right.** All 5 had the right title, author and language after the seller checked the list.
- **What is left for every book is the photo, condition, price and genre.** The shelf photo can't help with those. We didn't
  time them one by one, so we don't know which is the slowest.
- **Write down what a time includes before measuring.** The plan said "finish 5 drafts", but the time that was taken started
  earlier. Next time the start and the end go into the instructions.
