# BookBazz: design

The mascot, the logo, the colours, the fonts and the screen sizes. Most of it was decided by the owner, so ask before changing it.

- **Mascot / logo**: the **owner's own drawings, copied exactly** (their orange with its darker shading, outlines and
  each picture's own shadow), in two poses that share one frame (261 x 391) and line up on the same legs
  (knees up, lower legs hanging down, feet resting on the "o"):
  - `reading` — `design/mascot_reading_logo.jpg` → `frontend/src/assets/logo-mascot.png` (looks at you, closed book)
  - `hiding` — `design/mascot_hiding_logo.jpg` → `frontend/src/assets/logo-mascot-hiding.png` (face behind an open book);
    scaled x1.04 so its legs match the reading pose.
  Cut from the pictures with the original pixel colours (no recolouring). The outer outline is rebuilt as an even
  ~5px ring around the coloured area (letter outlines that touched it in the pictures are gone), and each image
  carries a clean soft shadow: the mascot's own silhouette moved 9px down / 3px right at 35% black, only near the
  bottom, so it lies flush on the "B"/"o".
  Transparent PNG. These two are used **only in the logo** (`Wordmark.jsx`).
- **Mascot on its own (everywhere without the logo)**: the owner's standalone drawings, `components/Mascot.jsx`
  (`<img>` with `pose`, `size` = height px):
  - `reading` (default) — `design/reading_mascot.png` (clean, transparent) → `src/assets/mascot.png`: top bar logo
    (`Wordmark placement="end"`), profile pictures, book cards without a photo, chat list, favicons
    (`public/favicon.png` 64px, `public/apple-touch-icon.png` 180px)
  - `hiding` — `design/cover_face_mascot.jpg` (cut from its green background, ground shadow kept) →
    `src/assets/mascot-hiding.png`: empty pages (`EmptyState`: no results, page not found)
  - `agent` — `design/agent_mascot_wave.png` (waving, "find me a book" speech bubble) → `src/assets/agent-mascot.png`:
    the button in the agent panel on Explore My Stats that opens Bazz the book agent; on hover/focus it waves with
    `design/agent_mascot_wave2.png` → `src/assets/agent-mascot-wave.png` (same frame, arm raised differently),
    taking turns so it keeps waving
  - waving (`components/WavingMascot.jsx`, owner 2026-12-19): the reading mascot on the Market banner and the About page
    waves while the mouse is over it. Only the raised arm is cut from `agent_mascot_wave.png` / `agent_mascot_wave2.png`
    (`src/assets/mascot-arm-a.png`, `-b.png`), without the "find me a book" bubble, which belongs to Bazz.
- **Top bar** (owner, 2026-12-25): Market (a word), then icons: the person, messages, alerts bell. Their names stay as tooltips
  and for screen readers. The person opens a menu (`components/ProfileMenu.jsx`): picture, name and email (→ my profile), the
  language, Log out. The number of new messages / alerts is a gold circle on the icon's corner (`.with-count`).
  Settings on the profile is a gear.
- **Profile picture**: `design/profile_pic.jpeg` (round orange face in a green ring) → cut to a transparent circle,
  `src/assets/profile-pic.png` (240px): next to the name on my profile and on public profiles,
  when the reader has no picture of their own.
- **Logo = `components/Wordmark.jsx`**: the word "BookBazz" (Lilita One) with the mascot **sitting on top of the first
  "o", its back towards the "B", feet hanging over the "o"** (owner's pictures). Positioned in em (measured from the font:
  top of "o" = 0.73em above the text box bottom; image height 1.045em, bottom 0.592em, left -0.09em = feet 0.1em into
  the "o", shadow below them), so it scales with font size.
  Two placements: `placement="seat"` (landing page, mascot on the "o") and `placement="end"` (top bar: the clean
  standalone reading mascot right after "BookBazz", feet on the baseline, no pose swap).
  `hiding` prop swaps to the hiding pose (both images stacked; instant swap, **no fade**). **Landing page: the mascot
  hides its face while the password box is focused (typing) or hovered.**
  History: original jpeg -> SVG bookworm -> SVG fluffy reader -> owner's drawing (2026-12-14) -> owner's logo pictures
  with hanging legs, shading and shadows (final, 2026-12-15).
- **Font reference**: `design/font1.jpeg` — **"Ellak"** by Ideal Eksis, a chunky hand-drawn all-caps display font.
  It is a **commercial font** — only use it if the owner has a license file. Fallback for headings:
  a free Google Font with a similar feel (e.g. *Lilita One* or *Luckiest Guy*); body text: a readable sans (e.g. *Nunito*).
  Use the display font for logo/headings only.
- **Calm bookshop look (owner, 2026-12-19; on `main` and live, the earlier cartoon look is kept in the branch `original-design`)** — after
  `design/desgin_idea2.jpg`, look only, no features changed. Tokens in `frontend/src/styles/global.css`:
  - Green `#14382f` (headings, main buttons, top bar, stats strip, Market banner, footer, login side), hover `#23594a`, mint `#eaf3ee`
    (quiet surfaces), page `#fdfcf9`, white cards, gold `#eeb044` (the accent: badges, the tabs' dot line; TRADE is orange `#ec9b36`).
  - Thin 1px lines (`--line`; `--line-control` for inputs/buttons, 3:1), soft shadows (`--shadow`, `--shadow-lg`).
    Corners: `--radius` 10px (panels), `--radius-sm` 6px (controls), 3px covers; **no pill shapes** (owner).
  - Fonts, self-hosted via `@fontsource`: headings **Frank Ruhl Libre** (Latin + Hebrew; Lora for Cyrillic), text
    **Rubik**, **Lilita One only in the wordmark** (the mascot's seat is measured from it). "Bazz" in the logo is gold.
  - Prices are plain bold figures (`.price`), in ₪ (`formatPrice` in `src/lib/labels.js`). No price stickers.
  - `components/Icon.jsx` = all small line icons (no emoji or ✕ ← → characters as icons);
    `components/BookStack.jsx` = the drawn pile of books (Market banner, under the mascot).
  - **The shelf** (2026-12-19): `components/Bookshelf.jsx` (login page: a drawn row of books, edge to edge; books near the
    mouse slide up; a low still shelf on phones) and readers' pages (`.book-grid.on-shelves`: a green shelf line under
    every row of covers, no boxes). The **Market keeps a box around each listing** (owner). CSS: `styles/bookshelf.css`.
  - `components/Footer.jsx`: small green bar (owner): logo, links in 3 tight columns, "© <year> BookBazz™ by Nitush". The idea of
    the site and the sources (GitHub, Open Library, OpenStreetMap) are on `/about` (`pages/About.jsx`). Only true
    information: no invented contact details, policies or social links.
  - **About page** (owner, 2026-12-27): one part of the site per screen (`PARTS` in `About.jsx`): words on one side, a drawn picture on the
    other, uncovered while scrolling (`--p` from `lib/scrollReveal.js`, the movement itself is CSS). Then the sources and
    *Contact us*: a title, a message and the writer's email (all required; `ContactDialog.jsx` → `POST /api/contact/`, `users/contact.py`), emailed to `CONTACT_EMAIL`. That
    address is only in Render's settings and `.env`: never in the code, on the page or in an answer. Limits: 5 an hour each, 50 a day in all. A new feature of the site goes there too. The covers are the film's (`intro/Cover.jsx`).
  - Motion: short (≤ 0.25s) and only for feedback; `prefers-reduced-motion` respected.
  Sentence-case headings, no all-caps labels. Page CSS files are imported after `global.css` (see `main.jsx`).
- **Screen sizes (owner, 2026-12-17)**: checked at 360/390/430 (phones), 768 (tablet), 1024/1366 (laptops),
  1920 and 2560 (monitors), both languages, no sideways scrolling on any page. Layout widths are in **rem**
  (`--page: 73.75rem`, cards, sidebar, panels), and big monitors raise the base text size (`html` font-size 17px at
  ≥1600, 19px at ≥1880, 22px at ≥2300), so the whole site grows like a zoom instead of sitting in a strip; phones to
  laptops keep 16px. Listing page: photo column `min(26rem, 44%)`; ≤640px one column with a smaller centred photo
  (title + price on the first screen). Market tools get their own row ≤480px. Login page ≤860px: the language
  button sits in the top corner of the green area (it used to overlap the login card on phones). New fixed widths: use rem, not px
  (borders, shadows, icons may stay px). Bundle book rows use `<bdi>` for the title (an LTR `<li>` in a Hebrew page
  pushed its number off the screen).
  **2026-12-19:** `styles/responsive.css` (imported last in `main.jsx`) holds the device rules: fingers
  (`pointer: coarse` → tap targets about 44px), phones held sideways (low top bar, one-line Market banner, login form beside the
  green area), 320px phones. The compact phone top bar starts at ≤580px. 4K without scaling (≥3200px wide and
  ≥1500px high) uses a 32px base. Covers, icons and the mascot are sized in rem too (the `size` props are px at 16px text).
