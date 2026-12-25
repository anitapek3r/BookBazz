// My settings page (pages/Settings.jsx): name, language, password, blocked readers, deleting the account.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import { tokens } from "../src/api/client";
import { AuthProvider, useAuth } from "../src/auth/AuthContext";
import { I18nProvider, useT } from "../src/i18n";
import Settings from "../src/pages/Settings";
import { RealtimeProvider } from "../src/realtime/RealtimeContext";
import { fakeServer, sent } from "./server";

const NOA = { id: 1, email: "noa@example.com", display_name: "Noa", gender: "F", picture: null, is_demo: false };
const CHANGE = "POST /auth/password/change/";
const DELETE = "POST /auth/me/delete/";

beforeEach(() => tokens.save({ access: "old", refresh: "old" }));

function Page() {
  const { user, checking } = useAuth();
  const { lang } = useT();
  if (checking) return null;
  return user ? <Settings key={lang} /> : <p>Logged out</p>;
}

async function open(answers = {}, me = NOA) {
  const requests = fakeServer({ "GET /auth/me/": [200, me], "GET /blocks/": [200, []], ...answers });
  render(
    <I18nProvider>
      <MemoryRouter>
        <AuthProvider>
          <Page />
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  await screen.findByRole("heading", { name: "Settings" });
  return { requests, user: userEvent.setup() };
}

const button = (name) => screen.getByRole("button", { name });

test("change my name", async () => {
  const { requests, user } = await open({ "PATCH /auth/me/": [200, { ...NOA, display_name: "Noa B" }] });
  const name = screen.getByRole("textbox", { name: "Name" });
  expect(name).toHaveValue("Noa");
  expect(button("Save")).toBeDisabled(); // nothing changed yet
  await user.type(name, " B ");
  await user.click(button("Save"));
  expect(await screen.findByText("Saved.")).toBeInTheDocument();
  expect(sent(requests, "PATCH /auth/me/")[0].data).toEqual({ display_name: "Noa B " });
  expect(name).toHaveValue("Noa B");
});

test("change my gender", async () => {
  const { requests, user } = await open({ "PATCH /auth/me/": [200, { ...NOA, gender: "M" }] });
  await user.click(screen.getByRole("radio", { name: "Male" }));
  await waitFor(() => expect(screen.getByRole("radio", { name: "Male" })).toBeChecked());
  expect(sent(requests, "PATCH /auth/me/")[0].data).toEqual({ gender: "M" });
});

test("the language can be chosen here", async () => {
  const { user } = await open();
  await user.click(screen.getByRole("radio", { name: "עברית" }));
  expect(await screen.findByRole("heading", { name: "הגדרות" })).toBeInTheDocument();
  await user.click(screen.getByRole("radio", { name: "English" }));
  expect(await screen.findByRole("heading", { name: "Settings" })).toBeInTheDocument();
});

test("a new password: this browser stays logged in with the new tokens", async () => {
  const { requests, user } = await open({ [CHANGE]: [200, { access: "new-a", refresh: "new-r" }] });
  await user.click(button("Change password"));
  await user.type(screen.getByLabelText("Current password"), "old-pass");
  await user.type(screen.getByLabelText("New password"), "new-pass-1");
  await user.click(button("Save the new password"));
  expect(await screen.findByText(/Your password was changed/)).toBeInTheDocument();
  expect(sent(requests, CHANGE)[0].data).toEqual({ current_password: "old-pass", password: "new-pass-1" });
  expect([tokens.access, tokens.refresh]).toEqual(["new-a", "new-r"]);
  expect(screen.queryByLabelText("Current password")).not.toBeInTheDocument();
});

test("after a new password the live chat connects again with the new login", async () => {
  const sockets = [];
  vi.stubGlobal(
    "WebSocket",
    class {
      constructor(url) {
        sockets.push(new URL(url).searchParams.get("token"));
      }
      close() {}
    },
  );
  const requests = fakeServer({
    "GET /auth/me/": [200, NOA],
    "GET /blocks/": [200, []],
    [CHANGE]: [200, { access: "new-a", refresh: "new-r" }],
  });
  render(
    <I18nProvider>
      <MemoryRouter>
        <AuthProvider>
          <RealtimeProvider>
            <Page />
          </RealtimeProvider>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Change password" }));
  expect(sockets).toEqual(["old"]);
  await user.type(screen.getByLabelText("Current password"), "old-pass");
  await user.type(screen.getByLabelText("New password"), "new-pass-1");
  await user.click(button("Save the new password"));
  await waitFor(() => expect(sockets).toEqual(["old", "new-a"]));
  expect(sent(requests, CHANGE)).toHaveLength(1);
  vi.unstubAllGlobals();
});

test("a wrong current password is explained and nothing changes", async () => {
  const { user } = await open({ [CHANGE]: [400, { detail: ["That isn't your current password."] }] });
  await user.click(button("Change password"));
  await user.type(screen.getByLabelText("Current password"), "nope");
  await user.type(screen.getByLabelText("New password"), "new-pass-1");
  await user.click(button("Save the new password"));
  expect(await screen.findByRole("alert")).toHaveTextContent("That isn't your current password.");
  expect(tokens.access).toBe("old");
});

test("deleting the account asks for the password first, then logs out", async () => {
  const { requests, user } = await open({ [DELETE]: [204, null] });
  await user.click(button("Delete my account"));
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByText(/This can't be undone/)).toBeInTheDocument();
  expect(dialog.getByRole("button", { name: "Delete my account" })).toBeDisabled();
  await user.type(dialog.getByLabelText("Your password"), "my-pass");
  await user.click(dialog.getByRole("button", { name: "Delete my account" }));
  expect(await screen.findByText("Logged out")).toBeInTheDocument();
  expect(sent(requests, DELETE)[0].data).toEqual({ current_password: "my-pass" });
  expect(tokens.refresh).toBeFalsy();
});

test("keeping the account sends nothing", async () => {
  const { requests, user } = await open();
  await user.click(button("Delete my account"));
  await user.click(button("Keep my account"));
  expect(screen.queryByLabelText("Your password")).not.toBeInTheDocument();
  expect(sent(requests, DELETE)).toHaveLength(0);
});

test("the readers I blocked are listed and can be unblocked", async () => {
  const { user } = await open({
    "GET /blocks/": [200, [{ id: 2, display_name: "Daniel" }]],
    "DELETE /blocks/2/": [204, null],
  });
  expect(await screen.findByRole("link", { name: "Daniel" })).toBeInTheDocument();
  await user.click(button("Unblock"));
  expect(await screen.findByText("You haven't blocked anyone.")).toBeInTheDocument();
});

test("the shared demo account can't be renamed, locked or deleted", async () => {
  await open({}, { ...NOA, is_demo: true });
  expect(screen.getByText(/shared by all visitors/)).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "Name" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "Change password" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete my account" })).not.toBeInTheDocument();
});
