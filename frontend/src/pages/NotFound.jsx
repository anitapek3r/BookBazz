import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import { translate as t } from "../i18n";

export default function NotFound() {
  return (
    <div className="page">
      <EmptyState title={t("This page isn't on our shelves")}>
        <p className="muted">{t("The link may be old, or the book was sold.")}</p>
        <Link to="/market" className="btn btn-primary">
          {t("Back to the Market")}
        </Link>
      </EmptyState>
    </div>
  );
}
