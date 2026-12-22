// npm run i18n:check — every text the site shows (t("…"), tn("…", "…"), N_("…")) must have a Hebrew translation
// in src/i18n/he.js, and every placeholder ({name}) must appear in both. Genre names come from the API and are
// listed in GENRES below (they must match backend/books/migrations: the 24 seeded genres).
// A Hebrew entry may be { m, f } (male / female form, see src/i18n/index.jsx); both are checked. Slash forms like
// "בחר/י" are refused: the site knows the user's gender, so it writes the right form instead.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import he from "../src/i18n/he.js";

const GENRES = [
  "Adventure",
  "Biography & Memoir",
  "Children's",
  "Classics",
  "Comics & Graphic Novels",
  "Cooking",
  "Fantasy",
  "Fiction",
  "Historical Fiction",
  "History",
  "Horror",
  "Humor",
  "Manga",
  "Mystery & Thriller",
  "Non-fiction",
  "Other",
  "Philosophy",
  "Poetry",
  "Religion & Spirituality",
  "Romance",
  "Science",
  "Science Fiction",
  "Self-help",
  "Textbooks & Education",
  "Young Adult",
];

const files = [];
(function walk(dir) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path);
    else if (/\.jsx?$/.test(name) && name !== "he.js") files.push(path);
  }
})(fileURLToPath(new URL("../src", import.meta.url)));

const STRING = String.raw`"((?:[^"\\]|\\.)*)"`;
const SINGLE = new RegExp(String.raw`\b(?:t|N_|translate)\(\s*${STRING}`, "g");
const PLURAL = new RegExp(String.raw`\b(?:tn|translatePlural)\(\s*${STRING}\s*,\s*${STRING}`, "g");

// text written straight into the page, <p>Hello</p> instead of <p>{t("Hello")}</p>: nobody would ever translate it
const RAW = />([^<>{}=;()]*[A-Za-z]{3,}[^<>{}=;()]*)<\//g;
const NAMES = ["Bazz"]; // the logo

const raw = [];
const used = new Map(); // text -> first file
for (const file of files) {
  const src = readFileSync(file, "utf8");
  if (file.endsWith(".jsx"))
    for (const m of src.matchAll(RAW)) if (!NAMES.includes(m[1].trim())) raw.push(`${file}: ${m[1].trim()}`);
  for (const m of src.matchAll(SINGLE)) if (!used.has(m[1])) used.set(m[1], file);
  for (const m of src.matchAll(PLURAL)) for (const s of [m[1], m[2]]) if (!used.has(s)) used.set(s, file);
}
for (const g of GENRES) if (!used.has(g)) used.set(g, "genres");

const placeholders = (s) =>
  [...s.matchAll(/\{(\w+)\}/g)]
    .map((m) => m[1])
    .sort()
    .join(",");
const SLASH_FORM = /[\u0590-\u05FF]["'׳]?\/[\u0590-\u05FF]/; // e.g. את/ה, בחר/י, סופר/ת
const forms = (value) => (typeof value === "object" && value !== null ? [value.m, value.f] : [value]);

const missing = [];
const badPlaceholders = [];
const badForms = [];
for (const [text, file] of used) {
  if (!(text in he)) missing.push(`${file.replace(/.*\/src\//, "src/")}: ${JSON.stringify(text)}`);
  else
    for (const hebrewText of forms(he[text])) {
      if (typeof hebrewText !== "string" || !hebrewText) {
        badForms.push(`${JSON.stringify(text)} (a gendered entry needs both m and f)`);
        continue;
      }
      if (SLASH_FORM.test(hebrewText)) badForms.push(`${JSON.stringify(text)} (slash form: ${hebrewText})`);
      // the Hebrew may drop {count} (e.g. "{count} book" → "ספר אחד"), but nothing else, and may not add any
      const en = new Set(placeholders(text).split(",").filter(Boolean));
      const hebrew = new Set(placeholders(hebrewText).split(",").filter(Boolean));
      const added = [...hebrew].some((p) => !en.has(p));
      const dropped = [...en].some((p) => !hebrew.has(p) && p !== "count");
      if (added || dropped) badPlaceholders.push(JSON.stringify(text));
    }
}
const unused = Object.keys(he).filter((k) => !used.has(k));

if (missing.length) console.log(`Missing Hebrew (${missing.length}):\n  ` + missing.join("\n  "));
if (raw.length) console.log(`Not in t("…") (${raw.length}):\n  ` + raw.join("\n  "));
if (badPlaceholders.length)
  console.log(`Placeholders differ (${badPlaceholders.length}):\n  ` + badPlaceholders.join("\n  "));
if (badForms.length) console.log(`Bad Hebrew forms (${badForms.length}):\n  ` + badForms.join("\n  "));
if (unused.length)
  console.log(`Not used anymore (${unused.length}):\n  ` + unused.map((k) => JSON.stringify(k)).join("\n  "));
console.log(`${used.size} texts, ${used.size - missing.length} translated.`);
process.exit(raw.length || missing.length || badPlaceholders.length || badForms.length ? 1 : 0);
