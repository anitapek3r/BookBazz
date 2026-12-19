import { Link } from "react-router-dom";
import { translate as t, N_ } from "../i18n";

const LINKS = [
  ["/privacy", N_("Privacy policy")],
  ["/terms", N_("Terms of use")],
  ["/contact", N_("Contact")],
];

/** Links to the privacy policy, the terms and the contact page. `newTab`: next to a form, so nothing typed is lost. */
export default function LegalLinks({ newTab = false, contact = true }) {
  return (
    <span className="legal-links">
      {LINKS.filter(([to]) => contact || to !== "/contact").map(([to, label]) => (
        <Link
          key={to}
          to={to}
          {...(newTab ? { target: "_blank", rel: "noreferrer" } : { onClick: () => window.scrollTo({ top: 0 }) })}
        >
          {t(label)}
        </Link>
      ))}
    </span>
  );
}
