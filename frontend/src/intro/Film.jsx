import { useLayoutEffect, useRef } from "react";
import wave1 from "../assets/agent-mascot.png";
import wave2 from "../assets/agent-mascot-wave.png";
import Icon from "../components/Icon";
import Wordmark from "../components/Wordmark";
import { formatPrice } from "../lib/labels";
import { N_, translate as t } from "../i18n";
import { direct } from "./timeline";

// Old classics with covers drawn here: no publisher's cover is shown.
const BOOKS = {
  pride: [
    N_("Pride and Prejudice"),
    "Jane Austen",
    35,
    "#23594a",
    "#eeb044",
    "M4 11h40L24 27zM4 17v24h40V17L24 33z", // a letter, like the one Darcy writes
  ],
  dracula: [N_("Dracula"), "Bram Stoker", 30, "#8c2f23", "#fbecc9", "M31 6a21 21 0 1 0 12 32A18 18 0 0 1 31 6z"],
  emma: [N_("Emma"), "Jane Austen", 25, "#eeb044", "#14382f", "M24 42C-6 24 8 4 24 16 40 4 54 24 24 42z"],
  alice: [N_("Alice in Wonderland"), "Lewis Carroll", 28, "#2f6f8f", "#fdfcf9", "M24 4l17 22-17 22L7 26z"],
  moby: [N_("Moby-Dick"), "Herman Melville", 40, "#14382f", "#bfd3c9", "M4 30q10-14 20 0t20 0v6q-10 14-20 0t-20 0z"],
  women: [
    N_("Little Women"),
    "Louisa May Alcott",
    32,
    "#fce3c2",
    "#b3541e",
    "M8 10h6v36H8zm9 6h6v30h-6zm9-4h6v34h-6zm9 8h6v26h-6z",
  ],
};

function Cover({ book, a, className = "" }) {
  const [title, author, , paper, ink, shape] = BOOKS[book];
  return (
    <span className={`film-cover ${className}`} data-a={a} style={{ background: paper, color: ink }}>
      <b>{t(title)}</b>
      <svg viewBox="0 0 48 52">
        <path d={shape} fill="currentColor" />
      </svg>
      <i dir="ltr">{author}</i>
    </span>
  );
}

const Letters = ({ text, a }) =>
  [...text].map((letter, i) => (
    <span key={i} data-a={a}>
      {letter}
    </span>
  ));

function Mouse({ a }) {
  return (
    <svg className="film-mouse" data-a={a} viewBox="0 0 24 24">
      <path d="M4 2l16 11-7 1.2L9.4 21z" fill="#1b2925" stroke="#fff" strokeWidth="1.6" strokeLinejoin="round" />
    </svg>
  );
}

function Caption({ a, title, children }) {
  return (
    <div className="film-cap">
      <h3 data-a={a}>{title}</h3>
      <p data-a={a}>{children}</p>
    </div>
  );
}

function ChatHead({ trade }) {
  return (
    <div className="film-chat-head">
      <span className="film-face">{t("Daniel")[0]}</span>
      <b>{t("Daniel")}</b>
      <span className="film-trade" data-a={trade}>
        {t("TRADE")}
      </span>
    </div>
  );
}

const SPINES = ["#23594a", "#ec9b36", "#14382f", "#eeb044", "#2f8f70", "#14382f", "#fbecc9", "#c8551f"];

/** The moving picture. onReady gets the paused animations (timeline.js) every time they are made. */
export default function Film({ side, onReady }) {
  const ref = useRef(null);
  const ready = useRef(onReady);
  // The stage has a fixed size in px and is scaled to the width of the pop-up, like a picture
  useLayoutEffect(() => {
    const stage = ref.current;
    const fit = () => (stage.style.scale = stage.parentElement.clientWidth / stage.offsetWidth || 1);
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(stage.parentElement);
    observer.observe(stage); // another shape: the phone was turned
    return () => observer.disconnect();
  }, []);

  useLayoutEffect(() => {
    if (!ref.current.animate) return undefined; // a very old browser: the text under the film still explains the site
    const animations = direct(ref.current, side);
    ready.current(animations);
    return () => animations.forEach((a) => a.cancel());
  }, [side]);

  return (
    <div className="film-stage" ref={ref} aria-hidden="true">
      <div className="film-scene film-center on-green" data-a="s-name">
        <div data-a="name" className="film-name">
          <Wordmark />
        </div>
      </div>

      <div className="film-scene film-center on-green" data-a="s-promise">
        <div data-a="promise" className="film-big">
          <span data-a="promise-line">{t("Your next book")}</span>
          <span data-a="promise-line">{t("is on someone else's shelf.")}</span>
        </div>
        <div className="film-verbs">
          <b data-a="verb">{t("Buy it.")}</b>
          <b data-a="verb">{t("Chat about it.")}</b>
          <b data-a="verb">{t("Trade for it.")}</b>
        </div>
      </div>

      <div className="film-scene film-split" data-a="s-buy">
        <Caption a="buy-cap" title={t("Buy secondhand books")}>
          {t("Search the Market by title, author, language or a city near you.")}
        </Caption>
        <div className="film-panel" data-a="buy-panel">
          <div className="film-search">
            <Icon name="search" />
            <span>
              <Letters a="query" text={t("Pride and Prejudice")} />
            </span>
          </div>
          <div className="film-window">
            <div className="film-grid" data-a="buy-grid">
              {["dracula", "pride", "alice", "moby", "women", "emma"].map((book) => {
                const found = book === "pride";
                return (
                  <div key={book} className="film-card" data-a={found ? undefined : "buy-other"}>
                    <Cover book={book} a={found ? "buy-found" : undefined} />
                    <b>{formatPrice(BOOKS[book][2])}</b>
                  </div>
                );
              })}
            </div>
          </div>
          <div className="film-page" data-a="buy-page">
            <Cover book="pride" className="large" />
            <div>
              <h4>{t("Pride and Prejudice")}</h4>
              <p dir="ltr">{BOOKS.pride[1]}</p>
              <strong>{formatPrice(35)}</strong>
              <span className="film-btn" data-a="buy-message">
                {t("Message {name}", { name: t("Daniel") })}
              </span>
            </div>
          </div>
          <Mouse a="buy-mouse" />
        </div>
      </div>

      <div className="film-scene film-split on-mint" data-a="s-chat">
        <Caption a="chat-cap" title={t("Chat with the seller")}>
          {t("Ask, send photos and agree on where to meet.")}
        </Caption>
        <div className="film-panel" data-a="chat-panel">
          <ChatHead />
          <div className="film-chat">
            <span className="mine" data-a="bubble">
              {t("Hi! Is Pride and Prejudice still for sale?")}
            </span>
            <span data-a="bubble">{t("It is, and it looks like new.")}</span>
            <span className="mine" data-a="bubble">
              {t("Great. Tomorrow at the train station?")}
            </span>
            <span data-a="bubble">{t("Works for me!")}</span>
          </div>
        </div>
      </div>

      <div className="film-scene film-center on-orange" data-a="s-pay">
        <div data-a="pay-line">
          <p className="film-big" data-a="pay-small">
            {t("Or pay with a book.")}
          </p>
        </div>
        <b className="film-huge" data-a="pay-word">
          {t("TRADE")}
        </b>
      </div>

      <div className="film-scene film-split" data-a="s-ask">
        <Caption a="ask-cap" title={t("Press TRADE in the chat")}>
          {t("The other reader says yes or no.")}
        </Caption>
        <div className="film-panel from-top" data-a="ask-panel">
          <ChatHead trade="ask-trade" />
          <div className="film-chat">
            <div className="film-ask" data-a="ask-card">
              <Icon name="swap" size={26} />
              <b>{t("Trade books?")}</b>
              <div>
                <span data-a="ask-waiting">{t("Waiting for Daniel…")}</span>
                <span className="yes" data-a="ask-yes">
                  <Icon name="check" /> {t("Daniel said yes")}
                </span>
              </div>
            </div>
          </div>
          <Mouse a="ask-mouse" />
        </div>
      </div>

      <div className="film-scene film-split on-mint" data-a="s-match">
        <Caption a="match-cap" title={t("BookBazz finds the match")}>
          {t("It compares your books with their wishlist.")}
        </Caption>
        <div className="film-shelves">
          <div data-a="match-row">
            <h4>{t("Your books")}</h4>
            <div className="film-row">
              <Cover book="dracula" a="match-other" />
              <Cover book="emma" a="match-one" />
              <Cover book="moby" a="match-other" />
            </div>
          </div>
          <div data-a="match-row">
            <h4>{t("Daniel's wishlist")}</h4>
            <div className="film-row">
              <Cover book="alice" a="match-other" />
              <Cover book="emma" a="match-one" />
              <Cover book="women" a="match-other" />
            </div>
          </div>
          <i className="film-link" data-a="match-link" />
          <b className="film-tag" data-a="match-tag">
            {t("Match!")}
          </b>
        </div>
      </div>

      <div className="film-scene film-split on-green" data-a="s-swap">
        <Caption a="swap-cap" title={t("A book for a book")}>
          {t("No money needed. You both get something new to read.")}
        </Caption>
        <div className="film-swap">
          <span className="film-reader" data-a="reader">
            {t("You")}
          </span>
          <span className="film-reader end" data-a="reader">
            {t("Daniel")}
          </span>
          <Cover book="emma" a="swap-mine" className="large" />
          <Cover book="pride" a="swap-theirs" className="large end" />
          <div className="film-steps">
            <span data-a="swap-step">
              <Icon name="check" /> {t("Daniel chose Emma")}
            </span>
            <span data-a="swap-step">
              <Icon name="check" /> {t("You approved")}
            </span>
          </div>
        </div>
      </div>

      <div className="film-scene film-split" data-a="s-bazz">
        <Caption a="bazz-cap" title={t("Not sure what to read? Ask Bazz")}>
          {t("Our AI book agent looks for books that are for sale right now.")}
        </Caption>
        <div className="film-agent">
          <div className="film-bazz" data-a="bazz">
            <img src={wave1} alt="" />
            <img src={wave2} alt="" data-a="bazz-arm" />
          </div>
          <div className="film-panel" data-a="bazz-panel">
            <div className="film-chat">
              <span className="mine">
                <Letters a="wish" text={t("A classic novel under ₪40")} />
              </span>
              <span data-a="bazz-answer">{t("I found two for you:")}</span>
              {["dracula", "pride"].map((book) => (
                <div key={book} className="film-pick" data-a="bazz-pick">
                  <Cover book={book} />
                  <div>
                    <b>{t(BOOKS[book][0])}</b>
                    <p dir="ltr">{BOOKS[book][1]}</p>
                  </div>
                  <strong>{formatPrice(BOOKS[book][2])}</strong>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="film-scene film-center on-green" data-a="s-end">
        <div data-a="end-name" className="film-name">
          <Wordmark />
        </div>
        <p className="film-end" data-a="end-line">
          {t("Give your books a new home.")}
        </p>
      </div>

      <div className="film-spines">
        {SPINES.map((colour, i) => (
          <i key={i} data-a="spine" style={{ background: colour }} />
        ))}
      </div>
    </div>
  );
}
