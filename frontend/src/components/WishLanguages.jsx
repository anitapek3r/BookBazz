import { languageLabel, LANGUAGES } from "../lib/labels";
import { translate as t } from "../i18n";

/** The languages a wishlist form has chosen: the main one (its title/author are the book's own) + the others. */
export const chosenLanguages = (form) => [form.language, ...form.translations.map((b) => b.language)].filter(Boolean);

/** Turn a language on or off. Turning off the main one makes the next one the main one. Returns the changed fields. */
export function toggleLanguage(form, code) {
  const { language, translations } = form;
  if (!language) return { language: code };
  if (code !== language) {
    return translations.some((b) => b.language === code)
      ? { translations: translations.filter((b) => b.language !== code) }
      : { translations: [...translations, { language: code, title: "", author: "" }] };
  }
  const [next, ...rest] = translations;
  if (!next) return { language: "" };
  return {
    language: next.language,
    title: next.title || form.title,
    author: next.author || form.author,
    translations: rest,
  };
}

/** Wishlist form: the languages you'd read the book in (one or more). */
export function LanguageChips({ form, onToggle }) {
  const chosen = chosenLanguages(form);
  return (
    <fieldset className="field">
      <legend>{t("Languages you want (choose at least one)")}</legend>
      <div className="genre-chips">
        {LANGUAGES.map(([code]) => (
          <label key={code} className={`chip ${chosen.includes(code) ? "on" : ""}`}>
            <input type="checkbox" checked={chosen.includes(code)} onChange={() => onToggle(code)} />
            {languageLabel(code)}
          </label>
        ))}
      </div>
      <p className="hint">{t("You only get alerts for books in these languages.")}</p>
    </fieldset>
  );
}

/** Title and author of the book in each extra language (optional: an empty one uses the first title and author). */
export function OtherLanguages({ translations, onChange }) {
  if (!translations.length) return null;
  const set = (code, key, value) =>
    onChange(translations.map((b) => (b.language === code ? { ...b, [key]: value } : b)));
  return (
    <div className="wish-languages">
      {translations.map(({ language, title, author }) => (
        <div key={language} className="wish-language">
          <div className="field">
            <label htmlFor={`title-${language}`}>
              {t("Title ({language})", { language: languageLabel(language) })}
            </label>
            <input
              id={`title-${language}`}
              type="text"
              dir="auto"
              maxLength={200}
              value={title}
              onChange={(e) => set(language, "title", e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`author-${language}`}>
              {t("Author ({language})", { language: languageLabel(language) })}
            </label>
            <input
              id={`author-${language}`}
              type="text"
              dir="auto"
              maxLength={120}
              value={author}
              onChange={(e) => set(language, "author", e.target.value)}
            />
          </div>
        </div>
      ))}
      <p className="hint">
        {t("Write them as they appear on the book in that language. If you leave them empty, we use the ones above.")}
      </p>
    </div>
  );
}
