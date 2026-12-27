import { TOTAL } from "./timeline";

/**
 * The music under the film: a soft electronic beat. Not a recording: the notes are written here and turned into sound
 * when the film opens (music.worker.js), so there is nothing to download and it is nobody else's music.
 * 20 bars that grow (chords, bass, drums, melody), then the last chord exactly when the end card is on the screen.
 */
export const RATE = 32000; // samples a second
const LENGTH = Math.ceil((TOTAL / 1000) * RATE);
const END_CARD = 45.33; // seconds, covered(2) in timeline.js
const BAR = END_CARD / 20;
const BEAT = BAR / 4;

// F, G, A minor, C as MIDI numbers (60 = middle C)
const BARS = [
  { bass: 41, chord: [57, 60, 65, 69], melody: [84, 81, 77, 81] },
  { bass: 43, chord: [59, 62, 67, 71], melody: [83, 79, 74, 79] },
  { bass: 45, chord: [57, 60, 64, 72], melody: [84, 81, 76, 81] },
  { bass: 48, chord: [55, 60, 64, 67], melody: [84, 79, 76, 79] },
];
const RHYTHM = [0, 0.75, 1.5, 2.5, 3.25]; // the beats the chords and the bass play on

const LOUDNESS = 0.55; // so that all of it is about as strong as half a voice

const hertz = (midi) => 440 * 2 ** ((midi - 69) / 12);

/** The instruments. `at` and `length` are seconds; side: -1 left … 1 right. */
function band([left, right]) {
  let seed = 7; // the same noise every time
  const noise = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 31 - 1;

  const ready = {}; // the same notes come back in every round: each is calculated once
  /** Adds a sound to the tune; sample(i) is its next number. It starts and stops softly, or it would click. */
  function add(name, at, length, side, rise, sample) {
    const count = Math.round(length * RATE);
    ready[name] ??= Float32Array.from(
      { length: count },
      (_, i) => sample(i) * Math.min(1, i / rise, (count - i) / 400),
    );
    const from = Math.round(at * RATE);
    const sound = ready[name];
    for (let i = 0; i < count && from + i < LENGTH; i++) {
      left[from + i] += sound[i] * (1 - side);
      right[from + i] += sound[i] * (1 + side);
    }
  }
  /** Clean notes on top of each other: parts = [times the pitch, loudness, how fast it dies away]. */
  function tone(midi, at, length, loud, side, parts) {
    for (const [times, share, dies] of parts) {
      const step = (2 * Math.PI * hertz(midi) * times) / RATE;
      add(
        `tone ${[midi, times, length, loud * share, dies]}`,
        at,
        length,
        side,
        200,
        (i) => loud * share * Math.sin(step * i) * Math.exp((-dies * i) / RATE),
      );
    }
  }
  /** A burst of noise. Brighter = more like a cymbal. */
  function hiss(at, dies, loud, side, bright) {
    let soft = 0;
    let low = 0;
    add(`hiss ${[dies, bright]}`, at, dies * 4, side, 40, (i) => {
      soft += (noise() - soft) * bright;
      low += (soft - low) * 0.12;
      return loud * (soft - low) * Math.exp(-i / (dies * RATE));
    });
  }

  return {
    tone,
    /** Two saw waves a little out of tune, through a filter that closes: a soft "pluck". */
    pluck(midi, at, length, loud, side = 0) {
      const step = hertz(midi) / RATE;
      let one = 0;
      let two = 0.37;
      let a = 0;
      let b = 0;
      add(`pluck ${[midi, length, loud]}`, at, length, side, 60, (i) => {
        one = (one + step) % 1;
        two = (two + step * 1.006) % 1;
        const open = 0.05 + 0.3 * Math.exp((-9 * i) / RATE);
        a += (one + two - 1 - a) * open;
        b += (a - b) * open;
        return loud * b * Math.exp((-5 * i) / RATE);
      });
    },
    bass: (midi, at) =>
      tone(midi, at, BEAT * 0.6, 0.18, 0, [
        [1, 1, 3],
        [2, 0.5, 4], // small speakers can't play the low one
        [3, 0.2, 7],
      ]),
    kick(at) {
      let turn = 0;
      add("kick", at, 0.3, 0, 1, (i) => {
        turn += (2 * Math.PI * (48 + 75 * Math.exp((-35 * i) / RATE))) / RATE;
        return 0.36 * Math.sin(turn) * Math.exp((-13 * i) / RATE);
      });
    },
    clap: (at) => [0.006, 0.006, 0.06].forEach((dies, i) => hiss(at + i * 0.0115, dies, 0.1, 0.1 * (i - 1), 0.5)),
    hat: (at) => hiss(at, 0.025, 0.05, 0.3, 0.95),
  };
}

function write(sides) {
  const { tone, pluck, bass, kick, clap, hat } = band(sides);
  for (let bar = 0; bar < 20; bar++) {
    const at = bar * BAR;
    const { bass: low, chord, melody } = BARS[bar % 4];
    RHYTHM.forEach((beat) => {
      chord.forEach((midi, i) => pluck(midi, at + beat * BEAT, 0.55, beat ? 0.12 : 0.16, (i - 1.5) / 3));
      if (bar >= 2) bass(low, at + beat * BEAT);
    });
    for (let beat = 0; beat < 4; beat++) {
      if (bar >= 4) kick(at + beat * BEAT);
      if (bar >= 4 && beat % 2) clap(at + beat * BEAT);
      if (bar >= 8) hat(at + (beat + 0.5) * BEAT);
    }
    for (let i = 0; i < 8 && bar >= 8; i++)
      tone(melody[i % 4], at + (i * BEAT) / 2, 0.5, 0.05, i % 2 ? 0.5 : -0.5, [
        [1, 1, 9],
        [2, 0.3, 14],
        [3, 0.15, 20],
      ]);
  }
  kick(END_CARD);
  [48, 60, 64, 67, 72].forEach((midi) => {
    pluck(midi, END_CARD, 1.6, 0.16);
    tone(midi, END_CARD, 3.5, 0.05, 0, [
      [1, 1, 1.5],
      [2, 0.3, 2],
    ]);
  });
}

/** A soft room: echoes that repeat into themselves, each a little darker than the one before. */
function room(dry, delays) {
  const wet = new Float32Array(LENGTH);
  for (const seconds of delays) {
    const line = new Float32Array(Math.round(seconds * RATE));
    let dark = 0;
    for (let i = 0, at = 0; i < LENGTH; i++, at = (at + 1) % line.length) {
      const heard = line[at];
      dark += (heard - dark) * 0.5;
      line[at] = dry[i] + dark * 0.8;
      wet[i] += heard;
    }
  }
  return dry.map((sample, i) => sample + wet[i] * 0.05);
}

/** The whole tune, as long as the film: [left, right], numbers between -1 and 1. */
export function compose() {
  const sides = [new Float32Array(LENGTH), new Float32Array(LENGTH)];
  write(sides);
  const last = 1.5 * RATE; // the end fades out
  return sides
    .map((side, i) => room(side, i ? [0.031, 0.0384, 0.0424, 0.045] : [0.0297, 0.0371, 0.0411, 0.0437]))
    .map((side) => side.map((sample, i) => LOUDNESS * sample * Math.min(1, (LENGTH - 1 - i) / last)));
}
