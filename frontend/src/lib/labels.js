import { getLocale, translate as t, N_ } from "../i18n";

export const CONDITIONS = [
  ["NEW", N_("New")],
  ["LIKE_NEW", N_("Like new")],
  ["VERY_GOOD", N_("Very good")],
  ["GOOD", N_("Good")],
  ["ACCEPTABLE", N_("Acceptable")],
];

export const LANGUAGES = [
  ["EN", N_("English")],
  ["HE", N_("Hebrew")],
  ["RU", N_("Russian")],
  ["OTHER", N_("Other")],
];

const conditionMap = Object.fromEntries(CONDITIONS);
const languageMap = Object.fromEntries(LANGUAGES);

// Labels are stored in English (the keys above) and translated when shown.
export const conditionLabel = (code) => (conditionMap[code] ? t(conditionMap[code]) : code);
export const languageLabel = (code) => (languageMap[code] ? t(languageMap[code]) : code);
/** Genre names come from the API in English; show them in the site language. */
export const genreLabel = (name) => t(name);
/** Genres in the alphabetical order of the site language. */
export const sortGenres = (genres) =>
  [...genres].sort(
    (a, b) =>
      (a.name === "Other") - (b.name === "Other") || // "Other" always last
      genreLabel(a.name).localeCompare(genreLabel(b.name), getLocale()),
  );

export function formatPrice(value) {
  const n = Number(value);
  if (Number.isNaN(n)) return value;
  return `₪${n % 1 === 0 ? n.toFixed(0) : n.toFixed(2)}`;
}

export function formatDate(iso) {
  return new Date(iso).toLocaleDateString(getLocale(), { day: "numeric", month: "short", year: "numeric" });
}

/** Chat times: "14:05" today, "Yesterday", or "12 Dec". */
export function formatChatTime(iso) {
  const d = new Date(iso);
  const now = new Date();
  const sameDay = d.toDateString() === now.toDateString();
  if (sameDay) return d.toLocaleTimeString(getLocale(), { hour: "2-digit", minute: "2-digit" });
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (d.toDateString() === yesterday.toDateString()) return t("Yesterday");
  return d.toLocaleDateString(getLocale(), { day: "numeric", month: "short" });
}
