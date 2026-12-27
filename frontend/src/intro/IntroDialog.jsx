import { useCallback, useEffect, useRef, useState } from "react";
import Icon from "../components/Icon";
import { N_, translate as t, useT } from "../i18n";
import Film from "./Film";
import { CHAPTERS, TOTAL } from "./timeline";
import { openVoice } from "./voice";
import "@fontsource/frank-ruhl-libre/900.css"; // the title above the film
import "./intro.css";

const PARTS = [
  ["buy", N_("Buy")],
  ["chat", N_("Chat")],
  ["trade", N_("Trade")],
  ["bazz", N_("Bazz")],
];
const partAt = (time) => PARTS.findLast(([key]) => time >= CHAPTERS[key])?.[0];

const SOUND = "bookbazz.intro.sound";
function soundWasOff() {
  try {
    return localStorage.getItem(SOUND) === "off";
  } catch {
    return false; // private mode
  }
}

/**
 * The film about the site in a pop-up, with play / pause, a time line and a button for each part. It is drawn by the
 * browser (Film.jsx + timeline.js), not a video file, so it is small, sharp and in both languages.
 * A voice reads it (voice.js); the sound button is remembered in this browser. With "reduced motion" it waits for Play.
 */
export default function IntroDialog({ onClose }) {
  const { dir, lang } = useT();
  const dialog = useRef(null);
  const bar = useRef(null);
  const film = useRef([]);
  const voice = useRef(null);
  const [playing, setPlaying] = useState(false);
  const [part, setPart] = useState();
  const [ended, setEnded] = useState(false);
  const [sound, setSound] = useState(() => !soundWasOff());

  const show = useCallback((time) => {
    if (bar.current) bar.current.value = time;
    setPart(partAt(time));
    setEnded(time >= TOTAL);
  }, []);

  function play(on) {
    film.current.forEach((a) => (on ? a.play() : a.pause()));
    setPlaying(on);
  }
  function jump(time) {
    film.current.forEach((a) => (a.currentTime = time));
    show(time);
    if (playing) voice.current?.play(time);
  }

  const start = useCallback(
    (animations) => {
      film.current = animations;
      const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      animations.forEach((a) => (still ? (a.currentTime = 1200) : a.play()));
      setPlaying(!still);
      show(still ? 1200 : 0);
    },
    [show],
  );

  useEffect(() => {
    const el = dialog.current;
    if (!el.open) el.showModal();
  }, []);

  useEffect(() => {
    const opened = openVoice(lang);
    voice.current = opened;
    return () => opened.close();
  }, [lang]);

  useEffect(() => {
    voice.current.loud(sound);
  }, [sound, lang]);

  useEffect(() => {
    if (!playing) return undefined;
    const speaker = voice.current;
    speaker.play(Number(film.current[0]?.currentTime ?? 0));
    let next;
    const tick = () => {
      const time = Math.min(Number(film.current[0]?.currentTime ?? 0), TOTAL);
      show(time);
      speaker.follow(time);
      if (time >= TOTAL) {
        film.current.forEach((a) => a.pause()); // otherwise moving the time line back starts them again
        setPlaying(false);
      } else next = requestAnimationFrame(tick);
    };
    next = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(next);
      speaker.stop();
    };
  }, [playing, show, lang]);

  function switchSound() {
    setSound(!sound);
    try {
      localStorage.setItem(SOUND, sound ? "off" : "on");
    } catch {
      /* private mode: only for this time */
    }
  }

  function playOrPause() {
    if (ended) jump(0);
    play(ended || !playing);
  }

  const action = playing ? t("Pause") : ended ? t("Watch again") : t("Play");
  return (
    <dialog
      ref={dialog}
      className="modal intro"
      aria-labelledby="intro-title"
      aria-describedby="intro-text"
      onClose={onClose}
      onClick={(e) => e.target === dialog.current && onClose()}
    >
      <div className="intro-head">
        <h2 id="intro-title">{t("How BookBazz works")}</h2>
        <button type="button" className="btn btn-ghost btn-small" onClick={onClose} aria-label={t("Close")}>
          <Icon name="close" />
        </button>
      </div>
      <p id="intro-text" className="visually-hidden">
        {t(
          "A short film: search the Market and buy a pre-loved book, chat with the seller, trade one of your books for it when it is on the seller's wishlist, and ask Bazz, the AI book agent, to find you a book.",
        )}
      </p>
      <div className="intro-screen" onClick={playOrPause}>
        <Film side={dir === "rtl" ? -1 : 1} onReady={start} />
      </div>
      <div className="intro-controls">
        <button type="button" className="btn btn-primary intro-play" onClick={playOrPause} aria-label={action}>
          <Icon name={playing ? "pause" : ended ? "rotate" : "play"} />
        </button>
        <button
          type="button"
          className="btn btn-ghost intro-sound"
          onClick={switchSound}
          aria-label={sound ? t("Turn the sound off") : t("Turn the sound on")}
        >
          <Icon name={sound ? "sound" : "mute"} />
        </button>
        <input
          ref={bar}
          type="range"
          min="0"
          max={TOTAL}
          step="100"
          defaultValue="0"
          aria-label={t("Place in the film")}
          onChange={(e) => jump(Number(e.target.value))}
        />
        <div className="intro-parts" role="group" aria-label={t("Parts of the film")}>
          {PARTS.map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={part === key ? "now" : ""}
              aria-current={part === key || undefined}
              onClick={() => {
                jump(CHAPTERS[key]);
                play(true);
              }}
            >
              {t(label)}
            </button>
          ))}
        </div>
      </div>
    </dialog>
  );
}
