import { useId } from "react";
import { translate as t } from "../i18n";

/**
 * Loading: three green blobs that slide over each other and melt together (an SVG "gooey" filter: blur, then
 * sharpen the alpha again, so blobs that touch look like one drop).
 */
export default function Spinner({ label }) {
  const filter = `gooey-${useId().replace(/:/g, "")}`;
  return (
    <div role="status" className="spinner">
      <svg width="0" height="0" aria-hidden="true" focusable="false">
        <defs>
          <filter id={filter}>
            <feGaussianBlur in="SourceGraphic" stdDeviation="3" result="blur" />
            <feColorMatrix
              in="blur"
              mode="matrix"
              values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 18 -7"
              result="gooey"
            />
            <feBlend in="SourceGraphic" in2="gooey" />
          </filter>
        </defs>
      </svg>
      <div className="spinner-blobs" style={{ filter: `url(#${filter})` }} aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <span className="visually-hidden">{label || t("Loading")}</span>
    </div>
  );
}
