import Icon from "./Icon";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useT } from "../i18n";
import { formatDate, formatPrice, languageLabel } from "../lib/labels";
import { useRealtime } from "../realtime/RealtimeContext";
import BookCover from "./BookCover";
import { fillFrom } from "../lib/originFill";

/**
 * Wishlist alerts in the top bar: a bell with the number of new alerts. Opening it lists the books from my wishlist
 * that are for sale now (GET /api/alerts/) and marks them as seen. New alerts arrive live over the WebSocket.
 * ✕ deletes one alert (DELETE /api/alerts/<id>/), "Clear all" deletes them all (DELETE /api/alerts/).
 */
export default function AlertsBell() {
  const { user } = useAuth();
  const { t, tn } = useT();
  const location = useLocation();
  const panelId = useId();
  const wrapRef = useRef(null);
  const buttonRef = useRef(null);
  const [open, setOpen] = useState(false);
  const [alerts, setAlerts] = useState([]);
  const [unseen, setUnseen] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    const res = await api.get("/alerts/");
    setAlerts(res.data.results);
    setUnseen(res.data.unseen_count);
    return res.data;
  }, []);

  useEffect(() => {
    if (user) load().catch(() => {});
  }, [user, load]);

  useRealtime((event) => {
    if (event.type === "reconnected") load().catch(() => {});
    if (event.type !== "alert") return;
    setAlerts((list) => [event.alert, ...list.filter((a) => a.id !== event.alert.id)]);
    setUnseen(event.unseen_count);
  });

  async function toggle() {
    if (open) return setOpen(false);
    setOpen(true);
    setError("");
    setLoading(true);
    try {
      const data = await load(); // fresh: books sold meanwhile are gone
      if (data.unseen_count > 0) {
        // keep the "New" marks while the panel is open; the badge clears
        const res = await api.post("/alerts/read/", {});
        setUnseen(res.data.unseen_count);
      }
    } catch (err) {
      setError(errorMessage(err, t("Couldn't load alerts.")));
    } finally {
      setLoading(false);
    }
  }

  async function remove(id) {
    setError("");
    try {
      const res = await api.delete(`/alerts/${id}/`);
      setAlerts((list) => list.filter((a) => a.id !== id));
      setUnseen(res.data.unseen_count);
    } catch (err) {
      setError(errorMessage(err, t("Couldn't delete the alert.")));
    }
  }

  async function clearAll() {
    setError("");
    try {
      const res = await api.delete("/alerts/");
      setAlerts([]);
      setUnseen(res.data.unseen_count);
    } catch (err) {
      setError(errorMessage(err, t("Couldn't delete the alert.")));
    }
  }

  // close on navigation, outside click and Escape
  useEffect(() => setOpen(false), [location.pathname]);
  useEffect(() => {
    if (!open) return;
    const onClick = (e) => wrapRef.current && !wrapRef.current.contains(e.target) && setOpen(false);
    const onKey = (e) => {
      if (e.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="alerts" ref={wrapRef}>
      <button
        ref={buttonRef}
        type="button"
        className="alerts-bell origin-fill"
        onPointerEnter={fillFrom}
        onPointerDown={fillFrom}
        aria-expanded={open}
        aria-controls={panelId}
        title={t("Wishlist alerts")}
        onClick={toggle}
      >
        <span className="visually-hidden">{t("Wishlist alerts")}</span>
        <span className="with-count">
          <svg viewBox="0 0 24 24" width="1.25rem" height="1.25rem" aria-hidden="true">
            <path
              d="M12 3a6 6 0 0 0-6 6v3.6L4.3 16a1 1 0 0 0 .9 1.5h13.6a1 1 0 0 0 .9-1.5L18 12.6V9a6 6 0 0 0-6-6Zm-2.5 16a2.5 2.5 0 0 0 5 0"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinejoin="round"
            />
          </svg>
          {unseen > 0 && (
            <span className="badge" aria-label={tn("{count} new alert", "{count} new alerts", unseen)}>
              {unseen > 99 ? "99+" : unseen}
            </span>
          )}
        </span>
      </button>

      {open && (
        <section id={panelId} className="alerts-panel" aria-labelledby={`${panelId}-title`}>
          <div className="alerts-head">
            <h2 id={`${panelId}-title`} className="alerts-title">
              {t("Wishlist alerts")}
            </h2>
            {alerts.length > 0 && (
              <button type="button" className="btn btn-ghost btn-small alerts-clear" onClick={clearAll}>
                {t("Clear all")}
              </button>
            )}
          </div>
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          {!error && alerts.length === 0 && !loading && (
            <p className="alerts-empty muted">
              {t("No alerts yet. When someone lists a book from your wishlist, it shows up here.")}
            </p>
          )}
          {alerts.length > 0 && (
            <ul className="alerts-list">
              {alerts.map((alert) => (
                <AlertItem key={alert.id} alert={alert} t={t} onRemove={() => remove(alert.id)} />
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}

function AlertItem({ alert, t, onRemove }) {
  const { listing, wish } = alert;
  return (
    <li className={alert.seen ? "" : "is-new"}>
      <Link to={`/listings/${listing.id}`} className="alert-item">
        <BookCover src={listing.cover_photo} size={44} />
        <span className="alert-text">
          <strong>{t("“{title}” from your wishlist is for sale", { title: wish.title })}</strong>
          {alert.in_bundle && (
            <span className="alert-line">{t("Inside the bundle “{bundle}”", { bundle: listing.title })}</span>
          )}
          <span className="alert-line muted">
            {t(
              "{name} sells it for {price}",
              { name: listing.owner.display_name, price: formatPrice(listing.price) },
              listing.owner.gender,
            )}
            {" · "}
            {languageLabel(listing.language)}
            {" · "}
            {formatDate(alert.created_at)}
          </span>
        </span>
        {!alert.seen && <span className="alert-new">{t("New")}</span>}
      </Link>
      <button
        type="button"
        className="alert-remove"
        onClick={onRemove}
        aria-label={t("Delete alert: “{title}”", { title: alert.wish.title })}
        title={t("Delete alert")}
      >
        <Icon name="close" size={14} />
      </button>
    </li>
  );
}
