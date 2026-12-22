/** Turns the model's guess (SIZE x SIZE numbers, 0-1) into the shape of the book. No browser needed. */
export const SIZE = 320;

/** The four corners of a box, in the order of a walk around it. */
export const boxCorners = ({ left, top, right, bottom }) => [
  [left, top],
  [right, top],
  [right, bottom],
  [left, bottom],
];

/** The model's guess with more points: from x from numbers -> to x to, smooth in between. */
export function enlarge(likely, from, to) {
  const place = (i) => Math.min(from - 1, Math.max(0, ((i + 0.5) * from) / to - 0.5));
  const result = new Float32Array(to * to);
  for (let y = 0; y < to; y++) {
    const top = Math.floor(place(y));
    const below = Math.min(from - 1, top + 1);
    const down = place(y) - top;
    for (let x = 0; x < to; x++) {
      const left = Math.floor(place(x));
      const right = Math.min(from - 1, left + 1);
      const across = place(x) - left;
      const row = (r) => likely[r * from + left] * (1 - across) + likely[r * from + right] * across;
      result[y * to + x] = row(top) * (1 - down) + row(below) * down;
    }
  }
  return result;
}

/** Every book is what lies between its four corners (parts 0-1 of the photo). */
export function cutCorners(books) {
  const outlines = books.map((corners) => {
    const [cx, cy] = [0, 1].map((k) => corners.reduce((sum, c) => sum + c[k], 0) / 4);
    const around = [...corners].sort((a, b) => Math.atan2(a[1] - cy, a[0] - cx) - Math.atan2(b[1] - cy, b[0] - cx));
    return shrink(around, 0.002);
  });
  const [xs, ys] = [0, 1].map((k) => outlines.flat().map((c) => c[k]));
  const box = { left: Math.min(...xs), top: Math.min(...ys), right: Math.max(...xs), bottom: Math.max(...ys) };
  return { box, outlines };
}

/**
 * -> { box, outlines, corners? } for a closed book: its outline is convex, so a convex outline gives straight, clean edges
 *    { box, alpha }   for other shapes (an open book, several books): how solid each point is
 *    { problem: "unclear" | "fills" }
 * box and outlines are parts (0-1) of the searched area.
 */
export function cutOut(likely) {
  const on = new Uint8Array(SIZE * SIZE);
  for (let i = 0; i < on.length; i++) on[i] = likely[i] > 0.5 ? 1 : 0;
  keepBigParts(on);
  fillHoles(on);

  let count = 0;
  const box = { left: SIZE, top: SIZE, right: 0, bottom: 0 };
  const edges = []; // the first and last point of every row are enough for the outline
  for (let y = 0; y < SIZE; y++) {
    let first = -1;
    let last = -1;
    for (let x = 0; x < SIZE; x++) {
      if (!on[y * SIZE + x]) continue;
      count++;
      if (first < 0) first = x;
      last = x;
    }
    if (first < 0) continue;
    box.left = Math.min(box.left, first);
    box.right = Math.max(box.right, last + 1);
    box.top = Math.min(box.top, y);
    box.bottom = y + 1;
    edges.push([first, y], [first, y + 1], [last + 1, y], [last + 1, y + 1]);
  }
  if (count < 0.02 * on.length) return { problem: "unclear" };

  let outline = convexOutline(edges);
  const solid = count / areaOf(outline);
  const sides = [box.left <= 2, box.top <= 2, box.right >= SIZE - 2, box.bottom >= SIZE - 2].filter(Boolean).length;
  if (sides === 4) return { problem: "fills" };
  if (solid < 0.55) return { problem: "unclear" };

  const part = ([x, y]) => [x / SIZE, y / SIZE];
  const shape = {
    box: { left: box.left / SIZE, top: box.top / SIZE, right: box.right / SIZE, bottom: box.bottom / SIZE },
  };
  // A book has four straight sides. When the outline has them too, a bite out of its edge was the model's mistake.
  const corners = fourCorners(outline);
  if (solid > (corners ? 0.75 : 0.93)) {
    outline = convexOutline([...outline, ...lostCorners(outline, corners)]);
    const xs = outline.map((p) => p[0]);
    const ys = outline.map((p) => p[1]);
    const [left, top] = part([Math.min(...xs), Math.min(...ys)]);
    const [right, bottom] = part([Math.max(...xs), Math.max(...ys)]);
    return {
      box: { left, top, right, bottom },
      outlines: [shrink(outline, 0.6).map(part)],
      corners: corners?.map(part),
    };
  }
  const alpha = new Float32Array(on.length);
  for (let i = 0; i < on.length; i++) {
    const a = Math.min(1, Math.max(0, (likely[i] - 0.35) / 0.4));
    if (nearShape(on, i)) alpha[i] = on[i] && likely[i] <= 0.5 ? 1 : a; // 1: a filled hole
  }
  return { ...shape, alpha };
}

function neighbours(i) {
  const x = i % SIZE;
  const list = [];
  if (x > 0) list.push(i - 1);
  if (x < SIZE - 1) list.push(i + 1);
  if (i >= SIZE) list.push(i - SIZE);
  if (i < SIZE * (SIZE - 1)) list.push(i + SIZE);
  return list;
}
const nearShape = (on, i) => on[i] || neighbours(i).some((n) => on[n]);

/** Groups of connected points with this value. */
function groups(on, value) {
  const seen = new Uint8Array(on.length);
  const found = [];
  for (let start = 0; start < on.length; start++) {
    if (on[start] !== value || seen[start]) continue;
    const group = [start];
    seen[start] = 1;
    for (let k = 0; k < group.length; k++)
      for (const n of neighbours(group[k]))
        if (on[n] === value && !seen[n]) {
          seen[n] = 1;
          group.push(n);
        }
    found.push(group);
  }
  return found;
}

/** The biggest object and others of a similar size (several books); drops crumbs. */
function keepBigParts(on) {
  const parts = groups(on, 1);
  const biggest = Math.max(0, ...parts.map((p) => p.length));
  for (const p of parts) if (p.length < 0.25 * biggest) for (const i of p) on[i] = 0;
}

/** Empty spots inside the shape are part of the cover (a white title, a pale picture). */
function fillHoles(on) {
  const atEdge = (i) => i < SIZE || i >= SIZE * (SIZE - 1) || i % SIZE === 0 || i % SIZE === SIZE - 1;
  for (const hole of groups(on, 0)) if (!hole.some(atEdge)) for (const i of hole) on[i] = 1;
}

/** Andrew's monotone chain: the rubber band around the points. */
function convexOutline(points) {
  const sorted = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const turn = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (list) => {
    const line = [];
    for (const p of list) {
      while (line.length > 1 && turn(line.at(-2), line.at(-1), p) <= 0) line.pop();
      line.push(p);
    }
    return line.slice(0, -1);
  };
  return [...half(sorted), ...half(sorted.reverse())];
}

function areaOf(outline) {
  let sum = 0;
  outline.forEach(([x, y], i) => {
    const [nx, ny] = outline[(i + 1) % outline.length];
    sum += x * ny - nx * y;
  });
  return Math.abs(sum) / 2;
}

/** The four-sided shape that fits around the outline, or null when it isn't a four-sided thing. */
function fourCorners(outline) {
  let corners = outline;
  let added = 0;
  while (corners.length > 4) {
    // drop the side that changes the shape least: its neighbours are made longer until they meet
    let best = null;
    for (let i = 0; i < corners.length; i++) {
      const at = (k) => corners[(i + k + corners.length) % corners.length];
      const meet = crossing(at(-1), at(0), at(2), at(1));
      if (!meet) continue;
      const extra = areaOf([at(0), meet, at(1)]);
      if (!best || extra < best.extra) best = { i, meet, extra };
    }
    if (!best) return null;
    added += best.extra;
    const next = (best.i + 1) % corners.length;
    corners = corners.map((p, i) => (i === best.i ? best.meet : p)).filter((_, i) => i !== next);
  }
  return corners.length === 4 && added <= 0.1 * areaOf(outline) ? corners : null;
}

/**
 * Corners the model lost (a dark corner on a dark floor): the four-sided shape shows where they were.
 * Corners that are only a little rounded stay as they are.
 */
function lostCorners(outline, corners) {
  const inside = ([x, y]) => x >= 0 && y >= 0 && x <= SIZE && y <= SIZE;
  const farFromOutline = (c) => Math.min(...outline.map((p) => Math.hypot(p[0] - c[0], p[1] - c[1]))) > 0.05 * SIZE;
  return (corners ?? []).filter((c) => inside(c) && farFromOutline(c));
}

/** Where the line a→b, made longer past b, meets the line c→d made longer past d. */
function crossing(a, b, c, d) {
  const [ux, uy, vx, vy] = [b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]];
  const cross = ux * vy - uy * vx;
  if (Math.abs(cross) < 1e-9) return null;
  const s = ((c[0] - a[0]) * vy - (c[1] - a[1]) * vx) / cross;
  const r = ((c[0] - a[0]) * uy - (c[1] - a[1]) * ux) / cross;
  return s >= 1 && r >= 1 ? [a[0] + s * ux, a[1] + s * uy] : null;
}

/** A hair smaller, so no thin line of the old background stays around the book. */
function shrink(outline, by) {
  const cx = outline.reduce((s, p) => s + p[0], 0) / outline.length;
  const cy = outline.reduce((s, p) => s + p[1], 0) / outline.length;
  return outline.map(([x, y]) => {
    const far = Math.hypot(x - cx, y - cy) || 1;
    return [x + ((cx - x) / far) * by, y + ((cy - y) / far) * by];
  });
}
