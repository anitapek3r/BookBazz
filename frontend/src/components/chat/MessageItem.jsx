import Icon from "../Icon";
import { mediaUrl } from "../../api/client";
import { formatChatTime, formatPrice } from "../../lib/labels";
import { noteText } from "./systemText";
import { translate as t, N_ } from "../../i18n";

/**
 * One item in the chat timeline. Text/photo bubbles for people, centred notes for system messages,
 * and cards for the TRADE steps. joinsAbove / joinsBelow: the same person also wrote the message before / after it. A trade card shows its buttons only when it is the current step of
 * the open trade AND it's this user's turn (`trade.waiting_for`) — the server checks this again anyway.
 */
export default function MessageItem({
  message,
  me,
  trade,
  onTrade,
  onReport,
  busy,
  joinsAbove = false,
  joinsBelow = false,
}) {
  const mine = message.sender?.id === me.id;
  const time = formatChatTime(message.created_at);
  const fresh = message.fresh ? "fresh" : "";
  const live = trade && message.payload?.trade_id === trade.id && trade.is_open;
  const myTurn = live && trade.waiting_for === me.id;

  if (message.kind === "TEXT" || message.kind === "IMAGE") {
    return (
      <li
        className={`bubble-row ${mine ? "mine" : ""} ${joinsAbove ? "joins-above" : ""} ${joinsBelow ? "joins-below" : ""} ${fresh}`}
      >
        <div className="bubble-line">
          <div className="bubble">
            <span className="visually-hidden">{mine ? t("Me:") : `${message.sender?.display_name ?? ""}:`}</span>
            {message.image && (
              <a href={mediaUrl(message.image)} target="_blank" rel="noreferrer" className="bubble-photo">
                <img src={mediaUrl(message.image)} alt={t("Photo sent in the chat")} loading="lazy" />
              </a>
            )}
            {message.text && <p dir="auto">{message.text}</p>}
          </div>
          {!mine && message.sender && (
            <button
              type="button"
              className="text-button bubble-report"
              aria-label={t("Report this message")}
              onClick={() => onReport({ kind: "MESSAGE", id: message.id })}
            >
              {t("Report")}
            </button>
          )}
        </div>
        {!joinsBelow && <time>{time}</time>}
      </li>
    );
  }

  if (message.kind === "SYSTEM") {
    return (
      <li className={`system-note ${fresh}`}>
        <p dir={noteDir(message)}>{noteText(message.kind, message.text, message.payload)}</p>
        <time>{time}</time>
      </li>
    );
  }

  // ------------------------------------------------------------------ trade cards
  let actions = null;
  if (myTurn && message.kind === "TRADE_REQUEST" && trade.status === "PENDING") {
    actions = (
      <div className="trade-actions">
        <button
          type="button"
          className="btn btn-green"
          disabled={busy}
          onClick={() => onTrade("respond", { accept: true })}
        >
          {t("Yes, let's trade")}
        </button>
        <button type="button" className="btn" disabled={busy} onClick={() => onTrade("respond", { accept: false })}>
          {t("No")}
        </button>
      </div>
    );
  }
  if (myTurn && message.kind === "TRADE_SELECTION" && trade.status === "AWAITING_BUYER") {
    actions = (
      <div className="trade-actions">
        <button
          type="button"
          className="btn btn-green"
          disabled={busy}
          onClick={() => onTrade("confirm", { approve: true })}
        >
          {t("Approve the trade")}
        </button>
        <button type="button" className="btn" disabled={busy} onClick={() => onTrade("confirm", { approve: false })}>
          {t("Reject")}
        </button>
      </div>
    );
  }

  // the green light runs around a request, for both people, until it is answered or cancelled
  const waiting = live && message.kind === "TRADE_REQUEST" && trade.status === "PENDING" ? "waiting" : "";

  return (
    <li className={`trade-card trade-${message.kind.toLowerCase()} ${waiting} ${fresh}`}>
      <p className="trade-card-label">{t(TRADE_LABELS[message.kind])}</p>
      {/* the agreed trade shows only the two books and who gives each */}
      {message.kind !== "TRADE_CONFIRMED" && (
        <p dir={noteDir(message)} className="trade-card-text">
          {noteText(message.kind, message.text, message.payload)}
        </p>
      )}

      {message.kind === "TRADE_MATCHES" && (
        <ul className="trade-matches">
          {message.payload.matches.map((m) => (
            <li key={m.id} className="trade-match">
              <BookThumb book={m} />
              <span className="trade-match-text">
                <strong dir="auto">{m.title}</strong>
                <span className="muted" dir="auto">
                  {m.author}
                </span>
                {m.in_bundle && (
                  <span className="tag tag-bundle">
                    {t("Found in a bundle: {titles}", { titles: m.matched_titles.join(", ") })}
                  </span>
                )}
                {!m.in_bundle && m.is_bundle && <span className="tag tag-bundle">{t("Bundle")}</span>}
              </span>
              <span className="trade-match-price">{formatPrice(m.price)}</span>
              {myTurn && trade.status === "MATCHING" && (
                <button
                  type="button"
                  className="btn btn-small btn-primary"
                  disabled={busy}
                  onClick={() => onTrade("select", { listing_id: m.id })}
                >
                  {t("Choose")}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {message.kind === "TRADE_SELECTION" && message.payload.listing && (
        <div className="trade-match single">
          <BookThumb book={message.payload.listing} />
          <span className="trade-match-text">
            <strong dir="auto">{message.payload.listing.title}</strong>
            <span className="muted">{message.payload.listing.author}</span>
          </span>
        </div>
      )}

      {message.kind === "TRADE_CONFIRMED" && (
        <div className="trade-swap">
          <SwapSide
            label={t("{name} gives", { name: message.payload.values?.seller || t("Seller") })}
            book={message.payload.seller_gives}
          />
          <span className="trade-swap-arrow" aria-hidden="true">
            <Icon name="swap" size={26} />
          </span>
          <SwapSide
            label={t("{name} gives", { name: message.payload.values?.buyer || t("Buyer") })}
            book={message.payload.buyer_gives}
          />
        </div>
      )}

      {actions}
      <time>{time}</time>
    </li>
  );
}

// Notes written from an event are in the reader's language: follow the page direction. Older notes (stored
// English text) decide their direction from their content.
const noteDir = (message) => (message.payload?.event ? undefined : "auto");

const TRADE_LABELS = {
  TRADE_REQUEST: N_("Trade request"),
  TRADE_MATCHES: N_("Matching books"),
  TRADE_SELECTION: N_("Book chosen"),
  TRADE_CONFIRMED: N_("Trade agreed"),
};

function BookThumb({ book }) {
  return (
    <span className="trade-thumb" aria-hidden="true">
      {book?.cover_photo && (
        <img src={mediaUrl(book.cover_photo)} alt="" onError={(e) => (e.currentTarget.style.visibility = "hidden")} />
      )}
    </span>
  );
}

function SwapSide({ label, book }) {
  return (
    <div className="trade-swap-side">
      <span className="muted">{label}</span>
      <BookThumb book={book} />
      <strong dir="auto">{book ? book.title : t("(deleted)")}</strong>
    </div>
  );
}
