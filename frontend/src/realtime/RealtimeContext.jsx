import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import api, { accessExpired, API_URL, isRefused, refreshAccessToken, tokens } from "../api/client";
import { useAuth } from "../auth/AuthContext";

/**
 * One live WebSocket per logged-in user (ws://<api>/ws/chat/?token=<access JWT>).
 * The server pushes:
 *   {"type": "message", "conversation_id", "message"}   new chat message (also trade steps)
 *   {"type": "trade",   "conversation_id", "trade"}     a trade changed state
 * and after a lost connection is back, pages get {"type": "reconnected"}: load again what was missed.
 * Pages subscribe with useRealtime(handler). The context also keeps the unread count for the top-bar badge.
 * Reconnects automatically (with back-off). An expired token is refreshed before connecting: the server also closes
 * with code 4001 then, but on Render that answer gets lost and the connection hangs for 20 seconds.
 */
const RealtimeContext = createContext(null);
const WS_URL = (import.meta.env.VITE_WS_URL || API_URL.replace(/^http/, "ws")).replace(/\/$/, "");
const UNAUTHORIZED = 4001;
const STABLE_MS = 5000; // open for less than this = the server closed it right away

export function RealtimeProvider({ children }) {
  const { user } = useAuth();
  const [connected, setConnected] = useState(false);
  const [unread, setUnread] = useState(0);
  const listeners = useRef(new Set());
  const openConversation = useRef(null); // the chat currently on screen (its messages are read immediately)

  const refreshUnread = useCallback(() => {
    if (!tokens.access) return;
    api
      .get("/conversations/")
      .then((res) => setUnread(res.data.reduce((sum, c) => sum + c.unread_count, 0)))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!user) {
      setUnread(0);
      return undefined;
    }
    let socket = null;
    let retry = 0;
    let openedAt = 0;
    let wasOpen = false;
    let stopped = false;
    let pingTimer = null;
    let retryTimer = null;
    let unreadTimer = null;

    const scheduleUnread = () => {
      clearTimeout(unreadTimer);
      unreadTimer = setTimeout(refreshUnread, 300);
    };

    const connectLater = () => {
      retry += 1;
      retryTimer = setTimeout(connect, Math.min(1000 * 2 ** (retry - 1), 15000));
    };

    /** true = there is a new token. If the server didn't answer it tries again later; if it refused, the login is over. */
    const renewToken = async () => {
      try {
        await refreshAccessToken();
        return !stopped;
      } catch (err) {
        if (!stopped && !isRefused(err)) connectLater();
        return false;
      }
    };

    const connect = async () => {
      if (stopped) return;
      if (accessExpired() && !(await renewToken())) return;
      socket = new WebSocket(`${WS_URL}/ws/chat/?token=${encodeURIComponent(tokens.access || "")}`);
      socket.onopen = () => {
        openedAt = Date.now();
        setConnected(true);
        if (wasOpen) listeners.current.forEach((fn) => fn({ type: "reconnected" }));
        wasOpen = true;
        refreshUnread(); // catch up on anything missed while disconnected
        pingTimer = setInterval(() => socket.readyState === 1 && socket.send('{"type":"ping"}'), 25000);
      };
      socket.onmessage = (e) => {
        let event;
        try {
          event = JSON.parse(e.data);
        } catch {
          return;
        }
        if (event.type === "pong") return;
        listeners.current.forEach((fn) => fn(event));
        if (event.type === "message" && event.message.sender?.id !== user.id) {
          if (openConversation.current === event.conversation_id) {
            api
              .post(`/conversations/${event.conversation_id}/read/`)
              .then(scheduleUnread)
              .catch(() => {});
          } else {
            scheduleUnread();
          }
        }
      };
      socket.onclose = async (e) => {
        clearInterval(pingTimer);
        setConnected(false);
        if (stopped) return;
        if (Date.now() - openedAt > STABLE_MS) retry = 0; // it did work: start again with short waits
        if (e.code === UNAUTHORIZED && !(await renewToken())) return;
        connectLater();
      };
    };

    connect();
    return () => {
      stopped = true;
      clearInterval(pingTimer);
      clearTimeout(retryTimer);
      clearTimeout(unreadTimer);
      socket?.close();
    };
  }, [user, refreshUnread]);

  const subscribe = useCallback((fn) => {
    listeners.current.add(fn);
    return () => listeners.current.delete(fn);
  }, []);

  const setOpenConversation = useCallback((id) => {
    // ids from the URL are strings, ids in live events are numbers
    openConversation.current = id == null ? null : Number(id);
  }, []);

  return (
    <RealtimeContext.Provider value={{ connected, unread, refreshUnread, subscribe, setOpenConversation }}>
      {children}
    </RealtimeContext.Provider>
  );
}

export function useRealtimeState() {
  return useContext(RealtimeContext);
}

/** Call `handler(event)` for every live event while the component is mounted. */
export function useRealtime(handler) {
  const { subscribe } = useContext(RealtimeContext);
  const ref = useRef(handler);
  useEffect(() => {
    ref.current = handler; // always call the newest handler without re-subscribing
  });
  useEffect(() => subscribe((event) => ref.current(event)), [subscribe]);
}
