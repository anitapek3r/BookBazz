import { translate as t, translatePlural as tn } from "../../i18n";

/**
 * Trade notes in the reader's language. The server stores what happened as data
 * (payload.event + payload.values, e.g. {event: "declined", values: {name: "Noa"}}) next to an English sentence;
 * the two people in a chat may use different site languages, so each browser writes the sentence itself.
 * Older messages without an event show the stored text.
 * values.gender is that of {name} (Hebrew verbs: "Noa declined" = דחתה, "Daniel declined" = דחה).
 */
export function noteText(kind, text, payload) {
  const v = payload?.values;
  const g = v?.gender;
  switch (payload?.event) {
    case "request":
      return t("{name} wants to trade for “{title}”. Do you accept?", v, g);
    case "declined":
      return t("{name} declined the trade request.", v, g);
    case "no_matches":
      return t("No matching books found: none of {buyer}'s books for sale are on {seller}'s wishlist.", v);
    case "matches":
      // the one who accepts is the seller, who then chooses: one gender for both sentences
      return `${tn("{name} accepted! {count} match found.", "{name} accepted! {count} matches found.", v.count, v, g)} ${t(
        "{seller}, choose the one you want.",
        v,
        g,
      )}`;
    case "selection":
      return t("{name} chose “{title}”. {buyer}, do you confirm the trade?", v, g);
    case "rejected":
      return t("{name} rejected the trade.", v, g);
    case "confirmed":
      return t("Trade agreed! {seller} gives “{seller_title}” and {buyer} gives “{buyer_title}”.", {
        ...v,
        seller_title: payload.seller_gives?.title ?? t("(deleted)"),
        buyer_title: payload.buyer_gives?.title ?? t("(deleted)"),
      });
    case "cancelled":
      return t("{name} cancelled the trade request.", v, g);
    default:
      if (kind === "TRADE_MATCHES" && text) return text.split("\n")[0]; // old messages: first line only
      return text;
  }
}

/** The chat list's one-line preview of the last message. */
export function previewText(last) {
  if (!last) return "";
  if (last.payload?.event) return noteText(last.kind, last.preview, last.payload);
  if (!last.preview && last.kind === "IMAGE") return `📷 ${t("Photo")}`;
  if (last.preview === "📷 Photo") return `📷 ${t("Photo")}`;
  return last.preview;
}
