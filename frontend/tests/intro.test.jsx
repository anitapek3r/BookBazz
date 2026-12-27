// The film about the site in a pop-up (src/intro).
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider, useAuth } from "../src/auth/AuthContext";
import { I18nProvider } from "../src/i18n";
import IntroAfterLogin from "../src/intro/IntroAfterLogin";
import IntroButton from "../src/intro/IntroButton";
import { CHAPTERS, direct, TOTAL } from "../src/intro/timeline";
import { compose, RATE } from "../src/intro/music";
import { left, speech, VOICES } from "../src/intro/voice";
import Landing from "../src/pages/Landing";
import { fakeServer } from "./server";

let tracks;
beforeEach(() => {
  tracks = [];
  // jsdom can't animate: keep what the film asks for
  Element.prototype.animate = function (frames) {
    const track = { frames, currentTime: 0, play: vi.fn(), pause: vi.fn(), cancel: vi.fn() };
    tracks.push(track);
    return track;
  };
});
afterEach(() => {
  delete Element.prototype.animate;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const show = () =>
  render(
    <I18nProvider>
      <IntroButton />
    </I18nProvider>,
  );
const film = () => screen.findByRole("dialog", { name: "How BookBazz works" });
const movement = (reduced) =>
  vi.spyOn(window, "matchMedia").mockReturnValue({ matches: reduced, addEventListener() {}, removeEventListener() {} });

const NOA = { id: 1, display_name: "Noa", gender: "F" };
/** The login page, and a page behind it like Layout's. */
function openSite(user = NOA) {
  fakeServer({
    "GET /auth/demo/": [200, { available: true }],
    "POST /auth/demo/": [200, { access: "access-1", refresh: "refresh-1", user }],
    "GET /auth/me/": [200, user],
  });
  const Page = () => (
    <>
      <h1>The Market</h1>
      <LogOut />
      <IntroAfterLogin />
    </>
  );
  const LogOut = () => <button onClick={useAuth().logout}>Log out</button>;
  const Site = () => {
    const { user: me, checking } = useAuth();
    return checking ? null : me ? <Page /> : <Landing />;
  };
  return render(
    <I18nProvider>
      <AuthProvider>
        <MemoryRouter>
          <Site />
        </MemoryRouter>
      </AuthProvider>
    </I18nProvider>,
  );
}
const tryDemo = async () => userEvent.click(await screen.findByRole("button", { name: "Try the demo" }));

const logOut = () => userEvent.click(screen.getByRole("button", { name: "Log out" }));

test("the film opens after the first login of each reader, and not again", async () => {
  movement(false);
  const { unmount } = openSite();
  await tryDemo();
  await film();
  expect(tracks.at(-1).play).toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Close" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

  await logOut();
  await tryDemo();
  await screen.findByText("The Market");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  await logOut();
  unmount();

  openSite({ ...NOA, id: 2 }); // someone else, in the same browser
  await tryDemo();
  await film();
});

test("the film doesn't open for a reader who was already logged in", async () => {
  localStorage.setItem("bookbazz.refresh", "refresh-1");
  openSite();
  await screen.findByText("The Market");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

test("the film waits until the question about gender is answered", async () => {
  openSite({ ...NOA, gender: "" });
  await tryDemo();
  await screen.findByText("The Market");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

test("with less movement the film waits for Play", async () => {
  movement(true);
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await film();
  expect(tracks.some((track) => track.play.mock.calls.length)).toBe(false);
  await userEvent.click(screen.getByRole("button", { name: "Play" }));
  expect(tracks[0].play).toHaveBeenCalled();
});

test("a part's button jumps to it", async () => {
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await film();
  await userEvent.click(screen.getByRole("button", { name: "Trade" }));
  const last = tracks.filter((track) => !track.cancel.mock.calls.length);
  expect(last.every((track) => track.currentTime === CHAPTERS.trade)).toBe(true);
  expect(screen.getByRole("button", { name: "Trade" })).toHaveAttribute("aria-current", "true");
  expect(screen.getByRole("slider")).toHaveValue(String(CHAPTERS.trade));
});

test.each([1, -1])("no movement starts before the one before it ended (direction %i)", async (side) => {
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await film();
  tracks = [];
  direct(document.querySelector(".film-stage"), side);
  expect(tracks.length).toBeGreaterThan(80);
  for (const { frames } of tracks) {
    const times = frames.map((frame) => Math.round(frame.offset * TOTAL));
    expect(times).toEqual([...times].sort((a, b) => a - b)); // a browser refuses the film otherwise
    expect(times.at(-1)).toBe(TOTAL);
  }
});

/** jsdom has no sound: a pretend AudioContext that keeps what is played, and how loud. */
function pretendSound() {
  const heard = { sentences: [], volume: { gain: { value: 1 }, connect() {} } };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (file) => ({ arrayBuffer: async () => file })),
  );
  vi.stubGlobal(
    "AudioContext",
    class {
      state = "running";
      currentTime = 0;
      gains = 0;
      createGain() {
        if (!this.gains++) return heard.volume; // the first one is the volume of everything
        const gain = { setValueAtTime() {}, cancelScheduledValues() {}, setTargetAtTime: vi.fn() };
        heard.music = gain;
        return { gain, connect() {} };
      }
      createBuffer = (_, samples, rate) => ({ duration: samples / rate, music: true, copyToChannel() {} });
      decodeAudioData = async (file) => file;
      close = async () => {};
      createBufferSource() {
        const sentence = { connect() {}, start: vi.fn(), stop: vi.fn() };
        heard.sentences.push(sentence);
        return sentence;
      }
    },
  );
  return heard;
}
const speaking = (heard) => heard.sentences.filter((sentence) => !sentence.stop.mock.calls.length);

test("the voice reads the film, stops with Pause, and goes on from the part I choose", async () => {
  movement(false);
  const heard = pretendSound();
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await film();
  await vi.waitFor(() => expect(speaking(heard)).toHaveLength(VOICES.en.cues.length));
  expect(heard.sentences[0].buffer).toBe(VOICES.en.file);

  await userEvent.click(screen.getByRole("button", { name: "Pause" }));
  expect(speaking(heard)).toHaveLength(0);

  await userEvent.click(screen.getByRole("button", { name: "Bazz" }));
  const rest = VOICES.en.cues.filter(([at]) => at >= CHAPTERS.bazz);
  expect(speaking(heard)).toHaveLength(rest.length);
  expect(speaking(heard)[0].start.mock.calls[0][0]).toBeCloseTo((rest[0][0] - CHAPTERS.bazz) / 1000);
});

test("the sound can be turned off, and stays off the next time", async () => {
  const heard = pretendSound();
  const { unmount } = show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await userEvent.click(await screen.findByRole("button", { name: "Turn the sound off" }));
  expect(heard.volume.gain.value).toBe(0);
  unmount();

  heard.volume.gain.value = 1;
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await screen.findByRole("button", { name: "Turn the sound on" });
  expect(heard.volume.gain.value).toBe(0);
});

test.each(["en", "he"])("the sentences don't talk over each other (%s)", (lang) => {
  let free = 0;
  let read = 0;
  for (const [at, from, to] of VOICES[lang].cues) {
    expect(at).toBeGreaterThanOrEqual(free);
    expect(from).toBeGreaterThanOrEqual(read);
    free = at + (to - from) * 1000;
    read = to;
  }
  expect(free).toBeLessThanOrEqual(TOTAL);
});

test("after a jump into a sentence the voice goes on in the middle of it, but not with its last bit", () => {
  const cues = [[1000, 10, 13]];
  expect(left(cues, 0)).toEqual([[1, 10, 13]]);
  expect(left(cues, 2000)).toEqual([[0, 11, 13]]);
  expect(left(cues, 3800)).toEqual([]);
});

test("at the end the film really stops, so going back on the time line doesn't start it again", async () => {
  movement(false);
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await film();
  tracks.forEach((track) => track.pause.mockClear());
  tracks.forEach((track) => (track.currentTime = TOTAL));
  await screen.findByRole("button", { name: "Watch again" });
  expect(tracks.every((track) => track.pause.mock.calls.length || track.cancel.mock.calls.length)).toBe(true);
});

test("music plays under the voice, stops with Pause and follows the time line", async () => {
  movement(false);
  const heard = pretendSound();
  vi.stubGlobal(
    "Worker",
    class {
      constructor() {
        const silence = new Float32Array((TOTAL / 1000) * RATE);
        setTimeout(() => this.onmessage({ data: [silence, silence] }));
      }
      terminate() {}
    },
  );
  const music = () => speaking(heard).filter((sound) => sound.buffer.music);
  show();
  await userEvent.click(screen.getByRole("button", { name: "How it works" }));
  await film();
  await vi.waitFor(() => expect(music()).toHaveLength(1));
  await vi.waitFor(() => expect(speaking(heard)).toHaveLength(VOICES.en.cues.length + 1));

  // Quieter from just before his first sentence, louder again after it
  const [[from, to]] = speech(VOICES.en.cues);
  const changes = heard.music.setTargetAtTime.mock.calls;
  const level = (seconds) => changes.filter(([, at]) => at <= seconds).at(-1)[0];
  expect(level(from / 1000)).toBeLessThan(level(0) / 2);
  expect(level(to / 1000 + 0.1)).toBe(level(0));

  await userEvent.click(screen.getByRole("button", { name: "Pause" }));
  expect(music()).toHaveLength(0);

  await userEvent.click(screen.getByRole("button", { name: "Trade" }));
  expect(music()).toHaveLength(1);
  expect(music()[0].start.mock.calls[0][1]).toBeCloseTo(CHAPTERS.trade / 1000);
});

test("the music is as long as the film, never too loud, and fades out", () => {
  for (const side of compose()) {
    expect(side.length / RATE).toBeCloseTo(TOTAL / 1000, 3);
    const loudest = (from, to) =>
      side.subarray(from * RATE, to * RATE).reduce((most, sample) => Math.max(most, Math.abs(sample)), 0);
    for (let second = 0; second < 47; second++) expect(loudest(second, second + 1)).toBeGreaterThan(0.02);
    expect(loudest(0, 50)).toBeLessThan(0.9);
    expect(loudest(49.2, 50)).toBeLessThan(0.01);
  }
});

test("short pauses between his sentences count as speaking", () => {
  const cues = [
    [1000, 0, 1],
    [2300, 1, 2],
    [5000, 2, 3],
  ];
  expect(speech(cues)).toEqual([
    [1000, 3300],
    [5000, 6000],
  ]);
});
