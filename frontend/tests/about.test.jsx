// The About page: one part of the site per screen, uncovered while it scrolls in.
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { I18nProvider } from "../src/i18n";
import { progress } from "../src/lib/scrollReveal";
import About from "../src/pages/About";
import { fakeServer, sent } from "./server";

let me;
vi.mock("../src/auth/AuthContext", () => ({ useAuth: () => ({ user: me }) }));
beforeEach(() => {
  me = { id: 1, email: "dana@example.com", is_demo: false };
});

afterEach(() => vi.restoreAllMocks());

const show = () =>
  render(
    <I18nProvider>
      <About />
    </I18nProvider>,
  );
const movement = (reduced) =>
  vi.spyOn(window, "matchMedia").mockReturnValue({ matches: reduced, addEventListener() {}, removeEventListener() {} });
const part = (name) => screen.getByRole("heading", { name }).closest("section");

test("the page tells about every part of the site and how to contact us", () => {
  movement(false);
  show();
  for (const name of ["The idea", "Buy and sell", "Chat with the seller", "How a trade works", "Bazz, the book agent"])
    expect(screen.getByRole("heading", { name })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Contact us" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "How it works" })).toBeInTheDocument();
});

test("a part is uncovered while it scrolls in", async () => {
  movement(false);
  show();
  const section = part("Buy and sell");
  let top = window.innerHeight; // just under the screen
  section.getBoundingClientRect = () => ({ top, height: 600 });
  const scroll = () =>
    act(async () => {
      window.dispatchEvent(new Event("scroll"));
      await new Promise((done) => requestAnimationFrame(done));
    });
  await scroll();
  expect(Number(section.style.getPropertyValue("--p"))).toBe(0);
  top = 0;
  await scroll();
  expect(Number(section.style.getPropertyValue("--p"))).toBeGreaterThan(0.6); // all of it is shown from 0.6
});

test("with less movement everything is simply there", () => {
  movement(true);
  show();
  expect(part("Buy and sell").style.getPropertyValue("--p")).toBe("");
});

test("progress goes from 0 at the bottom of the screen to 1 when the middle is at the top", () => {
  expect(progress({ top: 900, height: 600 }, 800)).toBe(0);
  expect(progress({ top: 0, height: 800 }, 800)).toBeCloseTo(2 / 3);
  expect(progress({ top: -300, height: 600 }, 800)).toBe(1);
});

test("a message to the owner needs a title and a text, and says when it was sent", async () => {
  movement(true);
  const requests = fakeServer({ "POST /contact/": [204, null] });
  show();
  await userEvent.click(screen.getByRole("button", { name: "Contact us" }));
  await userEvent.type(screen.getByLabelText("Message title"), "An idea");
  await userEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Write a title and a message.");
  expect(sent(requests, "POST /contact/")).toHaveLength(0);

  await userEvent.type(screen.getByLabelText("Message"), "More comics");
  await userEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Your message was sent");
  expect(sent(requests, "POST /contact/")[0].data).toEqual({
    title: "An idea",
    message: "More comics",
    email: "dana@example.com",
  });
});

test("a message that could not be sent is not lost", async () => {
  movement(true);
  me = { id: 2, email: "noa@demo.bookbazz.app", is_demo: true };
  fakeServer({ "POST /contact/": [503, { detail: "The site can't send emails right now." }] });
  show();
  await userEvent.click(screen.getByRole("button", { name: "Contact us" }));
  expect(screen.getByLabelText("Your email, for the answer")).toHaveValue(""); // the demo has no mailbox
  await userEvent.type(screen.getByLabelText("Message title"), "Hello");
  await userEvent.type(screen.getByLabelText("Message"), "Nice site");
  await userEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Write your email, so we can answer you.");
  await userEvent.type(screen.getByLabelText("Your email, for the answer"), "dana@example.com");
  await userEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByText(/can't send emails/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await userEvent.click(screen.getByRole("button", { name: "Contact us" }));
  expect(screen.getByLabelText("Message")).toHaveValue("Nice site");
});
