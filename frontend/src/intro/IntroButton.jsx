import { useState } from "react";
import Icon from "../components/Icon";
import { translate as t } from "../i18n";
import { fillFrom } from "../lib/originFill";
import IntroPopup from "./IntroPopup";

/** "How it works": the short film about the site, in a pop-up (login page, About page). */
export default function IntroButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        className="btn btn-orange origin-fill intro-btn"
        onClick={() => setOpen(true)}
        onPointerEnter={fillFrom}
        onPointerDown={fillFrom}
      >
        <Icon name="play" /> {t("How it works")}
      </button>
      {open && <IntroPopup onClose={() => setOpen(false)} />}
    </>
  );
}
