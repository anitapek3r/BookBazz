import { NavLink } from "react-router-dom";
import { formatChatTime } from "../../lib/labels";
import BookCover from "../BookCover";
import { previewText } from "./systemText";
import { translate as t } from "../../i18n";

/** Left column of the Messages page: all my chats, newest activity first. */
export default function ChatList({ conversations, activeId }) {
  return (
    <ul className="chat-list" aria-label={t("Your chats")}>
      {conversations.map((c) => (
        <li key={c.id}>
          <NavLink to={`/messages/${c.id}`} className="chat-list-item">
            <span className="chat-list-cover" aria-hidden="true">
              <BookCover src={c.listing?.cover_photo} size={34} />
            </span>
            <span className="chat-list-text">
              <span className="chat-list-top">
                <strong dir="auto">{c.other_user?.display_name || t("Deleted user")}</strong>
                {c.last_message && <time className="muted">{formatChatTime(c.last_message.created_at)}</time>}
              </span>
              <span className="chat-list-book" dir="auto">
                {c.listing ? c.listing.title : t("Book no longer listed")}
              </span>
              <span className="chat-list-preview muted" dir={c.last_message?.payload?.event ? undefined : "auto"}>
                {c.active_trade ? t("Trade in progress") : previewText(c.last_message) || t("No messages yet")}
              </span>
            </span>
            {c.unread_count > 0 && String(c.id) !== String(activeId) && (
              <span className="badge" aria-label={t("{count} unread", { count: c.unread_count })}>
                {c.unread_count}
              </span>
            )}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}
