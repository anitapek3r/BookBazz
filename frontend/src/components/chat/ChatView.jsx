import Icon from "../Icon";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { errorMessage } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { formatPrice } from "../../lib/labels";
import { useRealtime, useRealtimeState } from "../../realtime/RealtimeContext";
import Modal from "../Modal";
import { BlockDialog, ReportDialog, SafetyTips } from "../Safety";
import { fillFrom } from "../../lib/originFill";
import ProfilePicture from "../ProfilePicture";
import Spinner from "../Spinner";
import MessageItem from "./MessageItem";
import { translate as t, N_ } from "../../i18n";

const MAX_MB = 5;
const STATUS_TEXT = {
  PENDING: N_("waiting for an answer"),
  MATCHING: N_("the seller is choosing a book"),
  AWAITING_BUYER: N_("waiting for the buyer to approve"),
};
const NEAR_BOTTOM = 80; // px from the end that still count as "reading the newest message"
const RUN_MS = 5 * 60 * 1000;

/** Two messages of one person, sent within 5 minutes, are drawn as one block (with one time under it). */
function sameRun(a, b) {
  const bubble = (m) => m && (m.kind === "TEXT" || m.kind === "IMAGE");
  return (
    bubble(a) &&
    bubble(b) &&
    a.sender?.id === b.sender?.id &&
    Math.abs(new Date(b.created_at) - new Date(a.created_at)) < RUN_MS
  );
}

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
  const [unseen, setUnseen] = useState(false); // something new arrived below while reading older messages
  const bottom = useRef(null);
  const timeline = useRef(null);
  const stickToBottom = useRef(true);
  const lastTop = useRef(0);
  const input = useRef(null);

  // ------------------------------------------------------------------ load
  useEffect(() => {
    setChat(null);
    setMessages([]);
    setMissing(false);
    setError("");
    setUnseen(false);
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

  // fresh: it arrived while the chat was open, so it slides in
  const addMessage = useCallback((message) => {
    setMessages((list) => (list.some((m) => m.id === message.id) ? list : [...list, { ...message, fresh: true }]));
  }, []);

  // the connection was lost for a while: add what was missed
  async function catchUp() {
    try {
      const [c, m] = await Promise.all([
        api.get(`/conversations/${conversationId}/`),
        api.get(`/conversations/${conversationId}/messages/`),
      ]);
      const latest = m.data.results;
      const known = new Set(messages.map((message) => message.id));
      setChat(c.data);
      setTrade(c.data.active_trade);
      if (latest.every((message) => known.has(message.id))) return;
      if (!stickToBottom.current) setUnseen(true);
      if (latest.some((message) => known.has(message.id))) {
        setMessages((list) => [...list.filter((message) => message.id < latest[0].id), ...latest]);
      } else {
        setMessages(latest); // more than a page was missed: "Load earlier messages" brings the rest
        setHasMore(m.data.has_more);
      }
      refreshUnread();
    } catch {
      // still offline: the next reconnection tries again
    }
  }

  // ------------------------------------------------------------------ live events
  useRealtime((event) => {
    if (event.type === "reconnected") return void catchUp();
    if (event.conversation_id !== Number(conversationId)) return;
    if (event.type === "message") {
      if (event.message.sender?.id === user.id) stickToBottom.current = true;
      if (!stickToBottom.current) setUnseen(true);
      addMessage(event.message);
    }
    if (event.type === "trade") setTrade(event.trade.is_open ? event.trade : null);
  });

  // keep the newest message in view (unless the user scrolled up to read older ones)
  useLayoutEffect(() => {
    if (!stickToBottom.current) return;
    if (messages.at(-1)?.fresh) toEnd();
    else bottom.current?.scrollIntoView({ block: "end" });
  }, [messages, trade]);

  function toEnd() {
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    stickToBottom.current = true;
    setUnseen(false);
    timeline.current?.scrollTo({ top: timeline.current.scrollHeight, behavior: still ? "auto" : "smooth" });
  }

  // a photo gets its height only when it has loaded, which pushes the newest message down
  function onPhotoLoad() {
    if (stickToBottom.current) bottom.current?.scrollIntoView({ block: "end" });
  }

  function onScroll() {
    const el = timeline.current;
    const atEnd = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM;
    if (atEnd) setUnseen(false);
    // only scrolling up stops following: on the way down it may still be gliding to the newest message
    if (atEnd) stickToBottom.current = true;
    else if (el.scrollTop < lastTop.current) stickToBottom.current = false;
    lastTop.current = el.scrollTop;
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
      input.current?.focus();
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
        <span className="chat-avatar" aria-hidden="true">
          {other?.picture ? <ProfilePicture src={other.picture} /> : (other?.display_name?.[0] ?? "?")}
        </span>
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
            <button type="button" className="trade-btn" onClick={startTrade} disabled={busy}>
              <span className="trade-points" aria-hidden="true">
                {Array.from({ length: 10 }, (_, i) => (
                  <i key={i} />
                ))}
              </span>
              <span className="trade-inner">{t("TRADE")}</span>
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

      <div className="timeline-area">
        <ol className="timeline" ref={timeline} onScroll={onScroll} onLoad={onPhotoLoad} aria-live="polite">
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
          {messages.map((m, i) => (
            <MessageItem
              key={m.id}
              message={m}
              me={user}
              trade={trade}
              onTrade={tradeAction}
              onReport={setReporting}
              busy={busy}
              joinsAbove={sameRun(messages[i - 1], m)}
              joinsBelow={sameRun(m, messages[i + 1])}
            />
          ))}
          <li ref={bottom} aria-hidden="true" />
        </ol>
        <button type="button" className={`new-message ${unseen ? "show" : ""}`} onClick={toEnd} inert={!unseen}>
          <Icon name="down" size={16} />
          {t("New message")}
        </button>
      </div>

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
          <label className="composer-icon" title={t("Send a photo")}>
            <Icon name="camera" size={20} />
            <span className="visually-hidden">{t("Add a photo")}</span>
            {/* on phones the browser offers "take photo" or "choose from gallery" */}
            <input type="file" accept="image/*" onChange={pickPhoto} hidden />
          </label>
          <label htmlFor="composer-text" className="visually-hidden">
            {t("Message")}
          </label>
          <textarea
            ref={input}
            id="composer-text"
            dir="auto"
            rows={1}
            maxLength={2000}
            placeholder={t("Write a message")}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                send();
              }
            }}
          />
          <button
            type="submit"
            className="composer-send"
            aria-label={t("Send")}
            title={t("Send")}
            disabled={sending || (!text.trim() && !photo)}
          >
            <Icon name="up" size={20} />
          </button>
        </div>
      </form>

      <Modal open={confirmDelete} onClose={() => setConfirmDelete(false)} title={t("Delete this chat?")}>
        <p>
          {t(
            "The chat and its history disappear for you. {name} keeps their copy. If they write again, the chat comes back with only the new messages.",
            { name: other?.display_name },
          )}
        </p>
        <div className="form-actions">
          <button type="button" className="btn btn-ghost" onClick={() => setConfirmDelete(false)}>
            {t("Keep it")}
          </button>
          <button
            type="button"
            className="btn btn-danger origin-fill fill-red"
            onPointerEnter={fillFrom}
            onPointerDown={fillFrom}
            onClick={deleteChat}
          >
            {t("Delete chat")}
          </button>
        </div>
      </Modal>
    </section>
  );
}
