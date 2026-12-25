// Logging in and signing up (pages/Landing.jsx), and the pages that need a login (components/RequireAuth.jsx).
import { render, screen } from "@testing-library/react";
import axios, { AxiosError } from "axios";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";
import { tokens } from "../src/api/client";
import { AuthProvider } from "../src/auth/AuthContext";
import RequireAuth from "../src/components/RequireAuth";
import { I18nProvider } from "../src/i18n";
import Landing from "../src/pages/Landing";
import { fakeServer, sent } from "./server";

const NOA = { id: 1, display_name: "Noa", gender: "F" };
const LOGGED_IN = { access: "access-1", refresh: "refresh-1", user: NOA };
const NO_DEMO = { "GET /auth/demo/": [200, { available: false }] };

afterEach(() => vi.restoreAllMocks());

function open(address = "/") {
  render(
    <I18nProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={[address]}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/market" element={<h1>The Market</h1>} />
            <Route
              path="/profile"
              element={
                <RequireAuth>
                  <h1>My profile</h1>
                </RequireAuth>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </I18nProvider>,
  );
  return userEvent.setup();
}

const submit = (name) => screen.getByRole("button", { name });

test("the right password opens the Market and keeps the user logged in", async () => {
  const requests = fakeServer({ ...NO_DEMO, "POST /auth/login/": [200, LOGGED_IN] });
  const user = open();
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await user.type(screen.getByLabelText("Password"), "a-good-password");
  await user.click(submit("Log in"));

  expect(await screen.findByText("The Market")).toBeInTheDocument();
  expect(sent(requests, "POST /auth/login/")[0].data).toEqual({
    email: "noa@example.com",
    password: "a-good-password",
  });
  expect(tokens.access).toBe("access-1");
});

test("a wrong password shows an error and stays on the page", async () => {
  fakeServer({ ...NO_DEMO, "POST /auth/login/": [401, { detail: "No active account" }] });
  const user = open();
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await user.type(screen.getByLabelText("Password"), "wrong");
  await user.click(submit("Log in"));

  expect(await screen.findByRole("alert")).toHaveTextContent("Wrong email or password.");
  expect(screen.queryByText("The Market")).not.toBeInTheDocument();
  expect(tokens.access).toBeNull();
});

test("signing up needs male or female, then creates the account", async () => {
  const requests = fakeServer({ ...NO_DEMO, "POST /auth/register/": [201, LOGGED_IN] });
  const user = open();
  await user.click(screen.getByRole("tab", { name: "Sign up" }));
  await user.type(screen.getByLabelText("Your name"), "Noa");
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await user.type(screen.getByLabelText("Password"), "a-good-password");
  await user.click(submit("Create account"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Choose male or female.");
  expect(sent(requests, "POST /auth/register/")).toHaveLength(0);

  await user.click(screen.getByLabelText("Female"));
  await user.click(submit("Create account"));
  expect(await screen.findByText("The Market")).toBeInTheDocument();
  expect(sent(requests, "POST /auth/register/")[0].data).toMatchObject({ display_name: "Noa", gender: "F" });
});

test("a visitor who isn't logged in is sent to the login page, and back after logging in", async () => {
  fakeServer({ ...NO_DEMO, "POST /auth/login/": [200, LOGGED_IN] });
  const user = open("/profile");
  expect(screen.queryByText("My profile")).not.toBeInTheDocument();
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await user.type(screen.getByLabelText("Password"), "a-good-password");
  await user.click(submit("Log in"));
  expect(await screen.findByText("My profile")).toBeInTheDocument();
});

// Coming back later: the access token lives 30 minutes, the refresh token 7 days.
const ME = "GET /auth/me/";
const EXPIRED = [401, { detail: "Token is expired" }];
const refused = (status) => new AxiosError("", "ERR", {}, null, { status, data: {} });

test("coming back after the access token expired: still logged in", async () => {
  tokens.save({ access: "old", refresh: "refresh-1" });
  vi.spyOn(axios, "post").mockResolvedValue({ data: { access: "new" } });
  fakeServer({ ...NO_DEMO, [ME]: (req) => (req.headers.Authorization === "Bearer new" ? [200, NOA] : EXPIRED) });
  open("/profile");
  expect(await screen.findByText("My profile")).toBeInTheDocument();
  expect(tokens.access).toBe("new");
});

test("when the refresh token is refused too, the login page opens", async () => {
  tokens.save({ access: "old", refresh: "too-old" });
  vi.spyOn(axios, "post").mockRejectedValue(refused(401));
  fakeServer({ ...NO_DEMO, [ME]: EXPIRED });
  open("/profile");
  expect(await screen.findByLabelText("Password")).toBeInTheDocument();
  expect(tokens.refresh).toBeNull();
});

test("a server that is down doesn't end the login", async () => {
  tokens.save({ access: "old", refresh: "refresh-1" });
  vi.spyOn(axios, "post").mockRejectedValue(refused(502));
  fakeServer({ ...NO_DEMO, [ME]: EXPIRED });
  open("/profile");
  expect(await screen.findByLabelText("Password")).toBeInTheDocument();
  expect(tokens.refresh).toBe("refresh-1");
});

test("after too many wrong passwords the page says how long to wait", async () => {
  const wait = "Too many wrong passwords. Try again in 15 minutes.";
  fakeServer({ ...NO_DEMO, "POST /auth/login/": [429, { detail: wait }] });
  const user = open();
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await user.type(screen.getByLabelText("Password"), "a-guess");
  await user.click(submit("Log in"));
  expect(await screen.findByRole("alert")).toHaveTextContent(wait);
});

test("the globe opens the two languages, and choosing one changes the page", async () => {
  fakeServer(NO_DEMO);
  const user = open();
  const globe = screen.getByRole("combobox", { name: "Site language: English" });
  await user.click(globe);
  expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["English", "עברית"]);
  expect(screen.getByRole("option", { name: "English" })).toHaveAttribute("aria-selected", "true");
  await user.click(screen.getByRole("option", { name: "עברית" }));
  expect(document.documentElement).toHaveAttribute("dir", "rtl");
  await user.click(await screen.findByRole("combobox", { name: /^שפת האתר/ }));
  await user.click(screen.getByRole("option", { name: "English" }));
  expect(document.documentElement).toHaveAttribute("dir", "ltr");
});
