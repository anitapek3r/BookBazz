import { useEffect, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { LANGUAGES, useT } from "../i18n";
import { fillFrom } from "../lib/originFill";
import Icon from "./Icon";
import ProfilePicture from "./ProfilePicture";
import "../styles/profile-menu.css";

/** The person in the top bar opens a small menu: who I am (a link to my profile), the site's language and Log out. */
export default function ProfileMenu() {
  const { user, logout } = useAuth();
  const { t, lang, setLanguage } = useT();
  const { pathname } = useLocation();
  const panelId = useId();
  const wrap = useRef(null);
  const button = useRef(null);
  const [open, setOpen] = useState(false);

  // close on navigation, outside click and Escape
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onClick = (e) => !wrap.current?.contains(e.target) && setOpen(false);
    const onKey = (e) => {
      if (e.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!user) return null;
  return (
    <div className="profile-menu" ref={wrap}>
      <button
        ref={button}
        type="button"
        className={`profile-menu-button origin-fill ${pathname.startsWith("/profile") ? "active" : ""}`}
        onPointerEnter={fillFrom}
        onPointerDown={fillFrom}
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={t("Profile")}
        title={t("Profile")}
        onClick={() => setOpen(!open)}
      >
        <Icon name="user" size={20} />
      </button>
      {open && (
        <div id={panelId} className="profile-menu-panel">
          <Link to="/profile" className="profile-menu-me" onClick={() => setOpen(false)}>
            <ProfilePicture src={user.picture} />
            <span className="profile-menu-text">
              <strong dir="auto">{user.display_name}</strong>
              <bdi className="muted" title={user.email}>
                {user.email}
              </bdi>
              <span className="profile-menu-go">{t("My profile")}</span>
            </span>
          </Link>
          <div className="profile-menu-row" role="group" aria-label={t("Language")}>
            <Icon name="globe" size={20} />
            {Object.entries(LANGUAGES).map(([code, { label }]) => (
              <button
                key={code}
                type="button"
                lang={code}
                aria-pressed={lang === code}
                onClick={() => setLanguage(code)}
              >
                {label}
              </button>
            ))}
          </div>
          <button type="button" className="profile-menu-logout" onClick={logout}>
            <Icon name="logout" size={20} />
            {t("Log out")}
          </button>
        </div>
      )}
    </div>
  );
}
