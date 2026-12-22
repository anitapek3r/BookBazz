// Reporting and blocking (components/Safety.jsx): from a chat, on a reader's page and on my profile.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import ChatView from "../src/components/chat/ChatView";
import { BlockedReaders } from "../src/components/Safety";
import UserProfile from "../src/pages/UserProfile";
import { fakeServer, sent } from "./server";

const DANIEL = { id: 2, display_name: "Daniel", gender: "M" };

vi.mock("../src/auth/AuthContext", () => ({ useAuth: () => ({ user: { id: 1, display_name: "Noa" } }) }));
vi.mock("../src/realtime/RealtimeContext", () => ({
  useRealtime() {},
  useRealtimeState: () => ({ setOpenConversation() {}, refreshUnread() {} }),
}));

beforeEach(() => {
  Element.prototype.scrollTo = () => {};
});

function open(address, answers) {
  const requests = fakeServer(answers);
  render(
    <MemoryRouter initialEntries={[address]}>
      <Routes>
        <Route path="/messages" element={<p>All my chats</p>} />
        <Route path="/messages/5" element={<ChatView conversationId="5" />} />
        <Route path="/users/:id" element={<UserProfile />} />
        <Route path="/profile" element={<BlockedReaders />} />
      </Routes>
    </MemoryRouter>,
  );
  return { requests, user: userEvent.setup() };
}

const chat = (canMessage) => ({
  "GET /conversations/5/": [
    200,
    { id: 5, other_user: DANIEL, listing: null, active_trade: null, can_message: canMessage },
  ],
  "GET /conversations/5/messages/": [
    200,
    {
      has_more: false,
      results: [{ id: 9, sender: DANIEL, text: "Pay me first", kind: "TEXT", created_at: "2026-12-22T10:00:00Z" }],
    },
  ],
});

test("reporting a message needs a reason, and sends which message it was", async () => {
  const { requests, user } = open("/messages/5", { ...chat(true), "POST /reports/": [201, null] });
  await user.click(await screen.findByRole("button", { name: "Report this message" }));
  await user.click(screen.getByRole("button", { name: "Send report" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Choose a reason.");
  expect(sent(requests, "POST /reports/")).toHaveLength(0);

  await user.click(screen.getByLabelText("Looks like a scam"));
  await user.type(screen.getByLabelText("More details (optional)"), "He wants money before we meet");
  await user.click(screen.getByRole("button", { name: "Send report" }));
  expect(await screen.findByRole("status")).toHaveTextContent("Thank you");
  expect(sent(requests, "POST /reports/")[0].data).toEqual({
    kind: "MESSAGE",
    id: 9,
    reason: "SCAM",
    details: "He wants money before we meet",
  });
});

test("blocking from a chat asks first, then goes back to the list of chats", async () => {
  const { requests, user } = open("/messages/5", { ...chat(true), "POST /blocks/": [204, null] });
  await user.click(await screen.findByText("More"));
  await user.click(screen.getByRole("button", { name: "Block Daniel" }));
  expect(sent(requests, "POST /blocks/")).toHaveLength(0);
  await user.click(screen.getByRole("button", { name: "Block" }));
  expect(await screen.findByText("All my chats")).toBeInTheDocument();
  expect(sent(requests, "POST /blocks/")[0].data).toEqual({ user_id: 2 });
});

test("a chat that is closed by a block can be read, not written in", async () => {
  open("/messages/5", chat(false));
  expect(await screen.findByText("Pay me first")).toBeInTheDocument();
  expect(screen.getByText("You can't send messages in this chat.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Send" })).not.toBeInTheDocument();
});

test("on a blocked reader's page the books are gone until I unblock them", async () => {
  let blocked = true;
  const { user } = open("/users/2", {
    "GET /users/2/": () => [
      200,
      { ...DANIEL, date_joined: "2026-12-14T10:00:00Z", pickup_cities: [], blocked_by_me: blocked },
    ],
    "GET /users/2/listings/": () => [200, { count: 0, results: [] }],
    "DELETE /blocks/2/": () => {
      blocked = false;
      return [204, null];
    },
  });
  expect(await screen.findByText("You blocked Daniel.")).toBeInTheDocument();
  expect(screen.queryByText("Nothing for sale right now")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Unblock" }));
  expect(await screen.findByText("Nothing for sale right now")).toBeInTheDocument();
  expect(screen.queryByText("You blocked Daniel.")).not.toBeInTheDocument();
});

test("my profile lists the readers I blocked, and unblocks them", async () => {
  const { user } = open("/profile", {
    "GET /blocks/": [200, [{ id: 2, display_name: "Daniel" }]],
    "DELETE /blocks/2/": [204, null],
  });
  await user.click(await screen.findByRole("button", { name: "Unblock" }));
  expect(screen.queryByText("Blocked users")).not.toBeInTheDocument();
});
