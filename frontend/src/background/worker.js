/**
 * Cuts the book out of a photo and puts it on another background, as a 3:4 picture (the shape of every cover here).
 * Runs in a Web Worker, so the page doesn't freeze meanwhile.
 *
 * Every message has an id (the answer carries it), and key + photo (Blob): a photo is searched once, then remembered.
 * In:  { } finds the books -> { books } and maybe problem: "fills" | "unclear" | "failed"
 *      { books } the seller shows where they are, four corners each -> { }
 *      { picture: address or "" = white } -> { photo: Blob }: the books on that background
 *      later: true = getting ready in advance, so everything the seller is waiting for goes first
 */
import * as ort from "onnxruntime-web/wasm";
import wasmUrl from "onnxruntime-web/ort-wasm-simd-threaded.wasm?url";
import modelUrl from "./u2netp.onnx?url";
import { findBooks, findCover } from "./edges";
import { boxCorners, cutCorners, cutOut, enlarge, SIZE } from "./shape";

const MAX_HEIGHT = 1600;
const QUICK = 192; // enough for the model to see where the books are, and 3 times faster than SIZE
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

/** How likely each point of `area` (x, y, w, h of the photo) belongs to the main object: size x size numbers 0-1. */
async function findObject(photo, area, size) {
  const session = await loadModel();
  const ctx = new OffscreenCanvas(size, size).getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(photo, area.x, area.y, area.w, area.h, 0, 0, size, size);
  const { data } = ctx.getImageData(0, 0, size, size);
  const points = size * size;
  let brightest = 1;
  for (let i = 0; i < data.length; i++) if (i % 4 < 3 && data[i] > brightest) brightest = data[i];
  // the numbers the model was trained with
  const mean = [0.485, 0.456, 0.406];
  const spread = [0.229, 0.224, 0.225];
  const input = new Float32Array(points * 3);
  for (let i = 0; i < points; i++)
    for (let c = 0; c < 3; c++) input[c * points + i] = (data[i * 4 + c] / brightest - mean[c]) / spread[c];
  const result = await session.run({ [session.inputNames[0]]: new ort.Tensor("float32", input, [1, 3, size, size]) });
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

/** -> { area, cut, books: the corners of each }; { books, problem } when the book wasn't found (the seller can show us) */
async function findBook(photo) {
  let area = wholePhoto(photo);
  const likely = await findObject(photo, area, QUICK);
  const look = { ...smallCopy(photo), likely, size: QUICK };
  const cover = findCover(look);
  const books = cover ? [cover] : findBooks(look);
  if (books) return { area, cut: cutCorners(books), books };

  // No clear sides (an open book, a spine from the side): use the shape of what the model sees.
  let cut = cutOut(enlarge(likely, QUICK, SIZE));
  if (cut.problem) return { books: [START], problem: cut.problem };

  // Here the edge comes from the model, so look again with more points, and closer when the book is small in the photo.
  let closer = area;
  const { left, top, right, bottom } = cut.box;
  if (right - left < 0.8 || bottom - top < 0.8) {
    const pad = 0.1 * Math.max((right - left) * photo.width, (bottom - top) * photo.height);
    const x = Math.max(0, left * photo.width - pad);
    const y = Math.max(0, top * photo.height - pad);
    closer = {
      x,
      y,
      w: Math.min(photo.width, right * photo.width + pad) - x,
      h: Math.min(photo.height, bottom * photo.height + pad) - y,
    };
  }
  const second = cutOut(await findObject(photo, closer, SIZE));
  if (!second.problem) [cut, area] = [second, closer];
  const onPhoto = ([x, y]) => [(area.x + x * area.w) / photo.width, (area.y + y * area.h) / photo.height];
  return { area, cut, books: [(cut.corners ?? boxCorners(cut.box)).map(onPhoto)] };
}

const pictures = new Map(); // address -> the opened background picture
function loadPicture(address) {
  if (!pictures.has(address)) {
    const loading = fetch(address).then(async (response) => {
      if (!response.ok) throw new Error(`background ${response.status}`);
      return createImageBitmap(await response.blob());
    });
    loading.catch(() => pictures.delete(address)); // e.g. offline: try again next time
    pictures.set(address, loading);
  }
  return pictures.get(address);
}

/** The book in the middle of a new picture. */
async function compose(photo, { area, cut }, picture) {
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
  if (cut.outlines) {
    for (const outline of cut.outlines) {
      ctx.beginPath();
      outline.forEach(([x, y]) => ctx.lineTo(x * w, y * h));
      ctx.fill();
    }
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
  if (picture) out.drawImage(await loadPicture(picture), 0, 0, width, height);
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

const finds = new Map(); // photo's key -> where its books are: { area, cut, books, problem }
let opened = {}; // only the last photo stays open: an open one takes a lot of memory

async function open(key, photo) {
  if (opened.key !== key) {
    const bitmap = await createImageBitmap(photo);
    opened.bitmap?.close();
    opened = { key, bitmap };
  }
  return opened.bitmap;
}

async function answer({ key, photo, books, picture }) {
  const bitmap = await open(key, photo);
  if (books) {
    finds.set(key, { area: wholePhoto(bitmap), cut: cutCorners(books), books });
    return {};
  }
  if (!finds.has(key)) finds.set(key, await findBook(bitmap));
  const found = finds.get(key);
  if (picture === undefined || found.problem) return { problem: found.problem, books: found.books };
  return { photo: await compose(bitmap, found, picture) };
}

// One job at a time; what the seller is waiting for goes before what is only prepared in advance.
const jobs = [];
let busy = false;

async function work() {
  busy = true;
  while (jobs.length) {
    const urgent = jobs.findIndex((job) => !job.later);
    const [{ id, ...job }] = jobs.splice(Math.max(0, urgent), 1);
    const result = await answer(job).catch((err) => {
      console.error(err);
      return { problem: "failed" };
    });
    self.postMessage({ id, ...result });
    await new Promise((next) => setTimeout(next)); // let new messages in
  }
  busy = false;
}

self.onmessage = ({ data }) => {
  if (data.warmUp) return loadModel().catch(() => {}); // the first photo tries again
  jobs.push(data);
  if (!busy) work();
};
