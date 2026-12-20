/**
 * Finds the four straight sides of a book, or of every book, in a photo. No browser needed.
 *
 * The model in worker.js picks what catches the eye, which can be a drawing on the cover instead of the book. So we look
 * for long straight lines (a Hough transform), try every four of them that make a book-like shape around what the model
 * picked, and keep the shape whose sides really follow edges in the photo and stop at its corners.
 */
const DEGREES = 180;
const cos = Float64Array.from({ length: DEGREES }, (_, t) => Math.cos((t * Math.PI) / DEGREES));
const sin = Float64Array.from({ length: DEGREES }, (_, t) => Math.sin((t * Math.PI) / DEGREES));
const STEPS = 48; // points checked along each side
const MIN_SIDE = 0.65; // the part of every side that must lie on an edge

/**
 * pixels: RGBA of a small copy of the photo (w x h, about 480 on its long side)
 * likely: the model's answer, size x size numbers 0-1 for the same photo
 * -> four corners [x, y] as parts (0-1) of the photo, or null when no shape is convincing
 */
export function findCover({ pixels, w, h, likely, size }) {
  const edges = findEdges(pixels, w, h);
  const lines = strongLines(edges, w, h, { most: 22, votes: 0.1 });
  const pairs = facingPairs(lines, w, h);
  const picked = [];
  for (let y = 0; y < size; y += 11)
    for (let x = 0; x < size; x += 11)
      if (likely[y * size + x] > 0.5) picked.push([((x + 0.5) / size) * w, ((y + 0.5) / size) * h]);

  const measure = sideMeasurer(edges, w, h, lines);
  let best = null;
  for (let i = 0; i < pairs.length; i++)
    for (let j = i + 1; j < pairs.length; j++) {
      const [a, b, turn1] = pairs[i];
      const [c, d, turn2] = pairs[j];
      const angle = Math.abs(turn1 - turn2) % DEGREES;
      if (Math.min(angle, DEGREES - angle) < 65) continue;
      const corners = [crossing(a, c), crossing(a, d), crossing(b, d), crossing(b, c)];
      if (corners.some(([x, y]) => x < -3 || y < -3 || x > w + 3 || y > h + 3)) continue;
      const area = areaOf(corners) / (w * h);
      if (area < 0.06 || area > 0.97) continue;
      const sides = fourSides(measure, a, b, c, d, corners);
      if (sides.some((side) => side.follows < MIN_SIDE)) continue;
      const covers = picked.length ? picked.filter((p) => isInside(corners, p)).length / picked.length : 1;
      if (covers < 0.9) continue;

      const mean = (name) => sides.reduce((sum, side) => sum + side[name], 0) / 4;
      const weakest = Math.min(...sides.map((side) => side.follows));
      const score =
        0.8 * mean("follows") +
        0.5 * weakest +
        0.5 * mean("strength") -
        0.5 * mean("goesOn") +
        0.35 * Math.sqrt(area) + // the cover, not a frame printed on it
        0.6 * covers;
      if (!best || score > best.score) best = { score, corners };
    }
  return best && sharpen(edges, w, h, best.corners).map(([x, y]) => [x / w, y / h]);
}

/**
 * The same for a photo of several books next to each other: the four corners of each one, so what lies between them isn't
 * cut out with them. null when the books found aren't (almost) everything the model sees.
 */
export function findBooks({ pixels, w, h, likely, size }) {
  const edges = findEdges(pixels, w, h);
  const lines = strongLines(edges, w, h, { most: 44, votes: 0.06 });
  const pairs = facingPairs(lines, w, h);
  const measure = sideMeasurer(edges, w, h, lines);
  let shapes = [];
  for (let i = 0; i < pairs.length; i++)
    for (let j = i + 1; j < pairs.length; j++) {
      const [a, b, turn1] = pairs[i];
      const [c, d, turn2] = pairs[j];
      const angle = Math.abs(turn1 - turn2) % DEGREES;
      if (Math.min(angle, DEGREES - angle) < 72) continue;
      const corners = [crossing(a, c), crossing(a, d), crossing(b, d), crossing(b, c)];
      if (corners.some(([x, y]) => x < -3 || y < -3 || x > w + 3 || y > h + 3)) continue;
      const area = areaOf(corners) / (w * h);
      if (area < 0.03 || area > 0.6) continue;
      const long = (k) => Math.hypot(...[0, 1].map((n) => corners[k][n] - corners[(k + 1) % 4][n]));
      const ratio = (long(0) + long(2)) / (long(1) + long(3));
      if (Math.max(ratio, 1 / ratio) < 1.15 || Math.max(ratio, 1 / ratio) > 1.95) continue; // not the shape of a book
      const sides = fourSides(measure, a, b, c, d, corners);
      const weakest = Math.min(...sides.map((side) => side.follows));
      if (weakest < 0.7) continue;
      const mean = (name) => sides.reduce((sum, side) => sum + side[name], 0) / 4;
      const score =
        0.8 * mean("follows") + 0.5 * weakest + 0.5 * mean("strength") - mean("goesOn") + 0.6 * Math.sqrt(area);
      shapes.push({ corners, area, weakest, score });
    }
  shapes = shapes.sort((x, y) => y.score - x.score).slice(0, 6000);

  // a grid of points over the photo, to see which shapes overlap and how much they cover
  const grid = [];
  for (let y = 3; y < h; y += 6)
    for (let x = 3; x < w; x += 6)
      grid.push({ x, y, seen: likely[Math.floor((y / h) * size) * size + Math.floor((x / w) * size)] > 0.5 });

  let books = pickApart(shapes, grid, { most: 12, overlap: 0.12 });
  // A row of books side by side also has four straight sides: take the books in it instead, when they fill it.
  if (books.length > 1)
    books = books.flatMap((row) => {
      const smaller = shapes.filter((s) => s.area < 0.65 * row.area && s.area > 0.2 * row.area && s.weakest >= 0.75);
      const inRow = pickApart(smaller, grid, { most: 5, overlap: 0.08, within: new Set(row.points) });
      const filled = new Set(inRow.flatMap((s) => s.points));
      return inRow.length > 1 && row.points.filter((p) => filled.has(p)).length > 0.9 * row.points.length
        ? inRow
        : [row];
    });

  const covered = new Set(books.flatMap((s) => s.points));
  const seen = grid.map((point, i) => (point.seen ? i : -1)).filter((i) => i >= 0);
  if (!books.length || seen.filter((i) => covered.has(i)).length < 0.93 * seen.length) return null;
  return books.map((s) => sharpen(edges, w, h, s.corners).map(([x, y]) => [x / w, y / h]));
}

/** The best shapes that don't lie on each other (and lie in `within`, if given). */
function pickApart(shapes, grid, { most, overlap, within }) {
  const taken = new Uint8Array(grid.length);
  const picked = [];
  for (const shape of shapes) {
    // quick first look: most shapes lie on one that was picked already
    const middle = [0, 1].map((n) => shape.corners.reduce((sum, c) => sum + c[n], 0) / 4);
    if (picked.some((other) => isInside(other.corners, middle, 0))) continue;
    if (!shape.points) {
      shape.points = pointsIn(shape.corners, grid);
      shape.seen = shape.points.filter((i) => grid[i].seen).length;
    }
    const all = shape.points.length;
    if (!all || shape.seen < 0.6 * all) continue;
    if (shape.points.filter((i) => taken[i]).length > overlap * all) continue;
    if (within && shape.points.filter((i) => within.has(i)).length < 0.85 * all) continue;
    for (const i of shape.points) taken[i] = 1;
    picked.push(shape);
    if (picked.length === most) break;
  }
  return picked;
}

function pointsIn(corners, grid) {
  const [xs, ys] = [0, 1].map((n) => corners.map((c) => c[n]));
  const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const found = [];
  grid.forEach((p, i) => {
    if (p.x < left || p.x > right || p.y < top || p.y > bottom) return;
    if (isInside(corners, [p.x, p.y], 0)) found.push(i);
  });
  return found;
}

/** Many shapes share a side, so each one is measured once: the line and the two lines that cut it. */
function sideMeasurer(edges, w, h, lines) {
  const measured = new Map();
  return (line, cut1, cut2, from, to) => {
    const key = (line.id * lines.length + Math.min(cut1.id, cut2.id)) * lines.length + Math.max(cut1.id, cut2.id);
    if (!measured.has(key)) measured.set(key, checkSide(edges, w, h, from, to));
    return measured.get(key);
  };
}

const fourSides = (measure, a, b, c, d, [ac, ad, bd, bc]) => [
  measure(a, c, d, ac, ad),
  measure(d, a, b, ad, bd),
  measure(b, c, d, bd, bc),
  measure(c, a, b, bc, ac),
];

/** How fast the colour changes at every point, and in which direction (Sobel, the strongest of the three colours). */
function findEdges(pixels, w, h) {
  const gx = new Float32Array(w * h);
  const gy = new Float32Array(w * h);
  const size = new Float32Array(w * h);
  for (let y = 1; y < h - 1; y++)
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      for (let c = 0; c < 3; c++) {
        const at = i * 4 + c;
        const [up, down] = [at - w * 4, at + w * 4];
        const dx =
          pixels[up + 4] +
          2 * pixels[at + 4] +
          pixels[down + 4] -
          pixels[up - 4] -
          2 * pixels[at - 4] -
          pixels[down - 4];
        const dy =
          pixels[down - 4] + 2 * pixels[down] + pixels[down + 4] - pixels[up - 4] - 2 * pixels[up] - pixels[up + 4];
        const change = Math.hypot(dx, dy);
        if (change > size[i]) [size[i], gx[i], gy[i]] = [change, dx, dy];
      }
    }
  const sorted = Float32Array.from(size).sort();
  return { gx, gy, size, strong: Math.max(60, sorted[Math.floor(sorted.length * 0.97)]) };
}

/**
 * Every edge point votes for the lines through it -> the lines with the most votes, { t: direction, r: distance }.
 * most: how many in each direction; votes: how many a line needs, as a part of the short side of the photo.
 */
function strongLines({ gx, gy, size, strong }, w, h, { most, votes: needed }) {
  const far = Math.ceil(Math.hypot(w, h));
  const votes = new Float32Array(DEGREES * 2 * far);
  for (let y = 1; y < h - 1; y++)
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      if (size[i] < strong * 0.15) continue;
      const direction = Math.round((Math.atan2(gy[i], gx[i]) * DEGREES) / Math.PI);
      const vote = Math.sqrt(Math.min(1, size[i] / strong));
      for (let turn = -4; turn <= 4; turn++) {
        const t = (direction + turn + 2 * DEGREES) % DEGREES;
        votes[t * 2 * far + Math.round(x * cos[t] + y * sin[t]) + far] += vote;
      }
    }

  const order = [];
  for (let i = 0; i < votes.length; i++) if (votes[i] > needed * Math.min(w, h)) order.push(i);
  order.sort((a, b) => votes[b] - votes[a]);
  const lines = [];
  const counts = [0, 0];
  for (const i of order) {
    const line = { t: Math.floor(i / (2 * far)), r: (i % (2 * far)) - far };
    const flat = line.t > 45 && line.t < 135 ? 1 : 0;
    if (counts[flat] >= most) {
      if (counts[1 - flat] >= most) break;
      continue;
    }
    if (lines.some((other) => apart(other, line).angle <= 5 && gapBetween(other, line, w, h) < 5)) continue;
    lines.push({ ...line, id: lines.length });
    counts[flat]++;
  }
  return lines;
}

/** The angle between two lines; `flipped` when their directions point opposite ways (1° and 179°). */
function apart(a, b) {
  const angle = Math.abs(a.t - b.t);
  return angle > 90 ? { angle: DEGREES - angle, flipped: true } : { angle, flipped: false };
}

function gapBetween(a, b, w, h) {
  const fromMiddle = ({ t, r }) => (w / 2) * cos[t] + (h / 2) * sin[t] - r;
  return Math.abs(fromMiddle(a) - (apart(a, b).flipped ? -1 : 1) * fromMiddle(b));
}

/** Two lines that could be opposite sides of a book: [line, line, direction]. */
function facingPairs(lines, w, h) {
  const pairs = [];
  for (let i = 0; i < lines.length; i++)
    for (let j = i + 1; j < lines.length; j++) {
      const [a, b] = [lines[i], lines[j]];
      const { angle, flipped } = apart(a, b);
      if (angle > 14 || gapBetween(a, b, w, h) < 0.1 * Math.min(w, h)) continue;
      pairs.push([a, b, (a.t + (flipped ? b.t - DEGREES : b.t)) / 2]);
    }
  return pairs;
}

/** 0-1: is there an edge here that runs along the side (nx, ny = straight across it)? */
function edgeAt({ gx, gy, size, strong }, w, h, x, y, nx, ny) {
  let best = 0;
  for (let across = -2; across <= 2; across++) {
    const px = Math.round(x + across * nx);
    const py = Math.round(y + across * ny);
    if (px < 1 || py < 1 || px >= w - 1 || py >= h - 1) continue;
    const i = py * w + px;
    if (size[i] < strong * 0.12 || Math.abs(gx[i] * nx + gy[i] * ny) < 0.88 * size[i]) continue;
    best = Math.max(best, Math.min(1, size[i] / (strong * 0.45)));
  }
  return best;
}

function checkSide(edges, w, h, from, to) {
  const length = Math.hypot(to[0] - from[0], to[1] - from[1]);
  const [dx, dy] = [(to[0] - from[0]) / length, (to[1] - from[1]) / length];
  const along = (d) => edgeAt(edges, w, h, from[0] + dx * d, from[1] + dy * d, -dy, dx);
  let follows = 0;
  let strength = 0;
  for (let k = 0; k < STEPS; k++) {
    const edge = along(((k + 0.5) / STEPS) * length);
    strength += edge / STEPS;
    if (edge > 0.25) follows += 1 / STEPS;
  }
  // the side of a book stops at its corners; a floorboard or a line on the cover goes on
  let goesOn = 0;
  for (let k = 1; k <= 10; k++) {
    const past = 4 + k * 0.012 * Math.max(w, h);
    for (const d of [-past, length + past]) if (along(d) > 0.25) goesOn += 1 / 20;
  }
  return { follows, strength, goesOn };
}

/** The lines are whole degrees and points: fit each side to the edge points next to it, and cross them again. */
function sharpen(edges, w, h, corners) {
  const sides = corners.map((from, k) => {
    const to = corners[(k + 1) % 4];
    const length = Math.hypot(to[0] - from[0], to[1] - from[1]);
    const [nx, ny] = [-(to[1] - from[1]) / length, (to[0] - from[0]) / length];
    let points = [];
    for (let s = 0.04; s < 0.97; s += 0.02) {
      const [x, y] = [from[0] + (to[0] - from[0]) * s, from[1] + (to[1] - from[1]) * s];
      let [sum, weight] = [0, 0];
      for (let across = -4; across <= 4; across++) {
        const [px, py] = [Math.round(x + across * nx), Math.round(y + across * ny)];
        if (px < 1 || py < 1 || px >= w - 1 || py >= h - 1) continue;
        const i = py * w + px;
        const edge = Math.abs(edges.gx[i] * nx + edges.gy[i] * ny) ** 2;
        sum += edge * across;
        weight += edge;
      }
      if (weight > (edges.strong * 0.2) ** 2) points.push([s, sum / weight]);
    }
    let fit = [0, 0]; // how far to move the side at its start, and how much more at its end
    for (let round = 0; round < 3 && points.length > 8; round++) {
      fit = straightFit(points);
      const limit = 1.5 - 0.3 * round;
      points = points.filter(([s, d]) => Math.abs(d - fit[0] - fit[1] * s) < limit);
    }
    const move = (p, d) => [p[0] + nx * d, p[1] + ny * d];
    return [move(from, fit[0]), move(to, fit[0] + fit[1])];
  });
  return sides.map(([a, b], k) => {
    const [c, d] = sides[(k + 3) % 4];
    const cross = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0]);
    const s = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / cross;
    return [a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1])];
  });
}

function straightFit(points) {
  const n = points.length;
  const [ms, md] = points.reduce(([a, b], [s, d]) => [a + s / n, b + d / n], [0, 0]);
  let [top, bottom] = [0, 0];
  for (const [s, d] of points) {
    top += (s - ms) * (d - md);
    bottom += (s - ms) ** 2;
  }
  const slope = bottom ? top / bottom : 0;
  return [md - slope * ms, slope];
}

function crossing(a, b) {
  const cross = cos[a.t] * sin[b.t] - cos[b.t] * sin[a.t];
  return [(a.r * sin[b.t] - b.r * sin[a.t]) / cross, (cos[a.t] * b.r - cos[b.t] * a.r) / cross];
}

function areaOf(corners) {
  let sum = 0;
  corners.forEach(([x, y], i) => {
    const [nx, ny] = corners[(i + 1) % corners.length];
    sum += x * ny - nx * y;
  });
  return Math.abs(sum) / 2;
}

/** Inside the shape, or at most `near` points outside it. */
function isInside(corners, [x, y], near = 4) {
  let [left, right] = [false, false];
  corners.forEach(([ax, ay], i) => {
    const [bx, by] = corners[(i + 1) % 4];
    const side = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / (Math.hypot(bx - ax, by - ay) || 1);
    if (side > near) left = true;
    if (side < -near) right = true;
  });
  return !(left && right);
}
