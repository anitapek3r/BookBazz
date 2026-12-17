import { translate as t } from "../i18n";

export default function Spinner({ label }) {
  return (
    <div role="status">
      <div className="spinner" />
      <span className="visually-hidden">{label || t("Loading")}</span>
    </div>
  );
}
