// The person in the top bar (components/ProfileMenu.jsx): who I am, the language and logging out.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test } from "vitest";
import { tokens } from "../src/api/client";
import { AuthProvider } from "../src/auth/AuthContext";
import ProfileMenu from "../src/components/ProfileMenu";
import { I18nProvider } from "../src/i18n";
import { fakeServer } from "./server";

const NOA = { id: 1, email: "noa@example.com", display_name: "Noa", gender: "F", picture: "/media/noa.jpg" };

beforeEach(() => tokens.save({ access: "a", refresh: "r" }));

async function open() {
  fakeServer({ "GET /auth/me/": [200, NOA] });
  render(
    <I18nProvider>
      <MemoryRouter initialEntries={["/market"]}>
        <AuthProvider>
          <ProfileMenu />
          <p>The page</p>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Profile" }));
  return user;
}

test("it shows my picture, name and email, and leads to my profile", async () => {
  await open();
  const me = screen.getByRole("link");
  expect(me).toHaveAttribute("href", "/profile");
  expect(me).toHaveTextContent("Noa");
  expect(me).toHaveTextContent("noa@example.com");
  expect(me.querySelector("img").src).toContain("/media/noa.jpg");
});

test("the language can be changed there and back", async () => {
  const user = await open();
  expect(screen.getByRole("button", { name: "English" })).toHaveAttribute("aria-pressed", "true");
  await user.click(screen.getByRole("button", { name: "עברית" }));
  expect(document.documentElement).toHaveAttribute("dir", "rtl");
  await user.click(screen.getByRole("button", { name: "English" }));
  expect(document.documentElement).toHaveAttribute("dir", "ltr");
});

test("Log out ends the login", async () => {
  const user = await open();
  await user.click(screen.getByRole("button", { name: "Log out" }));
  expect(tokens.refresh).toBeFalsy();
  expect(screen.queryByRole("button", { name: "Profile" })).not.toBeInTheDocument();
});

test("Escape and a click outside close it", async () => {
  const user = await open();
  await user.keyboard("{Escape}");
  expect(screen.queryByText("noa@example.com")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Profile" }));
  await user.click(screen.getByText("The page"));
  expect(screen.queryByText("noa@example.com")).not.toBeInTheDocument();
});
