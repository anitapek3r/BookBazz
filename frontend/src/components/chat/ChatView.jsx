import Icon from "../Icon";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { errorMessage } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { formatPrice } from "../../lib/labels";
import { useRealtime, useRealtimeState } from "../../realtime/RealtimeContext";
import Modal from "../Modal";
import { BlockDialog, ReportDialog, SafetyTips } from "../Safety";
import Spinner from "../Spinner";
import MessageItem from "./MessageItem";
import { translate as t, N_ } from "../../i18n";

const MAX_MB = 5;
const STATUS_TEXT = {
  PENDING: N_("waiting for an answer"),
  MATCHING: N_("the seller is choosing a book"),
  AWAITING_BUYER: N_("waiting for the buyer to approve"),
};

/** One open chat: header with TRADE, the message timeline (live), and the composer (text + photo). */
export default function ChatView({ conversationId, onChanged }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { setOpenConversation, refreshUnread } = useRealtimeState();
  const [chat, setChat] = useState(null);
  const [missing, setMissing] = useState(false);
  const [messages, setMessages] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [trade, setTrade] = useState(null);
  const [text, setText] = useState("");
  const [photo, setPhoto] = useState(null); // {file, url}
  const [sending, setSending] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [reporting, setReporting] = useState(null); // {kind, id}
  const [blocking, setBlocking] = useState(null); // the other user
  const menu = useRef(null);
  const bottom = useRef(null);
  const timeline = useRef(null);
  const stickToBottom = useRef(true);

  // ------------------------------------------------------------------ load
  useEffect(() => {
    setChat(null);
    setMessages([]);
    setMissing(false);
    setError("");
    stickToBottom.current = true;
    setOpenConversation(conversationId);
    Promise.all([api.get(`/conversations/${conversationId}/`), api.get(`/conversations/${conversationId}/messages/`)])
      .then(([c, m]) => {
        setChat(c.data);
        setTrade(c.data.active_trade);
        setMessages(m.data.results);
        setHasMore(m.data.has_more);
        refreshUnread(); // opening the chat marked it read
        onChanged?.();
      })
      .catch(() => setMissing(true));
    return () => setOpenConversation(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [conversationId]);

  const addMessage = useCallback((message) => {
    setMessages((list) => (list.some((m) => m.id === message.id) ? list : [...list, message]));
  }, []);

  // ------------------------------------------------------------------ live events
  useRealtime((event) => {
    if (event.conversation_id !== Number(conversationId)) return;
    if (event.type === "message") addMessage(event.message);
    if (event.type === "trade") setTrade(event.trade.is_open ? event.trade : null);
  });

  // keep the newest message in view (unless the user scrolled up to read older ones)
  useLayoutEffect(() => {
    if (stickToBottom.current) bottom.current?.scrollIntoView({ block: "end" });
  }, [messages, trade]);

  function onScroll() {
    const el = timeline.current;
    stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }

  async function loadEarlier() {
    const el = timeline.current;
    const before = el.scrollHeight;
    stickToBottom.current = false;
    const res = await api.get(`/conversations/${conversationId}/messages/`, { params: { before: messages[0].id } });
    setMessages((list) => [...res.data.results, ...list]);
    setHasMore(res.data.has_more);
    requestAnimationFrame(() => (el.scrollTop = el.scrollHeight - before)); // keep the reading position
  }

  // ------------------------------------------------------------------ sending
  function pickPhoto(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (file.size > MAX_MB * 1024 * 1024) return setError(t("Photos must be at most {mb} MB.", { mb: MAX_MB }));
    if (photo) URL.revokeObjectURL(photo.url);
    setPhoto({ file, url: URL.createObjectURL(file) });
    setError("");
  }

  async function send(e) {
    e?.preventDefault();
    if (sending || (!text.trim() && !photo)) return;
    setSending(true);
    setError("");
    try {
      let res;
      if (photo) {
        const data = new FormData();
        data.append("image", photo.file);
        if (text.trim()) data.append("text", text.trim());
        res = await api.post(`/conversations/${conversationId}/messages/`, data);
        URL.revokeObjectURL(photo.url);
        setPhoto(null);
      } else {
        res = await api.post(`/conversations/${conversationId}/messages/`, { text: text.trim() });
      }
      stickToBottom.current = true;
      addMessage(res.data);
      setText("");
      onChanged?.();
    } catch (err) {
      setError(errorMessage(err, t("Couldn't send the message.")));
    } finally {
      setSending(false);
    }
  }

  // ------------------------------------------------------------------ TRADE
  async function startTrade() {
    setBusy(true);
    setError("");
    try {
      const res = await api.post(`/conversations/${conversationId}/trade/`);
      stickToBottom.current = true;
      setTrade(res.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function tradeAction(action, body = {}) {
    if (!trade) return;
    setBusy(true);
    setError("");
    try {
      const res = await api.post(`/trades/${trade.id}/${action}/`, body);
      stickToBottom.current = true;
      setTrade(res.data.is_open ? res.data : null);
      onChanged?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function deleteChat() {
    await api.delete(`/conversations/${conversationId}/`);
    setConfirmDelete(false);
    onChanged?.();
    navigate("/messages");
  }

  if (missing) {
    return (
      <section className="chat-view chat-empty">
        <p>{t("This chat doesn't exist or isn't yours.")}</p>
        <Link to="/messages">{t("Back to your chats")}</Link>
      </section>
    );
  }
  if (!chat) {
    return (
      <section className="chat-view">
        <Spinner />
      </section>
    );
  }

  const other = chat.other_user;
  const listing = chat.listing;
  const canTrade = listing && listing.status === "ACTIVE" && !trade && chat.can_message;
  const choose = (action) => () => {
    menu.current.open = false;
    action();
  };
  const myTurn = trade && trade.waiting_for === user.id;
  const waitingName = trade && !myTurn ? other?.display_name : null;

  return (
    <section className="chat-view" aria-label={t("Chat with {name}", { name: other?.display_name })}>
      <header className="chat-head">
        <Link to="/messages" className="chat-back" aria-label={t("Back to your chats")}>
          <Icon name="back" size={22} className="arrow" />
        </Link>
        <div className="chat-head-text">
          {other ? (
            <Link to={`/users/${other.id}`} className="chat-head-name" dir="auto">
              {other.display_name}
            </Link>
          ) : (
            <span className="chat-head-name">{t("Deleted user")}</span>
          )}
          {listing ? (
            <Link to={`/listings/${listing.id}`} className="chat-head-book" dir="auto">
              {chat.my_role === "SELLER" ? t("Your book:") : t("About:")} {listing.title} ({formatPrice(listing.price)})
            </Link>
          ) : (
            <span className="muted">{t("The book from this chat was deleted")}</span>
          )}
        </div>
        <div className="chat-head-actions">
          {canTrade && (
            <button type="button" className="btn btn-primary trade-btn" onClick={startTrade} disabled={busy}>
              {t("TRADE")}
            </button>
          )}
          <details
            className="menu"
            ref={menu}
            onBlur={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false;
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") e.currentTarget.open = false;
            }}
          >
            <summary className="btn btn-small btn-ghost">{t("More")}</summary>
            <div className="menu-items">
              {other && (
                <>
                  <button type="button" onClick={choose(() => setReporting({ kind: "USER", id: other.id }))}>
                    {t("Report {name}", { name: other.display_name })}
                  </button>
                  <button type="button" onClick={choose(() => setBlocking(other))}>
                    {t("Block {name}", { name: other.display_name })}
                  </button>
                </>
              )}
              <button type="button" onClick={choose(() => setConfirmDelete(true))}>
                {t("Delete chat")}
              </button>
            </div>
          </details>
        </div>
      </header>
      <ReportDialog target={reporting} onClose={() => setReporting(null)} />
      <BlockDialog
        person={blocking}
        onClose={() => setBlocking(null)}
        onBlocked={() => {
          setBlocking(null);
          onChanged?.();
          navigate("/messages");
        }}
      />

      {trade && (
        <div className="trade-status" role="status">
          <span>
            <strong>{t("Trade in progress:")}</strong> {t(STATUS_TEXT[trade.status], null, trade.seller?.gender)}
            {myTurn && ` (${t("your turn")})`}
            {waitingName && ` (${t("waiting for {name}", { name: waitingName })})`}.
          </span>
          <button type="button" className="btn btn-small" onClick={() => tradeAction("cancel")} disabled={busy}>
            {t("Cancel trade")}
          </button>
        </div>
      )}

      <ol className="timeline" ref={timeline} onScroll={onScroll} aria-live="polite">
        {hasMore && (
          <li className="load-earlier">
            <button type="button" className="btn btn-small" onClick={loadEarlier}>
              {t("Load earlier messages")}
            </button>
          </li>
        )}
        {!hasMore && (
          <li className="system-note">
            <SafetyTips />
          </li>
        )}
        {messages.length === 0 && other && (
          <li className="system-note">
            <p>
              {t("Say hello to {name}.", { name: other?.display_name })}{" "}
              {canTrade && t("Or press TRADE to see if you have a book they want.", null, other?.gender)}
            </p>
          </li>
        )}
        {messages.map((m) => (
          <MessageItem
            key={m.id}
            message={m}
            me={user}
            trade={trade}
            onTrade={tradeAction}
            onReport={setReporting}
            busy={busy}
          />
        ))}
        <li ref={bottom} aria-hidden="true" />
      </ol>

      {error && (
        <p className="form-error chat-error" role="alert">
          {error}
        </p>
      )}

      {!chat.can_message && (
        <p className="composer composer-closed muted">
          {other ? t("You can't send messages in this chat.") : t("This account is no longer on BookBazz.")}
        </p>
      )}
      <form className="composer" onSubmit={send} hidden={!chat.can_message}>
        {photo && (
          <div className="composer-photo">
            <img src={photo.url} alt={t("Photo to send")} />
            <button
              type="button"
              className="photo-remove"
              aria-label={t("Remove photo")}
              onClick={() => {
                URL.revokeObjectURL(photo.url);
                setPhoto(null);
              }}
            >
              <Icon name="close" size={16} />
            </button>
          </div>
        )}
        <div className="composer-row">
          <label className="btn btn-small composer-icon" title={t("Send a photo")}>
            <Icon name="camera" size={20} />
            <span className="visually-hidden">{t("Add a photo")}</span>
            {/* on phones the browser offers "take photo" or "choose from gallery" */}
            <input type="file" accept="image/*" onChange={pickPhoto} hidden />
          </label>
          <label htmlFor="composer-text" className="visually-hidden">
            {t("Message")}
          </label>
          <textarea
            id="composer-text"
            dir="auto"
            rows={1}
            maxLength={2000}
            placeholder={t("Write a message")}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
          />
          <button type="submit" className="btn btn-green" disabled={sending || (!text.trim() && !photo)}>
            {t("Send")}
          </button>
        </div>
      </form>

      <Modal open={confirmDelete} onClose={() => setConfirmDelete(false)} title={t("Delete this chat?")}>
        <p>
          {t(
            "The chat and its history disappear for you. {name} keeps their copy. If they write again, the chat comes back with only the new messages.",
            { name: other?.display_name || t("Deleted user") },
          )}
        </p>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => setConfirmDelete(false)}>
            {t("Keep it")}
          </button>
          <button type="button" className="btn btn-danger" onClick={deleteChat}>
            {t("Delete chat")}
          </button>
        </div>
      </Modal>
    </section>
  );
}
