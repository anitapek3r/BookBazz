import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../api/client";
import ChatList from "../components/chat/ChatList";
import ChatView from "../components/chat/ChatView";
import EmptyState from "../components/EmptyState";
import Spinner from "../components/Spinner";
import { useRealtime } from "../realtime/RealtimeContext";
import "../styles/messages.css";

/** /messages and /messages/:id — chat list on the left, the open chat on the right (one at a time on phones). */
export default function Messages() {
  const { id } = useParams();
  const [conversations, setConversations] = useState(null);

  const load = useCallback(() => {
    api
      .get("/conversations/")
      .then((res) => setConversations(res.data))
      .catch(() => setConversations([]));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  // any live message or trade change can reorder the list or change unread counts
  useRealtime(() => load());

  return (
    <div className={`messages-page ${id ? "has-chat" : ""}`}>
      <aside className="messages-list">
        <h1>Messages</h1>
        {!conversations ? (
          <Spinner />
        ) : conversations.length === 0 ? (
          <p className="muted messages-none">
            No chats yet. Open a book in the <Link to="/market">Market</Link> and message the seller.
          </p>
        ) : (
          <ChatList conversations={conversations} activeId={id} />
        )}
      </aside>

      {id ? (
        <ChatView key={id} conversationId={id} onChanged={load} />
      ) : (
        <section className="chat-view chat-empty">
          <EmptyState title="Pick a chat">
            <p className="muted">Your conversations with buyers and sellers show up here, live.</p>
          </EmptyState>
        </section>
      )}
    </div>
  );
}
