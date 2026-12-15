import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorMessage } from "../api/client";
import agentMascot from "../assets/agent-mascot.webp";
import agentMascotWave from "../assets/agent-mascot-wave.webp";
import { formatPrice, languageLabel } from "../lib/labels";
import BookCover from "./BookCover";
import Mascot from "./Mascot";

const MODES = [
  ["like", "Something I'll like"],
  ["new", "Try a new genre"],
];
const LANGS = [
  ["EN", "English"],
  ["HE", "Hebrew"],
  ["RU", "Russian"],
  ["OTHER", "Other"],
  ["ANY", "Any language"],
];
const GREETING = { from: "bazz", text: "Hi, I'm Bazz! I can find you a book that's for sale in the Market right now. What are you in the mood for?" };

/**
 * The AI book agent, shown in its own panel on Explore My Stats. Press the waving mascot to open a small chat:
 * Bazz asks what you want (like / new genre), then which language, then POST /api/agent/suggest/
 * returns up to 3 Market listings with a reason for each (Gemini AI, or the built-in matcher as a fallback).
 */
export default function BookAgent() {
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState("mode"); // mode | language | loading | done
  const [mode, setMode] = useState(null);
  const [messages, setMessages] = useState([GREETING]);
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
    // keep the newest message in view (scroll the chat only, not the whole page)
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [messages, step]);

  function close() {
    setOpen(false);
  }

  const say = (...msgs) => setMessages((m) => [...m, ...msgs]);

  function chooseMode(value, label) {
    setMode(value);
    say({ from: "me", text: label }, { from: "bazz", text: "In what language do you want the book?" });
    setStep("language");
  }

  async function chooseLanguage(language, label, chosenMode = mode, more = false) {
    say({ from: "me", text: label });
    setStep("loading");
    // "Show me more": skip every book Bazz already showed in this chat
    const exclude = more ? messages.flatMap((m) => (m.suggestions || []).map((s) => s.listing.id)) : [];
    try {
      const res = await api.post("/agent/suggest/", { mode: chosenMode, language, exclude });
      say({ from: "bazz", text: res.data.message, suggestions: res.data.suggestions, source: res.data.source, language });
    } catch (err) {
      say({ from: "bazz", text: `Oops, something went wrong: ${errorMessage(err)}`, retry: { language, label } });
    }
    setStep("done");
  }

  function restart() {
    setMode(null);
    setMessages([GREETING]);
    setStep("mode");
  }

  return (
    <section className="panel agent-slot" aria-label="Bazz, the book agent">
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
            <strong>Ask Bazz for help</strong>
            <span className="muted">Bazz will pick and recommend you books from the market</span>
          </span>
        </button>
      ) : (
        <div
          id="book-agent"
          ref={panel}
          className="agent-panel"
          role="dialog"
          aria-label="Bazz, the book agent"
          tabIndex={-1}
          onKeyDown={(e) => e.key === "Escape" && close()}
        >
          <header className="agent-head">
            <Mascot size={40} />
            <div>
              <h2>Bazz</h2>
              <p>Finds books for sale in the Market</p>
            </div>
            <button type="button" className="btn btn-ghost btn-small" onClick={close} aria-label="Close the chat">
              ✕
            </button>
          </header>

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
                  {label}
                </button>
              ))}
            {step === "language" &&
              LANGS.map(([value, label]) => (
                <button key={value} type="button" className="btn btn-small" onClick={() => chooseLanguage(value, label)}>
                  {label}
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
                  Show me more
                </button>
                <button type="button" className="btn btn-small" onClick={restart}>
                  Start over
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
      <p dir="auto">{message.text}</p>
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
                    {listing.is_bundle && `, bundle of ${listing.book_count}`}
                  </span>
                  <span className="agent-reason" dir="auto">{reason}</span>
                </span>
                <span className="agent-pick-price">{formatPrice(listing.price)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {message.source && (
        <p className="agent-source muted">
          {message.source === "gemini" ? "Picked by Gemini AI from the Market" : "Picked by Bazz's built-in matcher"}
        </p>
      )}
      {message.retry && (
        <button type="button" className="btn btn-small" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
