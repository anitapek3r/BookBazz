# Turn 2: Correct the list and save drafts

Specification written on 23 December 2026, before any code for this turn. It builds on what [turn 1](turn-1.md) taught us.

## 1. The problem

Turn 1 showed that the AI can read a shelf well: 88 of 93 titles, with 1 wrong title in its list. But the list only
appears on the page. The seller can't correct it, and when the page is closed it is gone.

The list can't go straight into the Market either. A book for sale needs a condition, a price, a genre and its own photo, and
the shelf photo has none of these. So the books need a place to wait: a **draft** that only the seller can see.

Turn 1 also left three things to solve:

- A title can be wrong, or a book can be missing.
- Two volumes with the same title and author become one book in the list.
- Titles printed in capitals come back in capitals, such as "A GAME OF THRONES".

## 2. What we build

After the shelf is read, the list can be edited:

1. Every book has a checkbox and fields for its title, author and language. All books start checked, except the ones the
   seller already has.
2. The seller corrects a mistake by typing, and unchecks or removes a book that shouldn't be saved.
3. **Add a missing book** adds an empty row, for example for the second volume of a series.
4. **Save as drafts** saves the checked books. The button says how many.
5. The seller lands on **Drafts**, a tab of its own next to Selling library and Wishlist, with the number of drafts. The
   drafts are listed there, and can be deleted.
   *(Changed after the first try: Drafts was a choice in the list with For sale and Sold, where it was hard to find.)*

The page says that nobody else sees drafts, and that a book isn't for sale until it is finished.

## 3. Rules

The numbers continue from turn 1.

| # | Rule |
|---|---|
| R15 | A draft is a book in the Selling library with the status Draft. It has a title, and an author and language if they are known. It has no photo, condition, price or genre yet. |
| R16 | Only its owner can see a draft. It isn't in the Market, on the seller's public page, in Bazz's suggestions, in wishlist alerts, in trades or in the stats, and nobody can open it by its address or start a chat about it. |
| R17 | A draft can't be put up for sale in this turn. The existing actions Sold, Reopen and Edit refuse it with a clear message. Without this rule, Reopen would put a book up for sale with no photo and no price. |
| R18 | A checked book needs a title. If one is missing, the page marks the row and saves nothing. |
| R19 | Between 1 and 40 books are saved at once, all or none. The server checks the lengths again: a title has at most 200 characters, an author at most 120. |
| R20 | Two books with the same title and author can both be saved, because a seller can own two volumes or two copies. The AI's own repeats are still removed (R6). |
| R21 | A book that the seller already has for sale or as a draft is marked "You already have this book" and starts unchecked. The seller can still check it. Titles and authors are compared the way the Market search does it, so capitals and symbols don't matter. |
| R22 | An account can have at most 200 drafts. |
| R23 | The AI is asked to write titles and names with normal capital letters, even if they are printed in capitals. |
| R24 | Reading another photo, or turning this one, replaces the list. If the seller has changed something in it, the page asks first. |
| R25 | Visitors to the demo share one account, so drafts of the demo readers are deleted every time the server starts, like their chats. |
| R26 | Every text is in English and Hebrew, and the page works on a phone and with a keyboard. |

## 4. The API

`POST /api/ai/read-shelf/` stays as it is, and each book gets one more field: `"owned": true` if the seller already has it
(R21).

`POST /api/listings/drafts/` saves the drafts:

```json
{ "books": [{ "title": "The Hobbit", "author": "J.R.R. Tolkien", "language": "EN" }] }
```

| Answer | When |
|---|---|
| 201 `{"created": 1}` | The drafts were saved |
| 400 | No books, more than 40, a book without a title, a text that is too long, or over the limit in R22 |
| 401 | Not logged in |

`GET /api/listings/?library=SELL&status=DRAFT` lists my drafts, and `DELETE /api/listings/<id>/` deletes one. Both already
exist for other listings.

## 5. How we check it

**Automatic tests.**

- Backend: one or more tests for every rule from R15 to R22 and for R25. R16 gets a separate check for every place in its
  list, because one forgotten place would show a private book to strangers. For R23, a test checks only that the AI is asked.
- Frontend: correct a title, uncheck a book, add a missing one, and save; a missing title stops the saving; a book the seller
  already has starts unchecked; the page asks before a changed list is replaced.

**A measurement with real shelves.** Turn 1 measured how well the AI reads. This turn measures whether the whole thing
saves work.

1. The owner takes at least two new photos of shelves or piles, with at least 10 books each.
2. For each photo, the owner corrects the list until it is right, and saves it. We record the time, from choosing the photo
   to the saved drafts, and how many rows had to be changed, removed or added.
3. For comparison, the owner types the titles and authors of 10 books by hand into empty rows, and we record the time.
4. For R23, we count the titles still in capitals in one of the photos from turn 1 with English spines.

**The targets, set before measuring:**

| What | Target |
|---|---|
| Rows that need a correction | At most 1 in 10 |
| Time for each book, compared with typing by hand | At most half |
| Titles still written in capitals | At most 1 in 10 |

## 6. Not in this turn

- Adding a photo, condition, price and genre to a draft, and putting it up for sale (planned for turn 3).
- Editing a draft after it was saved. In turn 3 it is edited in the same form that finishes it.
- Drafts for the wishlist, and drafts from the normal Add Book form.
- Joining several volumes into one bundle.

## 7. Open questions

- Is checking a list really faster than typing, or does finding the mistakes take just as long?
- Do sellers notice a wrong title, or do they press Save without looking?
- What will a seller want to do first with 30 drafts? The answer decides how turn 3 works.

## 8. What we learned, and what changed in the specification

### The measurement (23 December 2026)

The owner tried two new photos on the live site and timed them by hand, so the times are rough.

| Photo | Books | Before pressing Read the shelf | Checking and correcting | Rows changed, removed or added |
|---|---|---|---|---|
| 1 | 15 | 13 s | at most 25 s | 1 added: the AI missed "זר" by Stephen King |
| 2 | 16 | not written down | about 10 s | 0 |

How long the AI took to read these two photos wasn't timed. In turn 1 it took 6 to 13 seconds a photo.

For R23, photo A from turn 1 (20 English books) was read again: 0 of 20 titles and 0 of 20 authors were in capitals.

| What | Target | Result |
|---|---|---|
| Rows that need a correction | At most 1 in 10 | 1 row for 31 books: met |
| Titles still written in capitals | At most 1 in 10 | 0 of 20: met |
| Time for each book, compared with typing by hand | At most half | The shelf is faster, by estimate: under a minute for 15 books, against about 40 s for one book by hand |

The owner made one listing by hand in the normal form, and it took about 40 seconds. At that pace ten listings take almost
7 minutes, while the 15 books of photo 1 were saved as drafts in under a minute. The 40 seconds include the photo, price
and details, which a draft still needs, so this compares getting the books into the library, not finishing them.

### What changed in the specification

- **Drafts got a tab of its own.** The plan was a choice in the list with For sale and Sold. The first thing the owner said
  after trying it was that it belongs next to Selling library and Wishlist.
- **The button is now called "Add a bookshelf"** instead of "Photo of a shelf". The new name says what the seller gets.

### What we learned

- **Checking a list is quick when the list is good.** Fifteen books were checked, and one was added, in at most 25 seconds.
  Adding the same books one by one in the normal form would take about 10 minutes.
- **Add a missing book was needed on the first real photo.** The AI's one mistake was a book it left out. That is harder
  to notice than a wrong title, because nothing on the page points to it. The seller has to compare the list with the shelf.
- **We still don't know if sellers notice a wrong title.** These two photos had none, so that question stays open.
- **People expect to edit what they saved.** The owner looked for an Edit button next to Delete right away. We had left it
  for turn 3 on purpose, but on the page it looks like something is missing.
- **What it means for turn 3:** reading and checking is no longer the slow part. At about 40 seconds for a full listing,
  15 books take about 10 minutes, and most of what is left is the photo, price, condition and genre. So turn 3
  should make finishing each draft as short as possible.
