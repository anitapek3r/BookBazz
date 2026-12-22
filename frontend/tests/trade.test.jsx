// The TRADE cards in a chat (components/chat/MessageItem.jsx): the buttons of a step appear only for the person whose
// turn it is. Daniel is the seller (the chat is about his book), Noa is the buyer; Noa asked for the trade.
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import MessageItem from "../src/components/chat/MessageItem";

const SELLER = { id: 1, display_name: "Daniel" };
const BUYER = { id: 2, display_name: "Noa" };
const SAPIENS = { id: 50, title: "Sapiens", author: "Yuval Noah Harari", price: "40.00", matched_titles: [] };

const STEPS = [
  {
    step: "answering the request",
    kind: "TRADE_REQUEST",
    status: "PENDING",
    turn: SELLER,
    other: BUYER,
    payload: {},
    buttons: { "Yes, let's trade": ["respond", { accept: true }], No: ["respond", { accept: false }] },
  },
  {
    step: "choosing a book",
    kind: "TRADE_MATCHES",
    status: "MATCHING",
    turn: SELLER,
    other: BUYER,
    payload: { matches: [SAPIENS] },
    buttons: { Choose: ["select", { listing_id: 50 }] },
  },
  {
    step: "approving the trade",
    kind: "TRADE_SELECTION",
    status: "AWAITING_BUYER",
    turn: BUYER,
    other: SELLER,
    payload: { listing: SAPIENS },
    buttons: { "Approve the trade": ["confirm", { approve: true }], Reject: ["confirm", { approve: false }] },
  },
];

function show({ kind, status, turn, payload }, { me, trade = {} }) {
  const onTrade = vi.fn();
  const message = { id: 9, kind, text: "", sender: null, created_at: "2026-12-22T10:00:00Z" };
  message.payload = { trade_id: 3, ...payload };
  render(
    <ul>
      <MessageItem
        message={message}
        me={me}
        trade={{ id: 3, status, is_open: true, waiting_for: turn.id, ...trade }}
        onTrade={onTrade}
        busy={false}
      />
    </ul>,
  );
  return onTrade;
}

test("the light runs around a request for both people, only until it is answered", () => {
  const lit = (trade, me) => {
    show(STEPS[0], { me, trade });
    const on = screen.getAllByRole("listitem").at(-1).classList.contains("waiting");
    cleanup();
    return on;
  };
  expect(lit({}, SELLER)).toBe(true);
  expect(lit({}, BUYER)).toBe(true);
  expect(lit({ status: "MATCHING" }, SELLER)).toBe(false); // said yes
  expect(lit({ status: "DECLINED", is_open: false, waiting_for: null }, SELLER)).toBe(false); // said no
});

describe.each(STEPS)("$step", (step) => {
  test.each(Object.entries(step.buttons))("the person whose turn it is can press “%s”", async (name, action) => {
    const onTrade = show(step, { me: step.turn });
    await userEvent.click(screen.getByRole("button", { name }));
    expect(onTrade).toHaveBeenCalledExactlyOnceWith(...action);
  });

  test("the other person sees no buttons", () => {
    show(step, { me: step.other });
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });

  test("nobody sees buttons after the trade is over, or on the card of an older trade", () => {
    show(step, { me: step.turn, trade: { status: "CANCELLED", is_open: false, waiting_for: null } });
    show(step, { me: step.turn, trade: { id: 4 } });
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });
});
