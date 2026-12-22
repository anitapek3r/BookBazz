// An open chat (components/chat/ChatView.jsx): how messages are grouped, sending, and messages that arrive live.
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import ChatView from "../src/components/chat/ChatView";
import { fakeServer, sent } from "./server";

const NOA = { id: 1, display_name: "Noa", gender: "F" };
const DANIEL = { id: 2, display_name: "Daniel", gender: "M" };
const SEND = "POST /conversations/5/messages/";
const live = vi.hoisted(() => ({ handler: null }));

vi.mock("../src/auth/AuthContext", () => ({ useAuth: () => ({ user: { id: 1, display_name: "Noa" } }) }));
vi.mock("../src/realtime/RealtimeContext", () => ({
  useRealtime: (handler) => (live.handler = handler),
  useRealtimeState: () => ({ setOpenConversation() {}, refreshUnread() {} }),
}));

const message = (id, sender, text, time) => ({
  id,
  sender,
  text,
  kind: "TEXT",
  created_at: `2026-12-17T${time}:00Z`,
});

const SERVER = {
  "GET /conversations/5/": [200, { id: 5, other_user: DANIEL, listing: null, active_trade: null, can_message: true }],
  "GET /conversations/5/messages/": [
    200,
    {
      has_more: false,
      results: [
        message(1, DANIEL, "Hi!", "10:00"),
        message(2, DANIEL, "Is it still for sale?", "10:02"),
        message(3, DANIEL, "Hello?", "11:30"),
        message(4, NOA, "Yes, it is", "11:31"),
      ],
    },
  ],
  [SEND]: [201, message(5, NOA, "See you Thursday", "11:32")],
};

beforeEach(() => {
  Element.prototype.scrollTo = () => {};
});

async function open() {
  const requests = fakeServer(SERVER);
  render(
    <MemoryRouter>
      <ChatView conversationId="5" />
    </MemoryRouter>,
  );
  await screen.findByText("Hi!");
  return { requests, user: userEvent.setup() };
}
const row = (text) => screen.getByText(text).closest("li");
const hasTime = (text) => row(text).querySelector("time") !== null;

test("messages of one person within 5 minutes join, with one time under the last", async () => {
  await open();
  expect(hasTime("Hi!")).toBe(false);
  expect(hasTime("Is it still for sale?")).toBe(true);
  expect(hasTime("Hello?")).toBe(true); // an hour and a half later: a new block
  expect(row("Hello?")).not.toHaveClass("joins-above");
  expect(row("Yes, it is")).toHaveClass("mine");
  expect(within(row("Hi!")).getByText("Daniel:")).toBeInTheDocument(); // for screen readers
});

test("Enter sends the message and empties the box; an empty message can't be sent", async () => {
  const { requests, user } = await open();
  const box = screen.getByLabelText("Message");
  expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  await user.type(box, "See you Thursday{Enter}");
  expect((await screen.findByText("See you Thursday")).closest("li")).toHaveClass("mine");
  expect(sent(requests, SEND)[0].data).toEqual({ text: "See you Thursday" });
  expect(box).toHaveValue("");
});

test("a blocked chat can be read but not written in", async () => {
  fakeServer({
    ...SERVER,
    "GET /conversations/5/": [
      200,
      { id: 5, other_user: DANIEL, listing: null, active_trade: null, can_message: false },
    ],
  });
  render(
    <MemoryRouter>
      <ChatView conversationId="5" />
    </MemoryRouter>,
  );
  expect(await screen.findByText("You can't send messages in this chat.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Send" })).not.toBeInTheDocument();
});

test("every message of the other person can be reported, my own can't", async () => {
  await open();
  const report = (text) => within(row(text)).queryByRole("button", { name: "Report this message" });
  expect(report("Hi!")).toBeInTheDocument();
  expect(report("Is it still for sale?")).toBeInTheDocument();
  expect(report("Yes, it is")).not.toBeInTheDocument();
});

test("a live message appears once, and only in its own chat", async () => {
  await open();
  const event = { type: "message", conversation_id: 5, message: message(6, DANIEL, "Great!", "11:33") };
  act(() => live.handler(event));
  act(() => live.handler(event));
  act(() => live.handler({ ...event, conversation_id: 9, message: message(7, DANIEL, "Other chat", "11:34") }));
  expect(screen.getAllByText("Great!")).toHaveLength(1);
  expect(screen.queryByText("Other chat")).not.toBeInTheDocument();
});

test("after a lost connection, the messages that were missed appear", async () => {
  await open();
  const [status, page] = SERVER["GET /conversations/5/messages/"];
  const missed = [...page.results, message(8, DANIEL, "Are you there?", "12:00")];
  fakeServer({ ...SERVER, "GET /conversations/5/messages/": [status, { ...page, results: missed }] });
  act(() => live.handler({ type: "reconnected" }));
  expect(await screen.findByText("Are you there?")).toBeInTheDocument();
  expect(screen.getAllByText("Hi!")).toHaveLength(1);
});
