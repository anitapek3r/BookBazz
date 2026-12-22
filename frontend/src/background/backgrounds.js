import { N_ } from "../i18n";
import linenSmall from "./pictures/linen-small.jpg";
import linen from "./pictures/linen.jpg";
import marbleSmall from "./pictures/marble-small.jpg";
import marble from "./pictures/marble.jpg";
import stoneSmall from "./pictures/stone-small.jpg";
import stone from "./pictures/stone.jpg";
import woodSmall from "./pictures/wood-small.jpg";
import wood from "./pictures/wood.jpg";

/** What a book can be put on. No picture = plain white. */
export const BACKGROUNDS = [
  { id: "white", name: N_("White") },
  { id: "wood", name: N_("Wood"), small: woodSmall, picture: wood },
  { id: "marble", name: N_("Marble"), small: marbleSmall, picture: marble },
  { id: "linen", name: N_("Blue linen"), small: linenSmall, picture: linen },
  { id: "stone", name: N_("Stone"), small: stoneSmall, picture: stone },
];
