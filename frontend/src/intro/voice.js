import english from "./voice-en.mp3";
import hebrew from "./voice-he.mp3";
import { RATE } from "./music";

/**
 * The voice that reads the film. Each recording is cut into its sentences here, and every sentence starts when its
 * words are on the screen: [when in the film (ms), from, to (seconds in the recording)].
 * Move a scene in timeline.js -> move its sentences too. A new recording needs new numbers.
 */
export const VOICES = {
  en: {
    file: english,
    cues: [
      [600, 0.03, 0.87], // BookBazz.
      [2550, 1.1, 3.49], // Your next book is on someone else's shelf.
      [5200, 3.74, 4.4], // Buy it.
      [5880, 4.6, 5.43], // Chat about it.
      [6750, 5.56, 6.42], // Trade for it.
      [7950, 6.7, 8.21], // Buy secondhand books
      [9600, 8.4, 12.47], // Search the Market by title, author, language or a city near you.
      [15150, 12.7, 13.71], // Chat with the seller
      [16400, 13.94, 16.77], // Ask, send photos and agree on where to meet.
      [21650, 16.95, 18.31], // Or pay with a book.
      [23050, 18.59, 19.15], // TRADE
      [24350, 19.41, 20.76], // Press TRADE in the chat
      [25900, 20.94, 22.85], // The other reader says yes or no.
      [27850, 23.06, 24.72], // BookBazz finds the match
      [29650, 24.87, 27.13], // It compares your books with their wishlist.
      [33250, 27.27, 28.44], // A book for a book
      [34600, 28.53, 29.61], // No money needed.
      [35800, 29.74, 31.44], // You both get something new to read.
      [37800, 31.71, 32.91], // Not sure what to read?
      [39200, 33.13, 34.07], // Ask Bazz
      [40300, 34.2, 37.71], // Our AI book agent looks for books that are for sale right now.
      [45900, 37.99, 38.78], // BookBazz.
      [47000, 39.03, 40.71], // Give your books a new home.
    ],
  },
  he: {
    file: hebrew,
    cues: [
      [600, 0.06, 0.77], // BookBazz.
      [2150, 0.89, 3.86], // Your next book is on someone else's shelf.
      [5200, 4.15, 4.72], // Buy it.
      [5850, 4.85, 5.58], // Chat about it.
      [6750, 5.74, 6.44], // Trade for it.
      [7950, 6.72, 12.07], // Buy secondhand books + Search the Market…
      [15150, 12.3, 13.47], // Chat with the seller
      [16450, 13.55, 16.6], // Ask, send photos and agree on where to meet.
      [21650, 16.79, 18.39], // Or pay with a book.
      [23300, 18.63, 19.26], // TRADE
      [24250, 19.5, 20.89], // Press TRADE in the chat
      [25700, 21.15, 22.97], // The other reader says yes or no.
      [27700, 23.2, 24.9], // BookBazz finds the match
      [29450, 25.12, 28.91], // It compares your books with their wishlist.
      [33350, 29.15, 30.59], // A book for a book
      [34850, 30.75, 31.58], // No money needed.
      [35750, 31.75, 34.04], // You both get something new to read.
      [38100, 34.31, 35.36], // Not sure what to read?
      [39200, 35.54, 36.5], // Ask Bazz
      [40200, 36.55, 41.68], // Our AI book agent looks for books that are for sale right now.
      [45900, 41.91, 42.68], // BookBazz.
      [46900, 42.86, 44.71], // Give your books a new home.
    ],
  },
};

/** What is still to be said from this moment of the film: [seconds from now, from, to]. Not the last bit of a sentence. */
export function left(cues, time) {
  return cues
    .map(([at, from, to]) => {
      const late = Math.max(0, (time - at) / 1000);
      return [Math.max(0, (at - time) / 1000), from + late, to];
    })
    .filter(([, from, to]) => to - from > 0.4);
}

const MUSIC = { alone: 0.6, underVoice: 0.25 }; // how loud

/**
 * When he speaks: [from, to] in ms of the film. Short pauses between sentences count as speaking, so that the music
 * doesn't jump up and down.
 */
export function speech(cues) {
  const parts = [];
  for (const [at, from, to] of cues) {
    const end = at + (to - from) * 1000;
    const before = parts.at(-1);
    if (before && at - before[1] < 700) before[1] = end;
    else parts.push([at, end]);
  }
  return parts;
}

const SILENT = { play() {}, stop() {}, follow() {}, loud() {}, close() {} };

/** The voice and the music under it. Web Audio instead of an <audio> element: it starts every sentence exactly on time, also after a jump. */
export function openVoice(lang) {
  if (!window.AudioContext) return SILENT;
  const { file, cues } = VOICES[lang] ?? VOICES.en;
  const audio = new AudioContext();
  const volume = audio.createGain();
  volume.connect(audio.destination);
  let recording = null;
  let tune = null;
  let playing = null; // the music now: { source, level }
  let speaking = [];
  let started = null; // where the film and the sound's clock were at the last play()

  const quiet = () => {
    speaking.forEach((sentence) => sentence.stop());
    speaking = [];
    if (!playing) return;
    playing.level.gain.cancelScheduledValues(audio.currentTime);
    playing.level.gain.setTargetAtTime(0, audio.currentTime, 0.04); // a sudden stop would click
    playing.source.stop(audio.currentTime + 0.25);
    playing = null;
  };
  function startMusic(time) {
    if (!tune || time / 1000 >= tune.duration) return;
    const source = audio.createBufferSource();
    const level = audio.createGain();
    source.buffer = tune;
    const now = audio.currentTime;
    const spoken = recording ? speech(cues).filter(([, to]) => to > time) : [];
    const during = spoken[0]?.[0] <= time;
    level.gain.setValueAtTime(0, now);
    level.gain.setTargetAtTime(during ? MUSIC.underVoice : MUSIC.alone, now, 0.07);
    for (const [from, to] of spoken) {
      // Down just before he speaks, slowly up after it
      level.gain.setTargetAtTime(MUSIC.underVoice, now + Math.max(0, (from - time) / 1000 - 0.25), 0.1);
      level.gain.setTargetAtTime(MUSIC.alone, now + (to - time) / 1000, 0.25);
    }
    source.connect(level);
    level.connect(volume);
    source.start(audio.currentTime, time / 1000);
    playing = { source, level };
  }
  const voice = {
    play(time) {
      quiet();
      started = { time, clock: audio.currentTime };
      if (audio.state === "suspended") audio.resume().catch(() => {}); // the browser may want a click first
      startMusic(time);
      if (!recording) return; // arrived() starts it
      speaking = left(cues, time).map(([wait, from, to]) => {
        const sentence = audio.createBufferSource();
        sentence.buffer = recording;
        sentence.connect(volume);
        sentence.start(audio.currentTime + wait, from, to - from);
        return sentence;
      });
    },
    stop() {
      quiet();
      started = null;
    },
    /** Called on every picture: puts the voice back in time if the film and the sound drifted apart. */
    follow(time) {
      if (!started || audio.state !== "running") return;
      if (Math.abs(started.time + (audio.currentTime - started.clock) * 1000 - time) > 150) voice.play(time);
    },
    loud(on) {
      volume.gain.value = on ? 1 : 0;
    },
    close() {
      quiet();
      started = null;
      composer?.terminate();
      audio.close().catch(() => {});
    },
  };

  /** The film may be running already when the recording or the music is ready. */
  const arrived = () => {
    if (started) voice.play(started.time + (audio.currentTime - started.clock) * 1000);
  };
  fetch(file)
    .then((answer) => answer.arrayBuffer())
    .then((data) => audio.decodeAudioData(data))
    .then((sound) => {
      recording = sound;
      arrived();
    })
    .catch(() => {}); // no sound: everything it says is also written in the film
  const composer = window.Worker && new Worker(new URL("./music.worker.js", import.meta.url), { type: "module" });
  if (composer)
    composer.onmessage = ({ data }) => {
      composer.terminate();
      tune = audio.createBuffer(2, data[0].length, RATE);
      data.forEach((samples, side) => tune.copyToChannel(samples, side));
      arrived();
    };
  return voice;
}
