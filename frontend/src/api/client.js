import axios from "axios";
import { getLanguage, translate as t, N_ } from "../i18n";

export const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const ACCESS = "bookbazz.access";
const REFRESH = "bookbazz.refresh";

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
  save({ access, refresh }) {
    if (access) store.set(ACCESS, access);
    if (refresh) store.set(REFRESH, refresh);
  },
  clear() {
    store.remove(ACCESS);
    store.remove(REFRESH);
  },
};

const api = axios.create({ baseURL: `${API_URL}/api` });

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
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  config.headers["Accept-Language"] = getLanguage(); // server errors and Bazz answer in the site language
  startWaitTimer(config);
  return config;
});

// When the 30-minute access token expires, get a new one with the refresh token and retry once.
let refreshing = null;
export function refreshAccessToken() {
  if (!refreshing) {
    refreshing = axios
      .post(`${API_URL}/api/auth/refresh/`, { refresh: tokens.refresh })
      .then((res) => {
        tokens.save(res.data);
        return res.data.access;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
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

/** Did the server itself say no (4xx), rather than not answering or failing? */
export const isRefused = (error) => error?.response?.status >= 400 && error.response.status < 500;

let onLoggedOut = () => {};
export function setLoggedOutHandler(fn) {
  onLoggedOut = fn;
}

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
    // a 401 from these is their own answer (e.g. a wrong password); /auth/me/ is a normal request
    const isAuthCall = ["/auth/login/", "/auth/register/", "/auth/demo/"].includes(original?.url);
    if (error.response?.status === 401 && tokens.refresh && !original._retried && !isAuthCall) {
      original._retried = true;
      try {
        const access = await refreshAccessToken();
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch (refreshError) {
        // no answer or a server fault: keep the login, the next request tries again
        if (!isRefused(refreshError)) return Promise.reject(refreshError);
        tokens.clear(); // refused: the login is over
        onLoggedOut();
      }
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
