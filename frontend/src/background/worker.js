/**
 * Cuts the book out of a photo and puts it on another background, as a 3:4 picture (the shape of every cover here).
 * Runs in a Web Worker, so the page doesn't freeze meanwhile.
 *
 * In:  { id, photo: Blob } finds the book          -> { id, corners } and maybe problem: "fills" | "unclear" | "failed"
 *      { id, corners } the seller shows where it is -> { id }
 *      { id, picture: address or undefined = white } -> { id, photo: Blob }: the same book on that background
 */
import * as ort from "onnxruntime-web/wasm";
import wasmUrl from "onnxruntime-web/ort-wasm-simd-threaded.wasm?url";
import modelUrl from "./u2netp.onnx?url";
import { findCover } from "./edges";
import { boxCorners, cutCorners, cutOut, SIZE } from "./shape";

const MAX_HEIGHT = 1600;
const EDGE_SIZE = 480;
const START = boxCorners({ left: 0.15, top: 0.15, right: 0.85, bottom: 0.85 }); // for the seller to drag
const MARGIN = 0.1; // empty space on each side, as a part of the picture

ort.env.wasm.numThreads = 1; // more need special headers on the whole site
ort.env.wasm.wasmPaths = { wasm: wasmUrl };

let model;
function loadModel() {
  model ??= ort.InferenceSession.create(modelUrl).catch((err) => {
    model = undefined; // e.g. offline: try again next time
    throw err;
  });
  return model;
}

/** How likely each point of `area` (x, y, w, h of the photo) belongs to the main object: SIZE x SIZE numbers 0-1. */
async function findObject(photo, area) {
  const session = await loadModel();
  const ctx = new OffscreenCanvas(SIZE, SIZE).getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(photo, area.x, area.y, area.w, area.h, 0, 0, SIZE, SIZE);
  const { data } = ctx.getImageData(0, 0, SIZE, SIZE);
  const points = SIZE * SIZE;
  let brightest = 1;
  for (let i = 0; i < data.length; i++) if (i % 4 < 3 && data[i] > brightest) brightest = data[i];
  // the numbers the model was trained with
  const mean = [0.485, 0.456, 0.406];
  const spread = [0.229, 0.224, 0.225];
  const input = new Float32Array(points * 3);
  for (let i = 0; i < points; i++)
    for (let c = 0; c < 3; c++) input[c * points + i] = (data[i * 4 + c] / brightest - mean[c]) / spread[c];
  const result = await session.run({ [session.inputNames[0]]: new ort.Tensor("float32", input, [1, 3, SIZE, SIZE]) });
  return result[session.outputNames[0]].data;
}

/** A small copy of the photo to look for the book's edges in. */
function smallCopy(photo) {
  const scale = Math.min(1, EDGE_SIZE / Math.max(photo.width, photo.height));
  const [w, h] = [Math.round(photo.width * scale), Math.round(photo.height * scale)];
  const ctx = new OffscreenCanvas(w, h).getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(photo, 0, 0, w, h);
  return { pixels: ctx.getImageData(0, 0, w, h).data, w, h };
}

const wholePhoto = (photo) => ({ x: 0, y: 0, w: photo.width, h: photo.height });

/** -> { photo, area, cut, corners }; { photo, corners, problem } when the book wasn't found (the seller can show us) */
async function findBook(photo) {
  let area = wholePhoto(photo);
  const likely = await findObject(photo, area);
  const corners = findCover({ ...smallCopy(photo), likely, size: SIZE });
  if (corners) return { photo, area, cut: cutCorners(corners), corners };

  // No four clear sides (an open book, several books): use the shape of what the model sees.
  let cut = cutOut(likely);
  if (cut.problem) return { photo, corners: START, problem: cut.problem };

  // Look again, closer: the model sees only SIZE x SIZE points, so a tight crop gives a more exact edge.
  const { left, top, right, bottom } = cut.box;
  if (right - left < 0.8 || bottom - top < 0.8) {
    const pad = 0.1 * Math.max((right - left) * photo.width, (bottom - top) * photo.height);
    const x = Math.max(0, left * photo.width - pad);
    const y = Math.max(0, top * photo.height - pad);
    const closer = {
      x,
      y,
      w: Math.min(photo.width, right * photo.width + pad) - x,
      h: Math.min(photo.height, bottom * photo.height + pad) - y,
    };
    const second = cutOut(await findObject(photo, closer));
    if (!second.problem) [cut, area] = [second, closer];
  }
  const onPhoto = ([x, y]) => [(area.x + x * area.w) / photo.width, (area.y + y * area.h) / photo.height];
  return { photo, area, cut, corners: (cut.corners ?? boxCorners(cut.box)).map(onPhoto) };
}

/** The book in the middle of a new picture. */
async function compose({ photo, area, cut }, picture) {
  const bookWidth = (cut.box.right - cut.box.left) * area.w;
  const bookHeight = (cut.box.bottom - cut.box.top) * area.h;
  const room = 1 - 2 * MARGIN;
  const height = Math.round(Math.min(MAX_HEIGHT, Math.max(bookHeight / room, ((bookWidth / room) * 4) / 3)));
  const width = Math.round((height * 3) / 4);
  const scale = Math.min((width * room) / bookWidth, (height * room) / bookHeight);

  // the searched area without its background
  const w = Math.round(area.w * scale);
  const h = Math.round(area.h * scale);
  const layer = new OffscreenCanvas(w, h);
  const ctx = layer.getContext("2d");
  ctx.imageSmoothingQuality = "high";
  if (cut.outline) {
    ctx.beginPath();
    cut.outline.forEach(([x, y]) => ctx.lineTo(x * w, y * h));
    ctx.fill();
  } else {
    const small = new OffscreenCanvas(SIZE, SIZE);
    const mask = new ImageData(SIZE, SIZE);
    cut.alpha.forEach((a, i) => (mask.data[i * 4 + 3] = a * 255));
    small.getContext("2d").putImageData(mask, 0, 0);
    ctx.drawImage(small, 0, 0, w, h);
  }
  ctx.globalCompositeOperation = "source-in";
  ctx.drawImage(photo, area.x, area.y, area.w, area.h, 0, 0, w, h);

  const canvas = new OffscreenCanvas(width, height);
  const out = canvas.getContext("2d");
  out.fillStyle = "#ffffff";
  out.fillRect(0, 0, width, height);
  out.imageSmoothingQuality = "high";
  if (picture) {
    const response = await fetch(picture);
    if (!response.ok) throw new Error(`background ${response.status}`);
    out.drawImage(await createImageBitmap(await response.blob()), 0, 0, width, height);
  }
  const x = width / 2 - ((cut.box.left + cut.box.right) / 2) * w;
  const y = height / 2 - ((cut.box.top + cut.box.bottom) / 2) * h;
  // two soft shadows, so the book lies on the surface: a wide one and a thin dark one right at its edge
  const strength = picture ? 1 : 0.55;
  for (const [blur, down, dark] of [
    [0.03, 0.012, 0.45],
    [0.006, 0.003, 0.5],
  ]) {
    out.shadowColor = `rgba(20, 16, 10, ${dark * strength})`;
    out.shadowBlur = height * blur;
    out.shadowOffsetY = height * down;
    out.drawImage(layer, x, y);
  }
  return canvas.convertToBlob({ type: "image/jpeg", quality: 0.9 });
}

let found; // the last photo and its book, so another background doesn't need a new search

async function answer({ photo, corners, picture }) {
  if (photo) {
    found = await findBook(await createImageBitmap(photo));
    return { problem: found.problem, corners: found.corners };
  }
  if (corners) {
    found = { photo: found.photo, area: wholePhoto(found.photo), cut: cutCorners(corners), corners };
    return {};
  }
  return { photo: await compose(found, picture) };
}

// One message at a time: the window may have moved on to another photo while this one is still being cut.
let queue = Promise.resolve();
self.onmessage = ({ data: { id, ...message } }) => {
  queue = queue
    .then(() => answer(message))
    .catch((err) => {
      console.error(err);
      return { problem: "failed" };
    })
    .then((result) => self.postMessage({ id, ...result }));
};
