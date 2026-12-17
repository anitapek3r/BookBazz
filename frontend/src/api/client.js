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

api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  config.headers["Accept-Language"] = getLanguage(); // server errors and Bazz answer in the site language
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

let onLoggedOut = () => {};
export function setLoggedOutHandler(fn) {
  onLoggedOut = fn;
}

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    const isAuthCall = original?.url?.startsWith("/auth/");
    if (error.response?.status === 401 && tokens.refresh && !original._retried && !isAuthCall) {
      original._retried = true;
      try {
        const access = await refreshAccessToken();
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch {
        tokens.clear();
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
