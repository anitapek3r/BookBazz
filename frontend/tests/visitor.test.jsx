// Looking around without an account (App.jsx, VisitorLayout.jsx): the Market and a book, then logging in.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import App from "../src/App";
import { AuthProvider } from "../src/auth/AuthContext";
import { I18nProvider } from "../src/i18n";
import { RealtimeProvider } from "../src/realtime/RealtimeContext";
import { fakeServer } from "./server";

const NOA = { id: 1, display_name: "Noa", gender: "F" };
const DUNE = {
  id: 7,
  title: "Dune",
  author: "Frank Herbert",
  owner: { pickup_cities: ["Haifa"] }, // what the server tells a visitor
  library: "SELL",
  status: "ACTIVE",
  condition: "GOOD",
  language: "EN",
  price: "20.00",
  genre_names: [],
  photos: [],
  translations: [],
  bundle_items: [],
};
const DAN = { id: 2, display_name: "Dan", gender: "M", pickup_cities: ["Haifa"] };

let loggedIn;
beforeEach(() => {
  loggedIn = false;
  vi.stubGlobal(
    "WebSocket",
    class {
      close() {}
    },
  );
});

function open(address) {
  fakeServer({
    "GET /auth/demo/": [200, { available: false }],
    "GET /genres/": [200, []],
    "GET /market/?": [200, { count: 1, results: [DUNE] }],
    "GET /listings/7/": () => [200, loggedIn ? { ...DUNE, owner: DAN } : DUNE],
    "POST /auth/login/": () => {
      loggedIn = true;
      return [200, { access: "a", refresh: "r", user: NOA }];
    },
    "GET /conversations/": [200, []],
    "GET /alerts/": [200, { unseen_count: 0, results: [] }],
  });
  render(
    <I18nProvider>
      <AuthProvider>
        <RealtimeProvider>
          <MemoryRouter initialEntries={[address]}>
            <App />
          </MemoryRouter>
        </RealtimeProvider>
      </AuthProvider>
    </I18nProvider>,
  );
  return userEvent.setup();
}

test("from the login page to the Market and a book, without an account", async () => {
  const user = open("/");
  await user.click(screen.getByRole("link", { name: "Browse the books" }));
  await user.click(await screen.findByText("Dune"));
  expect(await screen.findByText("Frank Herbert", { exact: false })).toBeInTheDocument();
  expect(screen.getByText("Haifa")).toBeInTheDocument();
  expect(screen.queryByText("Sold by", { exact: false })).not.toBeInTheDocument();
  expect(screen.queryByText("Report this book")).not.toBeInTheDocument();
});

test("logging in from a book comes back to that book, now with its seller", async () => {
  const user = open("/listings/7");
  await user.click(await screen.findByRole("link", { name: "Log in to message the seller" }));
  await user.type(screen.getByLabelText("Email"), "noa@example.com");
  await user.type(screen.getByLabelText("Password"), "a-good-password");
  await user.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByRole("button", { name: "Message Dan" })).toBeInTheDocument();
});

test("Sign up opens the sign-up form", async () => {
  const user = open("/market");
  await screen.findByText("Dune");
  await user.click(screen.getByRole("link", { name: "Sign up" }));
  expect(screen.getByLabelText("Your name")).toBeInTheDocument();
});

test("a visitor has no city search, and personal pages ask for a login", async () => {
  open("/market");
  await screen.findByText("Dune");
  expect(screen.queryByText("Near a city")).not.toBeInTheDocument();
  open("/profile");
  expect(await screen.findByLabelText("Password")).toBeInTheDocument();
});
