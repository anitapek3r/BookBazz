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
