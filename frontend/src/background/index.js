export { BACKGROUNDS } from "./backgrounds";

// One worker for the whole visit: it loads the model once and remembers the photos it has searched.
let worker;
let lastId = 0;
const waiting = new Map(); // message id -> who waits for the answer
const keys = new WeakMap(); // photo (Blob) -> the name the worker knows it by

function start() {
  if (worker) return;
  worker = new Worker(new URL("./worker.js", import.meta.url), { type: "module" });
  worker.onmessage = ({ data }) => {
    waiting.get(data.id)?.(data);
    waiting.delete(data.id);
  };
  worker.onerror = () => {
    waiting.forEach((answer) => answer({ problem: "failed" }));
    waiting.clear();
    worker = undefined;
  };
}

function ask(photo, message) {
  start();
  return new Promise((resolve) => {
    const id = ++lastId;
    if (!keys.has(photo)) keys.set(photo, id);
    waiting.set(id, resolve);
    worker.postMessage({ id, key: keys.get(photo), photo, ...message });
  });
}

/** Finds the books in a photo (Blob). -> { books: the corners of each, problem? } */
export const findBooks = (photo) => ask(photo, {});

/** The seller shows where the books are: four corners each, as parts (0-1) of the photo. */
export const setBooks = (photo, books) => ask(photo, { books });

/** The books on one of BACKGROUNDS -> { photo: Blob } or { problem }. later: not needed yet, so it can wait. */
export const putOn = (photo, background, { later = false } = {}) =>
  ask(photo, { picture: background.picture ? new URL(background.picture, location.href).href : "", later });

const AHEAD = 4; // photos; the seller rarely changes more of them

/** Before anyone presses "Background": loads the model and already looks for the books in these photos. */
export function getReady(photos = []) {
  if (navigator.connection?.saveData) return; // this reader asked for small downloads
  start();
  worker.postMessage({ warmUp: true });
  for (const photo of photos.slice(0, AHEAD)) ask(photo, { later: true });
}
