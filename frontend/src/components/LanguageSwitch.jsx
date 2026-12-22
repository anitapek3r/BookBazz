import { LANGUAGES, useT } from "../i18n";
import { fillFrom } from "../lib/originFill";

/**
 * One button that switches to the other language (English ⇄ עברית).
 * fill: in the top bar, the button fills from where the mouse came in.
 */
export default function LanguageSwitch({ className = "", fill = false }) {
  const { lang, setLanguage, t } = useT();
  const other = lang === "he" ? "en" : "he";
  return (
    <button
      type="button"
      className={`btn btn-ghost btn-small lang-switch ${fill ? "origin-fill" : ""} ${className}`}
      onClick={() => setLanguage(other)}
      onPointerEnter={fill ? fillFrom : undefined}
      onPointerDown={fill ? fillFrom : undefined}
      lang={other}
      aria-label={t("Change the site language to {language}", { language: LANGUAGES[other].label })}
    >
      <svg viewBox="0 0 24 24" width="1rem" height="1rem" aria-hidden="true">
        <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="2" />
        <path
          d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
      </svg>
      <span className="lang-full">{LANGUAGES[other].label}</span>
      <span className="lang-short">{other === "he" ? "עב" : "EN"}</span>
    </button>
  );
}
