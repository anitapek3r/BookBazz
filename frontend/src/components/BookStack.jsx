// A pile of secondhand books seen from the spine: [x, width, height, colour, band colour], top to bottom.
const BOOKS = [
  [52, 296, 34, "#eeb044", "#14382f"],
  [20, 340, 42, "#b9532f", "#f3e6c8"],
  [44, 322, 30, "#f3e6c8", "#b9532f"],
  [8, 372, 46, "#3f7f6b", "#eeb044"],
];

/** Decorative drawing for the green areas (Market banner, login page). `rows` = how many books. */
export default function BookStack({ rows = BOOKS.length }) {
  const books = BOOKS.slice(0, rows);
  const height = books.reduce((sum, [, , h]) => sum + h, 0);
  const topOf = (index) => books.slice(0, index).reduce((sum, [, , h]) => sum + h, 0);
  return (
    <svg className="book-stack" viewBox={`0 0 388 ${height}`} aria-hidden="true">
      {books.map(([x, w, h, colour, band], i) => {
        const top = topOf(i);
        return (
          <g key={colour}>
            <rect x={x} y={top} width={w} height={h} rx="4" fill={colour} />
            <rect x={x} y={top + h - 5} width={w} height="5" rx="2" fill="#0b241e" opacity="0.28" />
            <rect x={x + 22} y={top} width="5" height={h} fill={band} />
            <rect x={x + 32} y={top} width="2" height={h} fill={band} />
            <rect x={x + w - 34} y={top} width="2" height={h} fill={band} />
            <rect x={x + w - 27} y={top} width="5" height={h} fill={band} />
            <rect x={x + w * 0.3} y={top + h / 2 - 3} width={w * 0.4} height="4" rx="2" fill={band} opacity="0.85" />
          </g>
        );
      })}
    </svg>
  );
}
