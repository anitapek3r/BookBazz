export { BACKGROUNDS } from "./backgrounds";

// One worker for the whole visit: loading the model is the slow part, so only the first photo waits for it.
let worker;
let lastId = 0;
const waiting = new Map(); // message id -> who waits for the answer

function ask(message) {
  if (!worker) {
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
  return new Promise((resolve) => {
    const id = ++lastId;
    waiting.set(id, resolve);
    worker.postMessage({ id, ...message });
  });
}

/** Finds the book in a photo (Blob) and remembers it, until the next photo. -> { corners, problem? } */
export const findBook = (photo) => ask({ photo });

/** The seller shows where the book is: four corners, as parts (0-1) of the photo. */
export const setCorners = (corners) => ask({ corners });

/** The remembered book on one of BACKGROUNDS -> { photo: Blob } or { problem } */
export const putOn = (background) =>
  ask({ picture: background.picture && new URL(background.picture, location.href).href });
