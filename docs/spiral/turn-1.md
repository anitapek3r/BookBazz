# Turn 1: Read the shelf

Specification written on 23 December 2026, before any code for this feature.

## 1. The problem

A seller with thirty books at home has to type every title and author into the Add Book form, one book at a time. Many
will list two or three and stop. One photo of the shelf could save most of that typing.

This only helps if the AI can really read book spines: small, turned sideways, worn, and in Hebrew as well as English.
We don't know that yet. **Turn 1 is built to find out.** Turns 2 and 3 depend on the answer.

## 2. What we build

On my profile, in the Selling library, next to Add Book, there is a button **Photo of a shelf**. It opens a page where:

1. The seller takes a photo or chooses one from the device.
2. The page shows the photo and says that it is being read.
3. The seller sees a numbered list of the books that were read: title, author and language.
4. The seller can try another photo.

A book whose title can't be read is left out, and the page says that some books may be missing. An author that can't be
read is left empty.

The page says that the photo is sent to an AI service, that it isn't saved, and that nothing has been added to the
library yet.

## 3. Rules

| # | Rule |
|---|---|
| R1 | Only a logged-in user can use it. |
| R2 | One photo at a time, an image of at most 10 MB. Anything else is refused with a clear message. |
| R3 | The photo is not saved, and no listing is created. |
| R4 | The photo is made smaller before it is sent, at most 2048 px on its longer side. (Read the cover uses 1024 px, but a spine is much smaller in the picture than a cover.) |
| R5 | At most 40 books are returned, in the order the AI gives them. It is asked to go from left to right, shelf by shelf. |
| R6 | The server checks the answer: a book without a title is dropped, long texts are cut, an unknown language becomes empty, and the same title and author appear only once. |
| R7 | The AI is told to give only what it can read, never to guess a book. |
| R8 | A photo with no readable book gives a clear message, not an empty list. |
| R9 | If the AI isn't available, the page says so and offers to add a book by hand. The rest of the site keeps working. |
| R10 | A user can read at most 3 shelves a minute and 20 a day, because every photo costs money. Visitors to the demo share one account, so they share this limit. The count is kept in the server's memory, so it starts again when the free server restarts; the prepaid AI credit is the final limit. |
| R11 | Every text is in English and Hebrew, and the page works on a phone. |

## 4. The API

`POST /api/ai/read-shelf/`, multipart, with one `image`.

```json
{ "books": [{ "title": "The Hobbit", "author": "J.R.R. Tolkien", "language": "EN" }] }
```

| Answer | When |
|---|---|
| 200 | At least one book was read |
| 400 | No file, or a file that is too big |
| 401 | Not logged in |
| 422 | Not an image, or no book could be read |
| 429 | Over the limit in R10 |
| 503 | The AI isn't available |

## 5. How we check it

**Automatic tests.** The AI's answer is replaced by a prepared one, so the tests cost nothing and always give the same
result. They check that our code handles an answer correctly, not that the AI reads well.

- Backend: one or more tests for every rule from R1 to R10, and for every answer in the table above.
- Frontend: the list appears after a photo is chosen; a photo with no books and an unavailable AI show their messages.

**A measurement with real shelves.** This checks what the tests can't: how well the AI reads.

1. Use the five photos below. They were chosen before any code was written, and they stay out of the repository.
2. Before running the AI, write down the books a person can read in each photo.
3. Run each photo once and compare. A title counts as correct if it is clearly the same book, even with a small spelling
   mistake.
4. Record the results separately for Hebrew and English: books a person can read, titles read correctly, titles read
   wrongly, books missed, and books that aren't in the photo at all. Record also the time and the cost of each photo.

| Photo | What is in it | Why it is useful |
|---|---|---|
| A | About 20 English books, most standing, two lying on top | The normal case in English |
| B | A pile of 10 books, 3 in Hebrew and 7 in English | Large, clear text in both languages |
| C | Two full rows, more than 40 books in Hebrew and English, in a small picture (1024 x 640) | The hard case: tiny text, more books than R5 allows, some spines covered |
| D | About 20 books, most in Hebrew, one in Russian | The normal case in Hebrew |
| E | A pile of 7 books, 4 in Hebrew and 3 in English, in a room | Books fill only part of the picture |

**The targets, set before measuring:**

| What | Target |
|---|---|
| Titles read correctly, out of those a person can read | At least 70% |
| Books in the list that are wrong or aren't in the photo | At most 10% |
| Time for one photo | At most 30 seconds |

Missing a target doesn't make the turn a failure. The real numbers are written down either way, and they decide what
turn 2 looks like.

## 6. Not in this turn

- Correcting the list, choosing books from it, and saving drafts (planned for turn 2).
- Adding a photo, condition and price, and publishing (planned for turn 3). A book for sale will still need its own
  photo; the shelf photo doesn't replace it.
- Genres, prices, and series listed as one set.
- Adding books to the wishlist from a photo.

## 7. Open questions

- Is Hebrew read as well as English?
- Is 2048 px enough for a full shelf, or does the photo have to be cut into parts?
- Does the AI invent books when a spine is unclear, even though it is told not to?
- How many books can be in one photo before the reading gets worse?

## 8. What we learned, and what changed in the specification

To be written at the end of the turn, after the measurement.
