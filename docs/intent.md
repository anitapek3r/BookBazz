# BookBazz: intent

Why BookBazz exists and what must stay true while it changes. A new idea is checked against this page first. The
problem, the users, the definition of done and what is out of scope are in the [framing document](framing.md).

## In one sentence

BookBazz helps readers pass on the books they have finished and find the ones they want, by selling, buying or trading
with each other.

## What we want to happen

- A reader puts up books that sit at home, instead of leaving them on the shelf.
- A reader who wants a certain book is told when someone offers it.
- Two readers find out that each has a book the other one wants, which they couldn't have known without the site.

## What must stay true

1. **The deal is between two readers.** The site introduces them. It doesn't sell, take payments or set prices, and it
   has no checkout and no price offers.
2. **People decide, the site doesn't.** A trade needs a yes from both sides. A book becomes Sold or Bought only when its
   owner says so. Reports are handled by a person.
3. **TRADE is the heart of the site.** Its steps are checked on the server, so nobody can take the other side's step.
4. **Hebrew and English are equal.** Every text exists in both, the page turns right-to-left in Hebrew, and Hebrew
   addresses each reader correctly.
5. **A buyer sees the real book.** A book for sale always has the seller's own photo, never a stock cover.
6. **AI helps, and never decides.** Everything in the definition of done works without it. What the AI reads or suggests
   is checked by the server, and the reader sees it before it counts.
7. **Only true information.** No invented numbers, reviews or contact details on the site.
8. **Private things stay private.** Other readers never see an email address, or what someone bought or sold.

## How we choose what to build

We prefer a feature that makes one of the three things above happen more often. We leave out a feature that breaks a rule
in the list, even when it is common on other sites. Examples:

| Idea | Decision | Why |
|---|---|---|
| Buying through the site, price offers | Left out | Rule 1 |
| Marking books as sold after an agreed trade | Left out | Rule 2: the meeting can still be cancelled |
| Open Library covers for books for sale | Left out, used only for wishlists | Rule 5 |
| Reading a whole shelf from one photo | Built, in the three turns of the [specification spiral](spiral/) | It puts many books up from one photo, and the seller still checks each one and adds its own photo |
