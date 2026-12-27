import { useState } from "react";
import agentUrl from "../assets/agent-mascot.png";
import BookStack from "../components/BookStack";
import ContactDialog from "../components/ContactDialog";
import Icon from "../components/Icon";
import Mascot from "../components/Mascot";
import WavingMascot from "../components/WavingMascot";
import Cover, { BOOKS } from "../intro/Cover";
import IntroButton from "../intro/IntroButton";
import { formatPrice } from "../lib/labels";
import { useScrollReveal } from "../lib/scrollReveal";
import "../styles/about.css";
import { translate as t, N_ } from "../i18n";

const GITHUB = "https://github.com/anitapek3r/BookBazz";

const SPINES = ["#23594a", "#ec9b36", "#8c2f23", "#eeb044", "#2f8f70", "#fbecc9"];

/** What the site has, one part per screen: [id, title, text, colour of the picture, picture]. */
const PARTS = [
  {
    id: "idea",
    title: N_("The idea"),
    text: N_(
      "Many good books are read once and then stay on the shelf. BookBazz helps them reach someone who wants to read them, and helps you find your next book.",
    ),
    tone: "green",
    picture: () => (
      <div className="about-pile">
        <Mascot size={170} />
        <BookStack rows={3} />
      </div>
    ),
  },
  {
    id: "market",
    title: N_("Buy and sell"),
    text: N_(
      "The Market has the books all readers sell, one by one or as a full series. Search by title or author, or filter by language, genre, condition and a city near you.",
    ),
    tone: "mint",
    picture: () => (
      <div className="about-covers">
        {["dracula", "pride", "alice", "women"].map((book) => (
          <div key={book}>
            <Cover book={book} />
            <b>{formatPrice(BOOKS[book][2])}</b>
          </div>
        ))}
      </div>
    ),
  },
  {
    id: "chat",
    title: N_("Chat with the seller"),
    text: N_(
      "Every deal is made between two readers. Write to the seller, send photos, and agree on the price and where to meet. The site takes no payment.",
    ),
    tone: "green",
    picture: () => (
      <div className="about-chat">
        <span className="mine">{t("Hi! Is Pride and Prejudice still for sale?")}</span>
        <span>{t("It is, and it looks like new.")}</span>
        <span className="mine">{t("Great. Tomorrow at the train station?")}</span>
        <span>{t("Works for me!")}</span>
      </div>
    ),
  },
  {
    id: "trade",
    title: N_("How a trade works"),
    text: N_(
      "Either side can ask for a trade in the chat. If the other side agrees, BookBazz checks which of the buyer's books are on the seller's wishlist. The seller chooses one of them, and the buyer approves.",
    ),
    tone: "orange",
    picture: () => (
      <div className="about-swap">
        <Cover book="emma" />
        <Icon name="swap" size={44} />
        <Cover book="pride" />
      </div>
    ),
  },
  {
    id: "wishlist",
    title: N_("A wishlist that keeps looking"),
    text: N_(
      "Add the books you want to your wishlist. When one of them is put up for sale, the bell at the top of the page tells you.",
    ),
    tone: "mint",
    picture: () => (
      <div className="about-alert">
        <Cover book="moby" />
        <p>
          <Icon name="bell" size={22} /> {t("Moby-Dick is for sale")}
        </p>
      </div>
    ),
  },
  {
    id: "bazz",
    title: N_("Bazz, the book agent"),
    text: N_(
      "Not sure what to read? Bazz uses AI to find books that are for sale right now, by what you like or by your own words. He also answers questions about the site.",
    ),
    tone: "green",
    picture: () => <img className="about-bazz" src={agentUrl} alt="" />,
  },
  {
    id: "shelf",
    title: N_("From a photo to a book for sale"),
    text: N_(
      "Take a photo of a whole shelf, and the AI lists the titles and authors it can read. Each book you keep becomes a private draft, until you add photos, condition and price. One book? Scan its barcode or its cover.",
    ),
    tone: "mint",
    picture: () => (
      <div className="about-shelf">
        <Icon name="camera" size={44} />
        <div>
          {SPINES.map((colour, i) => (
            <i key={colour} style={{ background: colour, height: `${[88, 100, 78, 94, 84, 97][i]}%` }} />
          ))}
        </div>
      </div>
    ),
  },
  {
    id: "safety",
    title: N_("Safe and private"),
    text: N_(
      "Other readers never see your email address. You can block a reader, and report a reader, a book or a message to the moderators. In Settings you can delete your account for good.",
    ),
    tone: "green",
    picture: () => <Mascot size={250} pose="hiding" />,
  },
];

// The free services whose data the site shows.
const SOURCES = [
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

const Outside = ({ href, children, ...rest }) => (
  <a href={href} target="_blank" rel="noreferrer" {...rest}>
    {children}
  </a>
);

/** /about: the idea of the site, everything it has, its sources and how to reach me (linked from the footer). */
export default function About() {
  const page = useScrollReveal();
  const [writing, setWriting] = useState(false);
  return (
    <div className="page about" ref={page}>
      <header className="about-head">
        <WavingMascot size={150} />
        <h1>{t("About the site")}</h1>
        <p>{t("Buy, sell and trade secondhand books with other readers.")}</p>
        <IntroButton />
      </header>

      {PARTS.map(({ id, title, text, tone, picture }) => (
        <section key={id} id={id} className="about-part" data-reveal>
          <div className="about-text">
            <h2>{t(title)}</h2>
            <p>{t(text)}</p>
          </div>
          <div className={`about-picture ${tone}`} aria-hidden="true">
            {picture()}
          </div>
        </section>
      ))}

      <section className="about-sources">
        <h2>{t("Sources")}</h2>
        <ul>
          {SOURCES.map(([href, label, text]) => (
            <li key={href}>
              <Outside href={href}>{t(label)}</Outside>
              <span className="muted">{t(text)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="about-contact" id="contact">
        <h2>{t("Contact us")}</h2>
        <p>{t("BookBazz is a student project. Found a mistake, or have an idea? You can write to us here.")}</p>
        <div>
          <button type="button" className="btn btn-orange" onClick={() => setWriting(true)}>
            <Icon name="chat" /> {t("Contact us")}
          </button>
          <Outside href={GITHUB} className="btn about-code">
            {t("Source code on GitHub")}
          </Outside>
        </div>
      </section>
      <ContactDialog open={writing} onClose={() => setWriting(false)} />
    </div>
  );
}
