import { Link } from "react-router-dom";
import Icon from "./Icon";
import LegalLinks from "./LegalLinks";
import Wordmark from "./Wordmark";
import { translate as t, N_ } from "../i18n";

// Three columns of up to three links, filled top to bottom.
const LINKS = [
  ["/market", N_("Book Market")],
  ["/profile/add?library=SELL", N_("Add a book to sell")],
  ["/profile?library=BUY", N_("Wishlist")],
  ["/profile", N_("My profile")],
  ["/profile/stats", N_("My stats")],
  ["/messages", N_("Messages")],
  ["/about", N_("About the site")],
];

const toTop = () => window.scrollTo({ top: 0 });

/** Footer of the logged-in pages (not the chat, which fills the screen). */
export default function Footer() {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <Wordmark placement="end" />
        <ul>
          {LINKS.map(([to, label]) => (
            <li key={to}>
              {/* the new page opens at its top, not where the footer was */}
              <Link to={to} onClick={toTop}>
                {t(label)}
              </Link>
            </li>
          ))}
        </ul>
        <p>
          {t("© {year} {brand} by {name}. All rights reserved.", {
            year: new Date().getFullYear(),
            brand: "BookBazz™",
            name: "Nitush",
          })}
          <LegalLinks />
        </p>
        <button type="button" onClick={toTop}>
          {t("Back to top")} <Icon name="up" size={16} />
        </button>
      </div>
    </footer>
  );
}
