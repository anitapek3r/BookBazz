// Forgot password (pages/Passwords.jsx): asking for the link, and the page that the emailed link opens.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";
import App from "../src/App";
import { tokens } from "../src/api/client";
import { AuthProvider } from "../src/auth/AuthContext";
import { I18nProvider } from "../src/i18n";
import { fakeServer, sent } from "./server";

const FORGOT = "POST /auth/password/forgot/";
const RESET = "POST /auth/password/reset/";
const LOGIN_PAGE = { "GET /auth/demo/": [200, { available: false }] };

afterEach(() => vi.restoreAllMocks());

function open(address) {
  render(
    <I18nProvider>
      <MemoryRouter initialEntries={[address]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  return userEvent.setup();
}

const press = (user, name) => user.click(screen.getByRole("button", { name }));

test("from the login page: write the email, get a link", async () => {
  const requests = fakeServer({ ...LOGIN_PAGE, [FORGOT]: [204, null] });
  const user = open("/");
  await user.click(screen.getByRole("link", { name: "Forgot your password?" }));
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await press(user, "Send me a link");

  expect(await screen.findByRole("status")).toHaveTextContent("If there is an account with this email");
  expect(sent(requests, FORGOT)[0].data).toEqual({ email: "noa@example.com" });
});

test("signing up doesn't show the forgot link", async () => {
  fakeServer(LOGIN_PAGE);
  const user = open("/");
  await user.click(screen.getByRole("tab", { name: "Sign up" }));
  expect(screen.queryByRole("link", { name: "Forgot your password?" })).not.toBeInTheDocument();
});

test.each([
  [503, { detail: "The site can't send emails right now." }, "The site can't send emails right now."],
  [429, { detail: "Request was throttled." }, "Too many tries. Wait an hour and try again."],
])("when no email is sent (%i) the page says so and keeps the form", async (status, data, text) => {
  fakeServer({ [FORGOT]: [status, data] });
  const user = open("/forgot-password");
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await press(user, "Send me a link");
  expect(await screen.findByRole("alert")).toHaveTextContent(text);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.getByLabelText("Email")).toHaveValue("noa@example.com");
});

test("the link's page saves the new password and ends the login of this browser", async () => {
  tokens.save({ access: "old", refresh: "old" });
  const requests = fakeServer({
    ...LOGIN_PAGE,
    "GET /auth/me/": [200, { id: 1, display_name: "Noa", gender: "F" }],
    [RESET]: [204, null],
  });
  const user = open("/reset-password#7.abc-123");
  await user.type(await screen.findByLabelText("New password"), "Another-good-one-7");
  await press(user, "Save the new password");

  expect(await screen.findByRole("status")).toHaveTextContent("Your password was changed.");
  expect(sent(requests, RESET)[0].data).toEqual({ key: "7.abc-123", password: "Another-good-one-7" });
  expect(tokens.refresh).toBeNull();
  await user.click(screen.getByRole("link", { name: "Go to the login page" }));
  expect(await screen.findByLabelText("Password")).toBeInTheDocument();
});

test("a weak password says why; the link is still good, so no new one is offered", async () => {
  fakeServer({ [RESET]: [400, { password: ["This password is too common."] }] });
  const user = open("/reset-password#7.abc-123");
  await user.type(screen.getByLabelText("New password"), "12345678");
  await press(user, "Save the new password");
  expect(await screen.findByRole("alert")).toHaveTextContent("This password is too common.");
  expect(screen.queryByRole("link", { name: "Ask for a new link" })).not.toBeInTheDocument();
});

test("an old link says so and offers a new one", async () => {
  fakeServer({ [RESET]: [400, { detail: ["This link doesn't work any more. Ask for a new one."] }] });
  const user = open("/reset-password#7.old");
  await user.type(screen.getByLabelText("New password"), "Another-good-one-7");
  await press(user, "Save the new password");
  expect(await screen.findByRole("alert")).toHaveTextContent("This link doesn't work any more.");
  await user.click(screen.getByRole("link", { name: "Ask for a new link" }));
  expect(screen.getByLabelText("Email")).toBeInTheDocument();
});
