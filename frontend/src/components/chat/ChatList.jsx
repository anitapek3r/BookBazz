import { NavLink } from "react-router-dom";
import { mediaUrl } from "../../api/client";
import { formatChatTime } from "../../lib/labels";
import Mascot from "../Mascot";

/** Left column of the Messages page: all my chats, newest activity first. */
export default function ChatList({ conversations, activeId }) {
  return (
    <ul className="chat-list" aria-label="Your chats">
      {conversations.map((c) => (
        <li key={c.id}>
          <NavLink to={`/messages/${c.id}`} className="chat-list-item">
            <span className="chat-list-cover" aria-hidden="true">
              {c.listing?.cover_photo ? <img src={mediaUrl(c.listing.cover_photo)} alt="" /> : <Mascot size={34} />}
            </span>
            <span className="chat-list-text">
              <span className="chat-list-top">
                <strong dir="auto">{c.other_user?.display_name || "Deleted user"}</strong>
                {c.last_message && <time className="muted">{formatChatTime(c.last_message.created_at)}</time>}
              </span>
              <span className="chat-list-book" dir="auto">
                {c.listing ? c.listing.title : "Book no longer listed"}
              </span>
              <span className="chat-list-preview muted" dir="auto">
                {c.active_trade ? "Trade in progress" : c.last_message?.preview || "No messages yet"}
              </span>
            </span>
            {c.unread_count > 0 && String(c.id) !== String(activeId) && (
              <span className="badge" aria-label={`${c.unread_count} unread`}>
                {c.unread_count}
              </span>
            )}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}
