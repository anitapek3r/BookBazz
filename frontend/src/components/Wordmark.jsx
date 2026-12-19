import LOGO_MASCOT_HIDING_SRC from "../assets/logo-mascot-hiding.png";
import LOGO_MASCOT_SRC from "../assets/logo-mascot.png";
import MASCOT_SRC from "../assets/mascot.png";

/**
 * The BookBazz logo. Two layouts:
 *   placement="seat" (landing page): the mascot sits on top of the first "o", its back towards the "B".
 *   placement="end"  (top bar):      the clean standalone mascot sits right after the word.
 * Everything is sized in em, so it scales with the font size of its parent.
 * `hiding` swaps to the pose where the mascot hides its face behind the book (used while typing a password).
 * Both poses are always in the page, so the swap is instant (no image loading).
 */
function Poses() {
  return (
    <>
      <img className="wordmark-mascot pose-reading" src={LOGO_MASCOT_SRC} alt="" draggable="false" />
      <img className="wordmark-mascot pose-hiding" src={LOGO_MASCOT_HIDING_SRC} alt="" draggable="false" />
    </>
  );
}

export default function Wordmark({ className = "", hiding = false, placement = "seat" }) {
  const classes = `wordmark wordmark--${placement} ${hiding ? "is-hiding" : ""} ${className}`;
  if (placement === "end") {
    return (
      <span className={classes} aria-label="BookBazz" role="img" dir="ltr">
        <span aria-hidden="true">
          Book<span className="wordmark-bazz">Bazz</span>
        </span>
        <span className="wordmark-end-slot" aria-hidden="true">
          <img className="wordmark-mascot" src={MASCOT_SRC} alt="" draggable="false" />
        </span>
      </span>
    );
  }
  return (
    <span className={classes} aria-label="BookBazz" role="img" dir="ltr">
      <span aria-hidden="true">B</span>
      <span className="wordmark-seat" aria-hidden="true">
        o
        <Poses />
      </span>
      <span aria-hidden="true">
        ok<span className="wordmark-bazz">Bazz</span>
      </span>
    </span>
  );
}
