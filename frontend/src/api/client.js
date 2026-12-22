import axios from "axios";
import { getLanguage, translate as t, N_ } from "../i18n";

export const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const ACCESS = "bookbazz.access";
const REFRESH = "bookbazz.refresh";
const IN_COOKIE = "cookie";

// localStorage can be unavailable (private mode, some embedded browsers): fall back to memory.
const memory = {};
const store = {
  get: (k) => {
    try {
      return localStorage.getItem(k);
    } catch {
      return memory[k] ?? null;
    }
  },
  set: (k, v) => {
    try {
      localStorage.setItem(k, v);
    } catch {
      memory[k] = v;
    }
  },
  remove: (k) => {
    try {
      localStorage.removeItem(k);
    } catch {
      delete memory[k];
    }
  },
};

export const tokens = {
  get access() {
    return store.get(ACCESS);
  },
  get refresh() {
    return store.get(REFRESH);
  },
  // On the real site the server keeps the refresh token in an HTTP-only cookie that this code can't read;
  // then we only remember that there is one.
  save({ access, refresh, refresh_cookie }) {
    if (access) store.set(ACCESS, access);
    if (refresh_cookie) store.set(REFRESH, IN_COOKIE);
    else if (refresh) store.set(REFRESH, refresh);
  },
  clear() {
    store.remove(ACCESS);
    store.remove(REFRESH);
  },
};

const api = axios.create({ baseURL: `${API_URL}/api`, withCredentials: true });

/** POST /auth/refresh/ or /auth/logout/ with the refresh token: ours, or the cookie the browser adds by itself. */
const postRefresh = (path, refresh) =>
  axios.post(`${API_URL}/api/auth/${path}/`, refresh === IN_COOKIE ? {} : { refresh }, { withCredentials: true });

// ---- "Waking up the server…"
// Render's free plan puts the server to sleep after 15 minutes without visitors; the next request then takes up to
// a minute. A request that is still waiting after SLOW_MS, when the server hasn't answered anything for a while,
// means it is waking up (an AI answer that is just slow doesn't count: the server was awake).
const SLOW_MS = 3500;
const ASLEEP_AFTER_MS = 14 * 60 * 1000;
let lastAnswerAt = 0; // never answered yet = may be asleep
let waitingSlow = 0;
const wakingListeners = new Set();

function changeWaiting(delta) {
  const before = waitingSlow > 0;
  waitingSlow += delta;
  if (before !== waitingSlow > 0) wakingListeners.forEach((fn) => fn(waitingSlow > 0));
}

/** Subscribe to "the server is waking up" (true) / "it answered" (false). Returns the unsubscribe function. */
export function onServerWaking(fn) {
  wakingListeners.add(fn);
  return () => wakingListeners.delete(fn);
}

function startWaitTimer(config) {
  clearTimeout(config._slowTimer);
  if (Date.now() - lastAnswerAt < ASLEEP_AFTER_MS) return;
  config._slowTimer = setTimeout(() => {
    config._slow = true;
    changeWaiting(1);
  }, SLOW_MS);
}

function stopWaitTimer(config) {
  lastAnswerAt = Date.now();
  if (!config) return;
  clearTimeout(config._slowTimer);
  if (config._slow) {
    config._slow = false;
    changeWaiting(-1);
  }
}

api.interceptors.request.use((config) => {
  config._access = tokens.access;
  if (config._access) config.headers.Authorization = `Bearer ${config._access}`;
  config.headers["Accept-Language"] = getLanguage(); // server errors and Bazz answer in the site language
  startWaitTimer(config);
  return config;
});

let onLoggedOut = () => {};
export function setLoggedOutHandler(fn) {
  onLoggedOut = fn;
}

// A password change ends the old tokens on the server before its answer (with the new ones) arrives:
// refreshing waits for it, so it doesn't try the old token in between.
let replacing = Promise.resolve();
export function replaceTokens(request) {
  replacing = request.then(
    (res) => tokens.save(res.data),
    () => {},
  );
  return request;
}

// Only one tab refreshes at a time: they share the tokens, and each refresh token works once.
const oneTabAtATime = (fn) => (navigator.locks ? navigator.locks.request("bookbazz.refresh", fn) : fn());

/** When the 15-minute access token expires: a new pair for the refresh token. Logs out if the session has ended. */
let refreshing = null;
export function refreshAccessToken() {
  if (!refreshing) {
    const before = tokens.access;
    refreshing = replacing
      .then(() =>
        oneTabAtATime(async () => {
          if (tokens.access && tokens.access !== before) return tokens.access; // another tab was first
          const res = await postRefresh("refresh", tokens.refresh);
          tokens.save(res.data);
          return res.data.access;
        }),
      )
      .catch((error) => {
        if (isRefused(error) || !tokens.refresh) {
          tokens.clear();
          onLoggedOut();
        }
        throw error;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

/** Tell the server to end this device's session; the tokens here are gone either way. */
export function endSession() {
  const refresh = tokens.refresh;
  tokens.clear();
  if (refresh) postRefresh("logout", refresh).catch(() => {});
}

/** Is the access token past its end time (or seconds from it)? The time is written in the token itself. */
export function accessExpired() {
  try {
    const { exp } = JSON.parse(atob(tokens.access.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return exp * 1000 < Date.now() + 10000;
  } catch {
    return false; // not readable: let the server decide
  }
}

/** Did the server end the session, rather than not answering, failing or asking to slow down? */
export const isRefused = (error) => error?.response?.status === 401;

// 401 from these means "wrong password" or similar, not "the access token expired"
const NO_REFRESH = /^\/auth\/(login|register|demo|refresh|logout|password\/(forgot|reset)|email\/confirm)\/$/;

api.interceptors.response.use(
  (res) => {
    stopWaitTimer(res.config);
    return res;
  },
  async (error) => {
    const original = error.config;
    if (error.response) stopWaitTimer(original);
    else if (original) {
      // no answer at all (network error / server down): stop waiting for this request, but don't count it as awake
      clearTimeout(original._slowTimer);
      if (original._slow) {
        original._slow = false;
        changeWaiting(-1);
      }
    }
    if (error.response?.status === 401 && tokens.refresh && !original._retried && !NO_REFRESH.test(original.url)) {
      original._retried = true;
      try {
        if (tokens.access === original._access) await refreshAccessToken();
      } catch {
        return Promise.reject(error);
      }
      return api(original); // the request interceptor adds the new token
    }
    return Promise.reject(error);
  },
);

/** Image URLs from the API may be relative ("/media/...") — make them absolute. */
export function mediaUrl(url) {
  if (!url) return null;
  return url.startsWith("http") ? url : `${API_URL}${url}`;
}

/** Turn a DRF error response into one readable sentence. */
export function errorMessage(error, fallback) {
  fallback = fallback || t("Something went wrong. Try again.");
  const data = error?.response?.data;
  if (!error?.response) return t("Can't reach the BookBazz server. Is it running?");
  if (!data) return fallback;
  if (typeof data === "string") return fallback;
  if (data.detail) return data.detail;
  const [field, value] = Object.entries(data)[0] || [];
  const text = Array.isArray(value) ? value[0] : typeof value === "string" ? value : null;
  if (!text) return fallback;
  return field === "non_field_errors" ? text : `${prettyField(field)}: ${text}`;
}

const FIELD_NAMES = {
  uploaded_photos: N_("Photos"),
  bundle_items: N_("Books in the bundle"),
  display_name: N_("Name"),
  email: N_("Email"),
  password: N_("Password"),
  title: N_("Title"),
  author: N_("Author"),
  condition: N_("Condition"),
  language: N_("Language"),
  genres: N_("Genres"),
  price: N_("Price"),
  final_price: N_("Final price"),
  details: N_("Details"),
  isbn: "ISBN",
  image: N_("Photo"),
  text: N_("Message"),
  cover_url: N_("Cover"),
  listing_id: N_("Book"),
};

function prettyField(field) {
  if (FIELD_NAMES[field]) return t(FIELD_NAMES[field]);
  return field.charAt(0).toUpperCase() + field.slice(1).replace(/_/g, " ");
}

export default api;
