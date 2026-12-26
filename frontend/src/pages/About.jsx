import IntroButton from "../intro/IntroButton";
import WavingMascot from "../components/WavingMascot";
import "../styles/about.css";
import { translate as t, N_ } from "../i18n";

const ACTIONS = [
  [N_("Sell"), N_("single books or full series.")],
  [N_("Buy"), N_("a pre-loved book.")],
  [N_("Trade"), N_("books with other users.")],
];

// The project's code and the free services whose data the site shows.
const SOURCES = [
  [
    "https://github.com/anitapek3r/BookBazz",
    N_("Source code on GitHub"),
    N_("All the code of this site, open to read."),
  ],
  [
    "https://openlibrary.org",
    N_("Book covers: Open Library"),
    N_("The covers of wishlist books and the details found by barcode."),
  ],
  [
    "https://www.openstreetmap.org/copyright",
    N_("City search © OpenStreetMap contributors"),
    N_("Finds pickup cities and books for sale near a city."),
  ],
];

/** /about — the idea of the site and the sources it uses (linked from the footer). */
export default function About() {
  return (
    <div className="page about">
      <header className="about-head">
        <h1>{t("About the site")}</h1>
        <WavingMascot size={120} />
      </header>

      <section>
        <h2>{t("The idea")}</h2>
        <p>
          {t(
            "Many good books are read once and then stay on the shelf. BookBazz helps them reach someone who wants to read them, and helps you find your next book.",
          )}
        </p>
        <ul className="about-actions">
          {ACTIONS.map(([action, text]) => (
            <li key={action}>
              <strong>{t(action)}</strong> {t(text)}
            </li>
          ))}
        </ul>
        <IntroButton />
      </section>

      <section>
        <h2>{t("How a trade works")}</h2>
        <p>
          {t(
            "Either side can ask for a trade in the chat. If the other side agrees, BookBazz checks which of the buyer's books are on the seller's wishlist. The seller chooses one of them, and the buyer approves.",
          )}
        </p>
      </section>

      <section>
        <h2>{t("Sources")}</h2>
        <ul className="about-sources">
          {SOURCES.map(([href, label, text]) => (
            <li key={href}>
              <a href={href} target="_blank" rel="noreferrer">
                {t(label)}
              </a>
              <span className="muted">{t(text)}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
