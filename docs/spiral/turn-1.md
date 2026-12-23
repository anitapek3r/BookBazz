# Turn 1: Read the shelf

Specification written on 23 December 2026, before any code for this feature. Changed the same day, after the
measurements: rules R12, R13 and R14 are new. Section 8 says why.

## 1. The problem

A seller with thirty books at home has to type every title and author into the Add Book form, one book at a time. Many
will list two or three and stop. One photo of the shelf could save most of that typing.

This only helps if the AI can really read book spines: small, turned sideways, worn, and in Hebrew as well as English.
We don't know that yet. **Turn 1 is built to find out.** Turns 2 and 3 depend on the answer.

## 2. What we build

On my profile, in the Selling library, next to Add Book, there is a button **Photo of a shelf** (renamed **Add a bookshelf** in
turn 2). It opens a page where:

1. The seller takes a photo or chooses one from the device.
2. The page shows the photo. The seller can turn it left or right until the titles lie flat, and then presses **Read the
   shelf**. *(changed: before, the photo was read as soon as it was chosen)*
3. The page says that the photo is being read.
4. The seller sees a numbered list of the books that were read: title, author and language.
5. The seller can turn the photo and read it again, or try another one.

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
| R12 *(new)* | The seller can turn the photo a quarter at a time, left or right, before it is read. The page explains that titles are read best when they lie flat. The photo is sent the way it is shown, and nothing is sent before the seller presses the button. |
| R13 *(new)* | For a photo smaller than 1200 px on its longer side, the page warns that the list may have more mistakes and that a closer photo works better. The seller can still have it read. |
| R14 *(new)* | The shelf is read by its own AI model, Claude Sonnet 5.6, which is stronger and dearer. Bazz and Read the cover keep the cheap one (Claude Haiku 5.5). The model is a setting. |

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
  For R12: a turned photo is sent turned, and nothing is sent before the button is pressed. For R13: a small photo gets
  the warning and can still be read.
- Backend, for R14: the shelf's photo goes to the stronger model, and Read the cover still goes to the cheap one.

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

### The measurement (23 December 2026)

Model: `anthropic/claude-haiku-5.5` through OpenRouter. Each photo was sent once. The list of titles a person can read
was written before that; spines that are cut off, covered or too blurred for a person are not in it.

| Photo | A person can read | Read correctly | Listed but wrong | Time | Cost |
|---|---|---|---|---|---|
| A | 20 (English) | 20 | 0 | 5.1 s | $0.0007 |
| B | 10 (3 Hebrew, 7 English) | 10 | 0 | 3.7 s | $0.0005 |
| C | 32 (14 Hebrew, 18 English) | 11, all English | 3 | 3.7 s | $0.0004 |
| D | 18 (17 Hebrew, 1 Russian) | 1 | 19 | 4.0 s | $0.0007 |
| E | 7 (4 Hebrew, 3 English) | 7 | 0 | 2.8 s | $0.0006 |

| Language | A person can read | Read correctly |
|---|---|---|
| English | 48 | 41 (85%) |
| Hebrew | 38 | 8 (21%) |
| Russian | 1 | 0 |

| What | Target | Result |
|---|---|---|
| Titles read correctly | At least 70% | **49 of 87 (56%): missed** |
| Wrong books in the list | At most 10% | **22 of 71 (31%): missed** |
| Time for one photo | At most 30 seconds | 5.1 seconds at most: met |

- **The language is not the whole problem; the direction of the text matters.** In the two piles the Hebrew text lies
  flat, and all 7 Hebrew titles were read. On the two shelves the books stand and the text is turned sideways, and 1 of
  31 Hebrew titles was read. Standing English books were read well (photo A: all 18).
- **The AI breaks R7.** When it couldn't read the Hebrew spines in photo D, it didn't leave them out: it made up titles
  that aren't in the photo.

### A second run, with photos turned on their side (23 December 2026)

Hebrew and English spines are printed in opposite directions. After the first result, photo A was turned a quarter to the
left, so its English text lies flat, and C and D a quarter to the right, so their Hebrew text lies flat (the English text
in C is then upside down). Same model, same list of titles, each photo sent once. B and E stayed as they were and were not sent again.

| Photo | A person can read | Correct before | Correct turned | Wrong before | Wrong turned |
|---|---|---|---|---|---|
| A | 20 (English) | 20 | 20 | 0 | 0 |
| C | 32 (14 Hebrew, 18 English) | 11 | 8 | 3 | 8 |
| D | 18 (17 Hebrew, 1 Russian) | 1 | **16** | 19 | **1** |

- **Turning the photo fixes the normal Hebrew shelf** (D). In three of its titles the author's name was read as part of the
  title; they are counted as correct, because it is clearly the same book.
- **Standing English books don't need it.** Photo A gave the same 20 books.
- **Turning doesn't help a small, crowded photo** (C, 640 x 1024). No Hebrew title was read either way, and more titles were
  made up. Its English text was read worse upside down.
- With the turned photos and the first results of B and E together, 61 of 87 titles are correct (70%) and 9 of the 70 listed
  titles are wrong (13%). The first target is just met, the second still isn't, and photo C causes 8 of the 9 mistakes.

### A third run, with four new photos (23 December 2026)

The idea after the second run was to refuse photos under 1200 px. Before making it a rule, it was tried on photos that
hadn't been used yet. The list of titles was again written first, and each photo was sent once. Same model.

| Photo | What is in it | Size | A person can read | Read correctly | Listed but wrong |
|---|---|---|---|---|---|
| F | Three piles, Hebrew | 1215 x 540 | 36 | 29 (81%) | 5 of 34 |
| G | One pile, Hebrew | 431 x 590 | 14 | 9 (64%) | 1 of 10 |
| H | Two piles, Hebrew | 527 x 294 | 18 | 6 (33%) | 5 of 11 |
| I | A standing Hebrew shelf, turned to the right | 590 x 332 | 7 | 5 (71%) | 2 of 7 |
| **Together** | | | **75** | **49 (65%)** | **13 of 62 (21%)** |

- **The size of the picture alone doesn't decide.** G and I are much smaller than C and were read much better, because
  they hold few books. What matters is how large each spine is in the picture. A limit of 1200 px would have refused two
  useful photos.
- **Turning works on a new shelf too.** On the standing shelf (I), 5 of 7 Hebrew titles were read. The first shelf (D) had 1
  of 17 before it was turned.
- **The AI still makes things up.** When it can't read a title, it sometimes gives the author's name as the title, or a title
  that isn't there. Both targets are missed on the new photos.
- **Volumes of a series disappear.** F, G and I each hold two books with the same title and author, and R6 keeps only one.

### A fourth run, with other AI models (23 December 2026)

The first three runs used the cheapest model, Claude Haiku 5.5. To see whether the photos or the model caused the mistakes,
six models read the same five photos: D (turned), F, G, H and I. Together a person can read 93 titles in them. A script
compared the titles this time, the same way for every model, so the numbers for Haiku differ a little from the ones above.
A title counts as read if it is the same or has a small spelling mistake.

| Model | Titles read | Listed but wrong | Cost of one photo | Time |
|---|---|---|---|---|
| Claude Haiku 5.5 | 65 (70%) | 15 of 80 (19%) | $0.0005 | 2 to 6 s |
| GPT-6.1 Terra | 74 (80%) | 10 of 84 (12%) | $0.003 | 3 to 10 s |
| Gemini 3.8 Flash | 81 (87%) | 14 of 95 (15%) | $0.003 | 4 to 14 s |
| GPT-6.2 Sol | 84 (90%) | 11 of 95 (12%) | $0.008 | 3 to 10 s |
| Gemini 4 Hydrogen | 89 (96%) | 2 of 91 (2%) | $0.014 | 6 to 15 s |
| **Claude Sonnet 5.6** | **88 (95%)** | **1 of 89 (1%)** | **$0.015** | 6 to 13 s |

- **The model mattered most.** The same photos that Haiku read badly were read almost completely, even the small ones: in
  photo H, Sonnet read 17 of 18 titles and Haiku 7.
- **Two models meet all the targets**, and they are practically equal. Sonnet was chosen because it had the fewest wrong
  titles, and a wrong title is worse for the seller than a missing one.
- **Turning still helps, but less.** Sideways, Sonnet read all 18 titles of D, but only 4 of 7 on the small photo I (turned:
  6 of 7). So R12 stays.
- **Three of the five titles Sonnet missed are the second volume of a series.** Correcting the list stays the job of turn 2.
- **The price:** about 30 times more than Haiku, but still about 65 photos for one dollar. With the limit in R10, one
  account can cost at most about 30 cents a day.
- **What this doesn't prove:** each model read each photo once, and there were only five photos. The model was also chosen
  on these photos, so on others it may do a little worse.

### What changed in the specification

| Change | Because |
|---|---|
| R12: the seller turns the photo before it is read | Turned, the Hebrew shelf (D) went from 1 to 16 correct titles out of 18, and a new shelf (I) was read well |
| R13: a warning for small photos, not a refusal | Small photos were often read badly (C, H), but not always (G, I) |
| R14: a stronger model for the shelf | On the same five photos, titles read went from 70% to 95%, and wrong ones in the list from 19% to 1% |

The seller turns the photo, not the site, because Hebrew and English spines are printed in opposite directions and the
site can't know which ones are in the photo. On a shelf with both, one language will still be sideways. English should
be the one, because it was also read well that way.

**For turn 2.** Even a good list isn't always right or complete. The seller must be able to correct a title, remove a book,
and add a missing one, such as the second volume of a series.

### What we learned from the whole turn

- **The question of this turn is answered: yes, the AI can read book spines, with the right model and a photo taken well.**
  With the final model, 88 of 93 titles on five photos were read and 1 of the 89 listed was wrong. All three targets are
  met. With the first model they weren't.
- **The cheapest model gave a wrong picture of what is possible.** After three runs we were changing the photos and the
  rules to work around mistakes that came mostly from the model. Next time, a stronger model is tried early.
- **Measuring before deciding saved us from a bad rule.** Refusing small photos looked right after five photos and was
  wrong after nine. The final model reads small photos well.
- **Our tests can't see how well the AI reads.** They passed from the start, while the first real Hebrew shelf gave 1 of
  17 titles. A feature that depends on AI needs both: tests for our code, and measurements with real photos.
- **What it means for turn 2:** the list is good enough to build on, but not to trust blindly. The seller checks it, corrects
  it and adds what is missing, such as a second volume, before anything goes into the library.
