// The live connection (realtime/RealtimeContext.jsx): an expired token, and coming back after it was lost.
import { act, render } from "@testing-library/react";
import axios, { AxiosError } from "axios";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { tokens } from "../src/api/client";
import { RealtimeProvider, useRealtime } from "../src/realtime/RealtimeContext";
import { fakeServer } from "./server";

const USER = { id: 1 };
vi.mock("../src/auth/AuthContext", () => ({ useAuth: () => ({ user: USER }) }));

let sockets;
const events = vi.fn();
function Page() {
  useRealtime(events);
  return null;
}

beforeEach(() => {
  vi.useFakeTimers();
  events.mockClear();
  sockets = [];
  vi.stubGlobal(
    "WebSocket",
    class {
      constructor(url) {
        this.token = new URL(url).searchParams.get("token");
        sockets.push(this);
      }
      close() {}
    },
  );
  fakeServer({ "GET /conversations/": [200, []] });
  tokens.save({ access: "old", refresh: "refresh-1" });
  render(
    <RealtimeProvider>
      <Page />
    </RealtimeProvider>,
  );
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const opened = () => act(async () => sockets.at(-1).onopen());
const closed = (code, wait = 1000) =>
  act(async () => {
    sockets.at(-1).onclose({ code });
    await vi.advanceTimersByTimeAsync(wait);
  });

test("an expired token (4001) is refreshed, then it connects again with the new one", async () => {
  vi.spyOn(axios, "post").mockResolvedValue({ data: { access: "new" } });
  await opened();
  await closed(4001);
  expect(sockets.map((s) => s.token)).toEqual(["old", "new"]);
});

test("if the server is down during the refresh, it keeps trying", async () => {
  vi.spyOn(axios, "post").mockRejectedValue(new AxiosError("Network Error"));
  await opened();
  await closed(4001);
  expect(sockets).toHaveLength(2);
});

test("a refused refresh token ends the attempts", async () => {
  vi.spyOn(axios, "post").mockRejectedValue(new AxiosError("", "ERR", {}, null, { status: 401, data: {} }));
  await opened();
  await closed(4001, 60000);
  expect(sockets).toHaveLength(1);
});

test("the pages hear when a lost connection is back, not about the first one", async () => {
  await opened();
  expect(events).not.toHaveBeenCalled();
  await closed(1006);
  await opened();
  expect(events).toHaveBeenCalledWith({ type: "reconnected" });
});

test("a token that ran out is refreshed before connecting, without waiting for the server to refuse it", async () => {
  const expired = `x.${btoa(JSON.stringify({ exp: Date.now() / 1000 - 60 }))}.x`;
  const post = vi.spyOn(axios, "post").mockRejectedValueOnce(new AxiosError("Network Error"));
  post.mockResolvedValue({ data: { access: "new" } });
  await opened();
  tokens.save({ access: expired });
  await closed(1006); // the server doesn't answer the first refresh: no connection with the old token
  expect(sockets).toHaveLength(1);
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(sockets.map((s) => s.token)).toEqual(["old", "new"]);
});
