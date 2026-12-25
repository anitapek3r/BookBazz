import { LANGUAGES, useT } from "../i18n";
import MorphSelect from "./MorphSelect";

const OPTIONS = Object.entries(LANGUAGES).map(([code, { label }]) => [code, label]);

/** A globe that opens into the site's languages, each in its own words. For the pages without the top bar's menu. */
export default function LanguageSwitch({ className = "" }) {
  const { lang, setLanguage, t } = useT();
  const label = t("Site language: {language}", { language: LANGUAGES[lang].label });
  return (
    <MorphSelect
      icon="globe"
      className={`lang-switch ${className}`}
      value={lang}
      options={OPTIONS}
      onChange={setLanguage}
      label={label}
      title={label}
    />
  );
}
