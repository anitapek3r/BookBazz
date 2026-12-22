import Icon from "./Icon";
import MorphSelect from "./MorphSelect";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import { formatPrice, genreLabel, languageLabel, sortGenres } from "../lib/labels";
import BookCover from "./BookCover";
import Mascot from "./Mascot";
import { translate as t, N_ } from "../i18n";
import "../styles/bazz.css";

// [mode, button, what it does (shown on hover / keyboard focus)]
const MODES = [
  ["like", N_("Something I'll like"), N_("Books for sale that fit your taste, in the genres you choose.")],
  ["new", N_("Try a new genre"), N_("Books from a genre you haven't read yet that may still suit you.")],
  ["random", N_("Random books"), N_("Three books for sale picked at random, from any genre or one you choose.")],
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
  text: t(
    "Hi, I'm Bazz! Press a button and I'll find you a book that's for sale in the Market right now, or write to me: describe a book, or ask about the site.",
  ),
});

// 503: the server already says it in a friendly way ("Bazz can't answer right now…")
const sorry = (err) =>
  err?.response?.status === 503
    ? errorMessage(err)
    : t("Oops, something went wrong: {error}", { error: errorMessage(err) });

/**
 * The chat with Bazz, the AI book agent. Shown in the corner of every page (BazzPet) and in the panel on Explore My
 * Stats (BookAgent); it stays mounted while closed, so the conversation is still there when it opens again.
 * Buttons: like / new genre / random. For "like" you pick one or more genres, for "random" one genre (or any); then the
 * language, then POST /api/agent/suggest/ returns up to 3 Market listings with a reason for each.
 * Chat box: POST /api/agent/ask/ finds books described in plain words ("a fantasy series in Hebrew up to 50") or
 * answers a question about the site. Only the AI answers (random picks need none); 503 = it isn't available now.
 */
export default function BazzChat({ open, onClose }) {
  const [step, setStep] = useState("mode"); // mode | genres | genre | language | loading | done | answering
  const [question, setQuestion] = useState("");
  const questionBox = useRef(null);
  const [mode, setMode] = useState(null);
  const [genre, setGenre] = useState(null); // {id, name} for "random"; null = any genre
  const [liked, setLiked] = useState([]); // genre ids picked for "like" (one or more)
  const [genres, setGenres] = useState([]);
  const [messages, setMessages] = useState(() => [greeting()]);
  const panel = useRef(null);
  const log = useRef(null);

  useEffect(() => {
    if (open) panel.current?.focus();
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
  }, [messages, step, open]);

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
        text: sorry(err),
        retry: { language, label },
      });
    }
    setStep("done");
  }

  async function ask(e) {
    e.preventDefault();
    const text = question.trim();
    if (!text) return;
    // the chat so far (only plain texts), so a follow-up question like "and how do I cancel it?" makes sense
    const history = messages
      .filter((m) => m.text)
      .slice(-6)
      .map((m) => ({ from: m.from, text: m.text }));
    say({ from: "me", text });
    setQuestion("");
    setStep("answering");
    try {
      const res = await api.post("/agent/ask/", { question: text, history });
      const { answer, suggestions, market_query: marketQuery } = res.data;
      say({ from: "bazz", text: answer, suggestions, marketQuery });
    } catch (err) {
      say({ from: "bazz", text: sorry(err) });
    }
    setStep("mode");
  }

  function restart() {
    setMode(null);
    setGenre(null);
    setLiked([]);
    setQuestion("");
    setMessages([greeting()]);
    setStep("mode");
  }

  if (!open) return null;
  return (
    <div
      id="book-agent"
      ref={panel}
      className="agent-panel"
      role="dialog"
      aria-label={t("Bazz, the book agent")}
      tabIndex={-1}
      onKeyDown={(e) => e.key === "Escape" && onClose()}
    >
      <header className="agent-head">
        <Mascot size={40} />
        <div>
          <h2>{t("Bazz")}</h2>
          <p>{t("AI helper: finds books and answers questions about the site")}</p>
        </div>
        <button type="button" className="btn btn-ghost btn-small" onClick={onClose} aria-label={t("Close the chat")}>
          <Icon name="close" size={18} />
        </button>
      </header>

      <p className="agent-privacy">
        {t("What you write and the books on your lists may be sent to an AI service, never your name or email.")}{" "}
        <Link to="/privacy">{t("Privacy policy")}</Link>
      </p>
      <div className="agent-log" ref={log} aria-live="polite">
        {messages.map((m, i) => (
          <AgentMessage key={i} message={m} onRetry={() => chooseLanguage(m.retry.language, m.retry.label)} />
        ))}
        {step === "loading" && (
          <p className="agent-msg from-bazz agent-typing">
            {t("Searching the Market")}
            <span aria-hidden="true">…</span>
          </p>
        )}
        {step === "answering" && (
          <p className="agent-msg from-bazz agent-typing">
            {t("Thinking")}
            <span aria-hidden="true">…</span>
          </p>
        )}
      </div>

      <div className="agent-choices">
        {(step === "mode" || step === "answering") && (
          <>
            {MODES.map(([value, label, tip]) => (
              <span key={value} className="agent-mode">
                <button
                  type="button"
                  className="btn btn-small"
                  aria-describedby={`agent-tip-${value}`}
                  disabled={step === "answering"}
                  onClick={() => chooseMode(value, label)}
                >
                  {t(label)}
                </button>
                <span id={`agent-tip-${value}`} role="tooltip" className="agent-tip">
                  {t(tip)}
                </span>
              </span>
            ))}
            <form className="agent-ask" onSubmit={ask}>
              <label htmlFor="agent-question" className="visually-hidden">
                {t("Write to Bazz")}
              </label>
              <input
                id="agent-question"
                ref={questionBox}
                type="text"
                dir={question ? "auto" : undefined}
                maxLength={500}
                placeholder={t("Or write, e.g. a fantasy book in Hebrew up to 50 ₪")}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
              />
              <button
                type="submit"
                className="btn btn-small btn-primary"
                disabled={step === "answering" || !question.trim()}
              >
                {t("Send")}
              </button>
            </form>
          </>
        )}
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
              {t("Any genre")}
            </button>
            <MorphSelect
              className="agent-genre-select"
              label={t("Choose a genre")}
              value=""
              placeholder={t("Choose a genre…")}
              options={sortGenres(genres).map((g) => [g.id, genreLabel(g.name)])}
              onChange={(id) => chooseGenre(genres.find((g) => g.id === id))}
            />
          </>
        )}
        {step === "language" &&
          LANGS.map(([value, label]) => (
            <button key={value} type="button" className="btn btn-small" onClick={() => chooseLanguage(value, label)}>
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
      {message.marketQuery && (
        <Link to={`/market?${message.marketQuery}`} className="agent-more">
          {t("See all of them in the Market")}
        </Link>
      )}
      {message.source && (
        <p className="agent-source muted">
          {message.source === "random" ? t("Picked at random from the Market") : t("Picked by AI from the Market")}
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
