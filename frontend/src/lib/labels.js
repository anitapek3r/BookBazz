export const CONDITIONS = [
  ["NEW", "New"],
  ["LIKE_NEW", "Like new"],
  ["VERY_GOOD", "Very good"],
  ["GOOD", "Good"],
  ["ACCEPTABLE", "Acceptable"],
];

export const LANGUAGES = [
  ["EN", "English"],
  ["HE", "Hebrew"],
  ["RU", "Russian"],
  ["OTHER", "Other"],
];

const conditionMap = Object.fromEntries(CONDITIONS);
const languageMap = Object.fromEntries(LANGUAGES);

export const conditionLabel = (code) => conditionMap[code] || code;
export const languageLabel = (code) => languageMap[code] || code;

export function formatPrice(value) {
  const n = Number(value);
  if (Number.isNaN(n)) return value;
  return `₪${n % 1 === 0 ? n.toFixed(0) : n.toFixed(2)}`;
}

export function formatDate(iso) {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

/** Chat times: "14:05" today, "Yesterday", or "12 Dec". */
export function formatChatTime(iso) {
  const d = new Date(iso);
  const now = new Date();
  const sameDay = d.toDateString() === now.toDateString();
  if (sameDay) return d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (d.toDateString() === yesterday.toDateString()) return "Yesterday";
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}
