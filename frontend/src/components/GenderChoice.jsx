import { N_, useT } from "../i18n";

const GENDERS = [
  ["M", N_("Male")],
  ["F", N_("Female")],
];

/**
 * Male / Female as two toggle chips (radio buttons). Used only for grammar: Hebrew addresses a man and a woman
 * differently ("אתה מוכר" / "את מוכרת"). Put it inside a <fieldset> with a <legend>.
 */
export default function GenderChoice({ value, onChange, name = "gender", disabled = false, required = false }) {
  const { t } = useT();
  return (
    <div className="genre-chips gender-choice">
      {GENDERS.map(([code, label]) => (
        <label key={code} className={`chip ${value === code ? "on" : ""}`}>
          <input
            type="radio"
            name={name}
            value={code}
            checked={value === code}
            onChange={() => onChange(code)}
            disabled={disabled}
            required={required}
          />
          {t(label)}
        </label>
      ))}
    </div>
  );
}
