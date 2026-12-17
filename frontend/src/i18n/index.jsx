/**
 * Site language: English or Hebrew.
 *
 * gettext style: the English text is the key — t("Log out") — and he.js maps it to Hebrew. A text with no Hebrew
 * yet falls back to English (`npm run i18n:check` lists those). Placeholders: t("Hi, {name}!", { name }).
 * Plurals: tn("{count} book", "{count} books", n).
 *
 * Gender: Hebrew writes "you" and verbs differently for a man and a woman, so a Hebrew entry may be
 * { m: "…", f: "…" } instead of a string. Texts about the logged-in user use their gender (setMyGender, from
 * AuthContext); texts about someone else pass that person's as the 3rd argument: t(text, { name }, other.gender).
 * Gender "M" / "F"; unknown ("") uses the masculine form, the usual default in Hebrew.
 *
 * The choice is saved in the browser; the first visit follows the browser's language. Hebrew sets
 * <html dir="rtl">, so the whole layout mirrors. The API gets the same language (Accept-Language header),
 * so error messages and Bazz answer in it too.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import he from "./he";

export const LANGUAGES = {
  en: { label: "English", dir: "ltr", locale: "en-GB" },
  he: { label: "עברית", dir: "rtl", locale: "he-IL" },
};
const DICTIONARIES = { en: {}, he };
const KEY = "bookbazz.language";

function saved() {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

function initialLanguage() {
  const choice = saved();
  if (choice && LANGUAGES[choice]) return choice;
  const browser = (typeof navigator !== "undefined" && navigator.language) || "en";
  return browser.toLowerCase().startsWith("he") || browser.toLowerCase().startsWith("iw") ? "he" : "en";
}

// The current language, readable outside React too (the API client, date formatting).
let current = initialLanguage();
export const getLanguage = () => current;
export const getLocale = () => LANGUAGES[current].locale;

function apply(lang) {
  current = lang;
  document.documentElement.lang = lang;
  document.documentElement.dir = LANGUAGES[lang].dir;
}
apply(current);

// In Hebrew, a Latin name or title inside a sentence ("“The Lord of the Rings” של Daniel") is wrapped in Unicode
// isolates (FSI … PDI, invisible), so it is laid out as one unit and quotes/punctuation stay in place on wrap.
const LATIN = /[A-Za-z]/;
const isolate = (value) => (current === "he" && LATIN.test(value) ? `\u2068${value}\u2069` : value);

function fill(text, vars) {
  if (!vars) return text;
  return text.replace(/\{(\w+)\}/g, (match, name) => (name in vars ? isolate(String(vars[name])) : match));
}

/** Marks a text for translation without translating it yet (labels in constant lists, translated when shown). */
export const N_ = (text) => text;

// The logged-in user's gender ("M" / "F" / ""), set by AuthContext when the user loads or changes it.
let myGender = "";
export const setMyGender = (gender) => {
  myGender = gender || "";
};

/**
 * Translate an English text into the current language. Usable anywhere (not only in components).
 * `gender`: of the person the text is about; leave it out for texts about the logged-in user.
 */
export function translate(text, vars, gender = myGender) {
  let found = DICTIONARIES[current][text];
  if (found && typeof found === "object") found = gender === "F" ? found.f : found.m;
  return fill(found ?? text, vars);
}

/** Plural: picks the English form by count, then translates it. */
export function translatePlural(one, other, count, vars, gender) {
  return translate(count === 1 ? one : other, { count, ...vars }, gender);
}

const I18nContext = createContext(null);

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(current);

  const setLanguage = useCallback((next) => {
    if (!LANGUAGES[next]) return;
    apply(next);
    try {
      localStorage.setItem(KEY, next);
    } catch {
      /* private mode: the choice lasts until the page is closed */
    }
    setLang(next);
  }, []);

  useEffect(() => {
    document.title = translate("BookBazz — buy, sell and trade secondhand books");
  }, [lang]);

  const value = useMemo(
    () => ({ lang, dir: LANGUAGES[lang].dir, locale: LANGUAGES[lang].locale, setLanguage }),
    [lang, setLanguage],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

/** In components: const { t, tn, lang } = useT(); — re-renders when the language changes. */
export function useT() {
  const ctx = useContext(I18nContext);
  return { ...ctx, t: translate, tn: translatePlural };
}
