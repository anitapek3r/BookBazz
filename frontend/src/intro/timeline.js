/**
 * The film's script: who moves, when and how (times in milliseconds from the start).
 *
 * Every moving element (data-a="name" in Film.jsx) gets one Web Animations track as long as the whole film, so the
 * browser is the only clock: pausing, or jumping to another moment, is setting the same currentTime on all of them.
 */
export const TOTAL = 44800;
export const CHAPTERS = { buy: 7800, chat: 15000, trade: 21200, bazz: 34400 };

const OUT = "cubic-bezier(0.16, 1, 0.3, 1)"; // arrives fast, settles slowly
const IN_OUT = "cubic-bezier(0.65, 0, 0.35, 1)"; // camera, cursor, wipes

const glow = (rgb, on) => `0 0 0 ${on * 4}px rgba(${rgb}, ${on}), 0 0 ${on * 32}px rgba(${rgb}, ${on * 0.6})`;

/** { x, y, s, r, o, ...css } -> a keyframe. x follows the reading direction: in Hebrew everything is mirrored. */
function frame({ x = 0, y = 0, s = 1, r = 0, o = 1, ...css }, side) {
  return { transform: `translate(${x * side}px, ${y}px) scale(${s}) rotate(${r * side}deg)`, opacity: o, ...css };
}

/** The state at the start, then steps [at, duration, changes, easing?]; between the steps nothing moves. */
export function keyframes(start, steps, side = 1) {
  let state = start;
  const frames = [{ offset: 0, ...frame(state, side) }];
  for (const [at, duration, changes, easing = OUT] of steps) {
    frames.push({ offset: at / TOTAL, ...frame(state, side), easing });
    state = { ...state, ...changes };
    frames.push({ offset: (at + duration) / TOTAL, ...frame(state, side) });
  }
  return [...frames, { offset: 1, ...frame(state, side) }];
}

/** Starts the film, paused at 0. `side`: 1 = left to right, -1 = right to left. Returns all the animations. */
export function direct(stage, side) {
  const all = [];
  /** Steps can be a function of the element's number, for things that come one after the other. */
  const move = (name, start, steps) =>
    stage.querySelectorAll(`[data-a="${name}"]`).forEach((el, i) => {
      const list = typeof steps === "function" ? steps(i) : steps;
      const animation = el.animate(keyframes(start, list, side), { duration: TOTAL, fill: "both" });
      animation.pause();
      all.push(animation);
    });

  // `visibility` too: a scene that isn't on the screen costs the browser nothing
  const OFF = { o: 0, visibility: "hidden" };
  const ON = { o: 1, visibility: "visible" };
  const scene = (name, from, to) => move(name, OFF, [[from, 1, ON], ...(to ? [[to, 1, OFF]] : [])]);
  const rise = (name, at, gap = 90, y = 34) => move(name, { y, o: 0 }, (i) => [[at + i * gap, 700, { y: 0, o: 1 }]]);
  const pop = (name, at, gap = 0) =>
    move(name, { s: 0.7, y: 12, o: 0 }, (i) => [[at + i * gap, 500, { s: 1, y: 0, o: 1 }]]);
  const type = (name, at, each) => move(name, { o: 0 }, (i) => [[at + i * each, 1, { o: 1 }]]);
  /** The mouse: [at, x, y] = where it is by then; clicks = when it presses. */
  const mouse = (name, start, stops, clicks) => {
    move(name, { ...start, o: 0 }, [
      [stops[0][0] - 900, 200, { o: 1 }],
      ...stops.flatMap(([at, x, y]) => [
        [at - 700, 700, { x, y }, IN_OUT],
        ...(clicks.includes(at)
          ? [
              [at + 60, 90, { s: 0.82 }],
              [at + 150, 200, { s: 1 }],
            ]
          : []),
      ]),
    ]);
  };
  const press = (name, at) =>
    move(name, {}, [
      [at + 60, 90, { s: 0.93 }],
      [at + 150, 350, { s: 1 }],
    ]);

  // A shelf of books rises, covers the screen while the scene behind it changes, and leaves at the top.
  const WIPES = [1500, 20700, 40500];
  move("spine", { y: 780 }, (i) =>
    WIPES.flatMap((at) => [
      [at + ((i * 5) % 8) * 35, 560, { y: 0 }, IN_OUT],
      [at + 860 + ((i * 3) % 8) * 35, 560, { y: -780 }, IN_OUT],
      [at + 1800, 0, { y: 780 }],
    ]),
  );
  const covered = (n) => WIPES[n] + 830;

  // 1. The name
  scene("s-name", 0, covered(0));
  move("name", { y: 40, s: 0.9, o: 0 }, [[80, 650, { y: 0, s: 1, o: 1 }]]);

  // 2. The promise
  scene("s-promise", covered(0), 7800);
  move("promise", { y: 0 }, [[4950, 500, { y: -40, o: 0 }]]);
  rise("promise-line", 2550, 450);
  move("verb", { y: 60, o: 0 }, (i) => [
    [5200 + i * 450, 650, { y: 0, o: 1 }],
    [7480, 300, { s: 1.12, o: 0 }],
  ]);

  // 3. Buy
  scene("s-buy", 7800, 15000);
  rise("buy-cap", 7900, 130);
  move("buy-panel", { y: 330, o: 0 }, [
    [7900, 900, { y: 0, o: 1 }],
    [12050, 800, { s: 1.3, y: 40 }, IN_OUT],
    [12950, 600, { s: 1, y: 0 }, IN_OUT],
  ]);
  move("buy-grid", {}, [
    [8800, 900, { y: -196 }, IN_OUT],
    [9800, 700, { y: 0 }, IN_OUT],
  ]);
  type("query", 10750, 47);
  move("buy-other", {}, [[11750, 400, { o: 0.12, s: 0.94 }]]);
  move("buy-found", { boxShadow: glow("47, 143, 112", 0) }, [[11750, 400, { boxShadow: glow("47, 143, 112", 1) }]]);
  mouse(
    "buy-mouse",
    { x: 430, y: 380 },
    [
      [10600, 210, 46],
      [12700, 246, 200],
      [14300, 335, 284],
    ],
    [10600, 12700, 14300],
  );
  move("buy-page", { x: 500 }, [[12950, 650, { x: 0 }]]);
  press("buy-message", 14300);

  // 4. Chat
  scene("s-chat", 15000, covered(1));
  rise("chat-cap", 15100, 130);
  move("chat-panel", { y: 60, o: 0 }, [[15000, 700, { y: 0, o: 1 }]]);
  move("bubble", { y: 26, s: 0.8, o: 0 }, (i) => [[[15700, 16800, 17850, 19000][i], 450, { y: 0, s: 1, o: 1 }]]);

  // 5. The big one
  scene("s-pay", covered(1), 23500);
  rise("pay-small", 21800);
  move("pay-word", { s: 0.5, o: 0 }, [
    [22050, 800, { s: 1, o: 1 }],
    [23100, 400, { s: 9, o: 0 }, "cubic-bezier(0.7, 0, 0.84, 0)"],
  ]);
  move("pay-line", { o: 1 }, [[23100, 200, { o: 0 }]]);

  // 6. Ask for a trade
  scene("s-ask", 23500, 27000);
  rise("ask-cap", 25250, 130); // after the closeup, which covers this side
  move("ask-panel", { s: 1.35, y: 60, o: 0 }, [
    [23500, 500, { o: 1 }],
    [24950, 700, { s: 1, y: 0 }, IN_OUT],
  ]);
  mouse("ask-mouse", { x: 200, y: 300 }, [[24600, 412, 42]], [24600]);
  press("ask-trade", 24600);
  pop("ask-card", 25050);
  move("ask-waiting", {}, [[25850, 200, { o: 0 }]]);
  pop("ask-yes", 25950);

  // 7. The match
  scene("s-match", 27000, 30900);
  rise("match-cap", 27100, 130);
  move("match-row", { x: 90, o: 0 }, (i) => [[27100 + i * 180, 750, { x: 0, o: 1 }]]);
  move("match-other", {}, [[28700, 400, { o: 0.22, s: 0.92 }]]);
  move("match-one", { boxShadow: glow("236, 155, 54", 0) }, [
    [28700, 500, { s: 1.12, boxShadow: glow("236, 155, 54", 1) }],
  ]);
  move("match-link", { s: 0, o: 0 }, [[28950, 450, { s: 1, o: 1 }]]);
  pop("match-tag", 29200);

  // 8. The swap
  scene("s-swap", 30900, 34400);
  rise("swap-cap", 31000, 130);
  move("reader", { y: 40, o: 0 }, (i) => [[31000 + i * 120, 700, { y: 0, o: 1 }]]);
  pop("swap-step", 31500, 550);
  move("swap-mine", { y: 40, o: 0 }, [
    [31100, 600, { y: 0, o: 1 }],
    [32700, 450, { x: 140, y: -64, r: 8 }, "cubic-bezier(0.45, 0, 0.7, 0.6)"],
    [33150, 550, { x: 280, y: 0, r: 0 }],
  ]);
  move("swap-theirs", { y: 40, o: 0 }, [
    [31200, 600, { y: 0, o: 1 }],
    [32700, 450, { x: -140, y: 64, r: 8 }, "cubic-bezier(0.45, 0, 0.7, 0.6)"],
    [33150, 550, { x: -280, y: 0, r: 0 }],
  ]);

  // 9. Bazz
  scene("s-bazz", 34400, covered(2));
  rise("bazz-cap", 34500, 130);
  move("bazz", { y: 190 }, [[34500, 900, { y: 0 }]]);
  move(
    "bazz-arm",
    { o: 0 },
    [35300, 35900, 36500, 38700, 39300].flatMap((at) => [
      [at, 1, { o: 1 }],
      [at + 300, 1, { o: 0 }],
    ]),
  );
  move("bazz-panel", { s: 0.6, y: 60, o: 0 }, [[34900, 700, { s: 1, y: 0, o: 1 }]]);
  type("wish", 35700, 45);
  pop("bazz-answer", 37300);
  move("bazz-pick", { x: 60, o: 0 }, (i) => [[37700 + i * 260, 600, { x: 0, o: 1 }]]);

  // 10. The end card stays
  scene("s-end", covered(2));
  move("end-name", { y: 30, s: 0.92, o: 0 }, [[41800, 900, { y: 0, s: 1, o: 1 }]]);
  rise("end-line", 42200, 150);

  return all;
}
