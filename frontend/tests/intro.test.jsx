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
