import { useRef, useState } from "react";
import agentMascot from "../assets/agent-mascot.png";
import agentMascotWave from "../assets/agent-mascot-wave.png";
import { translate as t } from "../i18n";
import BazzChat from "./BazzChat";

/** Bazz's own panel on Explore My Stats: press the waving mascot and the chat opens in its place. */
export default function BookAgent() {
  const [open, setOpen] = useState(false);
  const launcher = useRef(null);

  function close() {
    setOpen(false);
    setTimeout(() => launcher.current?.focus()); // once the button is back
  }

  return (
    <section className="panel agent-slot" aria-label={t("Bazz, the book agent")}>
      {!open && (
        <button
          ref={launcher}
          type="button"
          className="agent-launcher"
          onClick={() => setOpen(true)}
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
      )}
      <BazzChat open={open} onClose={close} />
    </section>
  );
}
