import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { translate as t } from "../i18n";
import BazzChat from "./BazzChat";
import WavingMascot from "./WavingMascot";

/**
 * Bazz as a little pet in the corner of the pages: he breathes, waves now and then (and when the mouse is over him),
 * and a click opens the chat above him. The chat stays open from page to page; on phones, where it covers the page,
 * it closes when a book is opened.
 * Not on Messages (he would sit on the Send button) nor on Explore My Stats (Bazz has his own panel there).
 */
export default function BazzPet() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const button = useRef(null);

  useEffect(() => {
    if (window.matchMedia("(max-width: 640px)").matches) setOpen(false);
  }, [pathname]);

  function close() {
    setOpen(false);
    button.current?.focus();
  }

  const away = pathname.startsWith("/messages") || pathname === "/profile/stats";
  return (
    <aside className="bazz-pet" hidden={away} aria-label={t("Bazz, the book agent")}>
      <div className="bazz-pet-chat" hidden={!open}>
        <BazzChat open={open && !away} onClose={close} />
      </div>
      <button
        ref={button}
        type="button"
        className="bazz-pet-btn"
        aria-expanded={open}
        aria-label={t("Chat with Bazz")}
        onClick={() => (open ? close() : setOpen(true))}
      >
        {!open && (
          <span className="bazz-pet-tip" aria-hidden="true">
            {t("Chat with Bazz")}
          </span>
        )}
        <WavingMascot size={72} />
      </button>
    </aside>
  );
}
