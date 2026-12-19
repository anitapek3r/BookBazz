import Icon from "./Icon";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import agentMascot from "../assets/agent-mascot.png";
import agentMascotWave from "../assets/agent-mascot-wave.png";
import { formatPrice, genreLabel, languageLabel, sortGenres } from "../lib/labels";
import BookCover from "./BookCover";
import Mascot from "./Mascot";
import { translate as t, N_ } from "../i18n";

const MODES = [
  ["like", N_("Something I'll like")],
  ["new", N_("Try a new genre")],
  ["random", N_("Random books")],
];
const LANGS = [
  ["EN", N_("English")],
  ["HE", N_("Hebrew")],
  ["RU", N_("Russian")],
  ["OTHER", N_("Other")],
  ["ANY", N_("Any language")],
];
const greeting = () => ({
  from: "bazz",
  text: t("Hi, I'm Bazz! I can find you a book that's for sale in the Market right now. What are you in the mood for?"),
});

/**
 * The AI book agent, shown in its own panel on Explore My Stats. Press the waving mascot to open a small chat:
 * Bazz asks what you want (like / new genre / random). For "like" you pick one or more genres, for "random" one genre
 * (or any); then the language,
 * then POST /api/agent/suggest/ returns up to 3 Market listings with a reason for each
 * (Gemini AI or the built-in matcher; random picks need no AI).
 */
export default function BookAgent() {
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState("mode"); // mode | genres | genre | language | loading | done
  const [mode, setMode] = useState(null);
  const [genre, setGenre] = useState(null); // {id, name} for "random"; null = any genre
  const [liked, setLiked] = useState([]); // genre ids picked for "like" (one or more)
  const [genres, setGenres] = useState([]);
  const [messages, setMessages] = useState(() => [greeting()]);
  const panel = useRef(null);
  const launcher = useRef(null);
  const log = useRef(null);
  const opened = useRef(false);

  useEffect(() => {
    if (open) panel.current?.focus();
    else if (opened.current) launcher.current?.focus();
    opened.current = open;
  }, [open]);
  useEffect(() => {
    if (open && genres.length === 0) {
      api
        .get("/genres/")
        .then((res) => setGenres(res.data))
        .catch(() => {});
    }
  }, [open, genres.length]);
  useEffect(() => {
    // keep the newest message in view (scroll the chat only, not the whole page)
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, step]);

  function close() {
    setOpen(false);
  }

  const say = (...msgs) => setMessages((m) => [...m, ...msgs]);

  function chooseMode(value, label) {
    setMode(value);
    if (value === "random") {
      say({ from: "me", text: t(label) }, { from: "bazz", text: t("Random it is! From which genre?") });
      setStep("genre");
      return;
    }
    if (value === "like") {
      say(
        { from: "me", text: t(label) },
        { from: "bazz", text: t("Which genres are you in the mood for? Pick one or more.") },
      );
      setStep("genres");
      return;
    }
    say({ from: "me", text: t(label) }, { from: "bazz", text: t("In what language do you want the book?") });
    setStep("language");
  }

  function toggleLiked(id) {
    setLiked((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));
  }

  function confirmLiked() {
    const names = genres.filter((g) => liked.includes(g.id)).map((g) => genreLabel(g.name));
    say({ from: "me", text: names.join(", ") }, { from: "bazz", text: t("And in what language?") });
    setStep("language");
  }

  function chooseGenre(chosen) {
    setGenre(chosen);
    say(
      { from: "me", text: chosen ? genreLabel(chosen.name) : t("Any genre") },
      { from: "bazz", text: t("And in what language?") },
    );
    setStep("language");
  }

  async function chooseLanguage(language, label, chosenMode = mode, more = false) {
    say({ from: "me", text: t(label) });
    setStep("loading");
    // "Show me more": skip every book Bazz already showed in this chat
    const exclude = more ? messages.flatMap((m) => (m.suggestions || []).map((s) => s.listing.id)) : [];
    try {
      const body = { mode: chosenMode, language, exclude };
      if (chosenMode === "random") body.genre = genre?.id ?? null;
      if (chosenMode === "like") body.genres = liked;
      const res = await api.post("/agent/suggest/", body);
      say({
        from: "bazz",
        text: res.data.message,
        suggestions: res.data.suggestions,
        source: res.data.source,
        language,
      });
    } catch (err) {
      say({
        from: "bazz",
        text: t("Oops, something went wrong: {error}", { error: errorMessage(err) }),
        retry: { language, label },
      });
    }
    setStep("done");
  }

  function restart() {
    setMode(null);
    setGenre(null);
    setLiked([]);
    setMessages([greeting()]);
    setStep("mode");
  }

  return (
    <section className="panel agent-slot" aria-label={t("Bazz, the book agent")}>
      {!open ? (
        <button
          ref={launcher}
          type="button"
          className="agent-launcher"
          onClick={() => setOpen(true)}
          aria-controls="book-agent"
          aria-expanded="false"
        >
          {/* two frames of the same drawing: on hover/focus only the waving arm moves */}
          <span className="agent-launcher-art">
            <img className="wave-a" src={agentMascot} alt="" draggable="false" />
            <img className="wave-b" src={agentMascotWave} alt="" draggable="false" />
          </span>
          <span className="agent-launcher-text">
            <strong>{t("Ask Bazz for help")}</strong>
            <span className="muted">{t("Bazz will pick and recommend you books from the market")}</span>
          </span>
        </button>
      ) : (
        <div
          id="book-agent"
          ref={panel}
          className="agent-panel"
          role="dialog"
          aria-label={t("Bazz, the book agent")}
          tabIndex={-1}
          onKeyDown={(e) => e.key === "Escape" && close()}
        >
          <header className="agent-head">
            <Mascot size={40} />
            <div>
              <h2>{t("Bazz")}</h2>
              <p>{t("Finds books for sale in the Market")}</p>
            </div>
            <button type="button" className="btn btn-ghost btn-small" onClick={close} aria-label={t("Close the chat")}>
              <Icon name="close" size={18} />
            </button>
          </header>

          <p className="agent-privacy">
            {t("Bazz may send the books on your lists to Google's AI, never your name or email.")}{" "}
            <Link to="/privacy">{t("Privacy policy")}</Link>
          </p>
          <div className="agent-log" ref={log} aria-live="polite">
            {messages.map((m, i) => (
              <AgentMessage key={i} message={m} onRetry={() => chooseLanguage(m.retry.language, m.retry.label)} />
            ))}
            {step === "loading" && (
              <p className="agent-msg from-bazz agent-typing">
                Searching the Market<span aria-hidden="true">…</span>
              </p>
            )}
          </div>

          <div className="agent-choices">
            {step === "mode" &&
              MODES.map(([value, label]) => (
                <button key={value} type="button" className="btn btn-small" onClick={() => chooseMode(value, label)}>
                  {t(label)}
                </button>
              ))}
            {step === "genres" && (
              <div className="agent-genre-picker">
                <div className="agent-genre-chips" role="group" aria-label={t("Genres")}>
                  {sortGenres(genres).map((g) => (
                    <button
                      key={g.id}
                      type="button"
                      className={`agent-chip${liked.includes(g.id) ? " is-on" : ""}`}
                      aria-pressed={liked.includes(g.id)}
                      onClick={() => toggleLiked(g.id)}
                    >
                      {genreLabel(g.name)}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  className="btn btn-small btn-primary"
                  onClick={confirmLiked}
                  disabled={liked.length === 0}
                >
                  {liked.length ? t("Next ({count})", { count: liked.length }) : t("Pick at least one")}
                </button>
              </div>
            )}
            {step === "genre" && (
              <>
                <button type="button" className="btn btn-small" onClick={() => chooseGenre(null)}>
                  Any genre
                </button>
                <select
                  className="agent-genre-select"
                  aria-label={t("Choose a genre")}
                  value=""
                  onChange={(e) => {
                    const chosen = genres.find((g) => String(g.id) === e.target.value);
                    if (chosen) chooseGenre(chosen);
                  }}
                >
                  <option value="">{t("Choose a genre…")}</option>
                  {sortGenres(genres).map((g) => (
                    <option key={g.id} value={g.id}>
                      {genreLabel(g.name)}
                    </option>
                  ))}
                </select>
              </>
            )}
            {step === "language" &&
              LANGS.map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className="btn btn-small"
                  onClick={() => chooseLanguage(value, label)}
                >
                  {t(label)}
                </button>
              ))}
            {step === "done" && (
              <>
                <button
                  type="button"
                  className="btn btn-small btn-primary"
                  onClick={() => {
                    const last = [...messages].reverse().find((m) => m.language);
                    if (last) chooseLanguage(last.language, "Show me more", mode, true);
                  }}
                  disabled={!messages.some((m) => m.language)}
                >
                  {t("Show me more")}
                </button>
                <button type="button" className="btn btn-small" onClick={restart}>
                  {t("Start over")}
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

function AgentMessage({ message, onRetry }) {
  return (
    <div className={`agent-msg from-${message.from}`}>
      <p>{message.text}</p>
      {message.suggestions?.length > 0 && (
        <ul className="agent-picks">
          {message.suggestions.map(({ listing, reason }) => (
            <li key={listing.id}>
              <Link to={`/listings/${listing.id}`} className="agent-pick">
                <span className="agent-pick-cover">
                  <BookCover src={listing.cover_photo} size={40} />
                </span>
                <span className="agent-pick-info">
                  <strong dir="auto">{listing.title}</strong>
                  <span className="muted" dir="auto">
                    {listing.author}, {languageLabel(listing.language)}
                    {listing.is_bundle && `, ${t("bundle of {count}", { count: listing.book_count })}`}
                  </span>
                  <span className="agent-reason">{reason}</span>
                </span>
                <span className="agent-pick-price">{formatPrice(listing.price)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {message.source && (
        <p className="agent-source muted">
          {message.source === "gemini"
            ? t("Picked by Gemini AI from the Market")
            : message.source === "random"
              ? t("Picked at random from the Market")
              : t("Picked by Bazz's built-in matcher")}
        </p>
      )}
      {message.retry && (
        <button type="button" className="btn btn-small" onClick={onRetry}>
          {t("Try again")}
        </button>
      )}
    </div>
  );
}
