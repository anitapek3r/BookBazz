import armUrl from "../assets/mascot-arm-a.png";
import armUrl2 from "../assets/mascot-arm-b.png";
import Mascot from "./Mascot";

/**
 * The reading mascot, waving while the mouse is over it (Market banner, About page).
 * The raised arm is cut from the owner's design/agent_mascot_wave.png and agent_mascot_wave2.png (two positions, same
 * frame as the mascot) and shown behind the mascot, taking turns. Styles: .waving-mascot in global.css.
 */
export default function WavingMascot({ size }) {
  return (
    <span className="waving-mascot">
      <img className="arm arm-a" src={armUrl} alt="" draggable="false" />
      <img className="arm arm-b" src={armUrl2} alt="" draggable="false" />
      <Mascot size={size} />
    </span>
  );
}
