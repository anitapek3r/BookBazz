// Lists with filters and pages: the Market's search box and filters (pages/Market.jsx), my libraries (pages/Profile.jsx),
// my history (pages/ExploreStats.jsx).
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { expect, test, vi } from "vitest";
import ExploreStats from "../src/pages/ExploreStats";
import Market from "../src/pages/Market";
import Profile from "../src/pages/Profile";
import { fakeServer } from "./server";

vi.mock("../src/auth/AuthContext", () => ({
  useAuth: () => ({ user: { id: 1, display_name: "Noa", gender: "F" }, logout() {} }),
}));

const book = (id, title) => ({
  id,
  title,
  author: "Someone",
  owner: { id: 2, display_name: "Dan", pickup_cities: [] },
  library: "SELL",
  status: "ACTIVE",
  condition: "GOOD",
  language: "EN",
  price: "20.00",
  traded: false,
  genre_names: [],
  photos: [],
  translations: [],
  bundle_items: [],
});
const page = (...books) => [200, { count: books.length, results: books }];
const NO_PAGE = [404, { detail: "Invalid page." }];

function open(path, element, answers) {
  fakeServer({ "GET /genres/": [200, []], ...answers });
  const router = createMemoryRouter([{ path: path.split("?")[0], element }], { initialEntries: [path] });
  render(<RouterProvider router={router} />);
  return { router, user: userEvent.setup() };
}

test("a search that comes from a link shows in the box, and Clear filters removes it", async () => {
  const { router, user } = open("/market", <Market />, {
    "GET /market/?": page(book(1, "Emma")),
    "GET /market/?search=dune&language=EN": page(book(2, "Dune")),
  });
  await screen.findByText("Emma");
  await act(() => router.navigate("/market?search=dune&language=EN")); // e.g. "See all of them" in Bazz's chat
  expect(await screen.findByText("Dune")).toBeInTheDocument();
  const box = screen.getByLabelText("Search by title, series or author");
  expect(box).toHaveValue("dune");
  await user.click(screen.getByRole("button", { name: "Clear filters" }));
  expect(await screen.findByText("Emma")).toBeInTheDocument();
  expect(box).toHaveValue("");
});

test("typing in the box searches, and nothing typed gets lost", async () => {
  const { router, user } = open("/market", <Market />, {
    "GET /market/?": page(book(1, "Emma")),
    "GET /market/?search=dune": page(book(2, "Dune")),
  });
  await screen.findByText("Emma");
  await user.type(screen.getByLabelText("Search by title, series or author"), "dune");
  expect(await screen.findByText("Dune")).toBeInTheDocument();
  expect(router.state.location.search).toBe("?search=dune");
});

test("a slow answer to an earlier filter doesn't replace the newer one", async () => {
  let answerSlowly;
  const { user } = open("/market", <Market />, {
    "GET /market/?": page(book(1, "Emma")),
    "GET /market/?language=RU": () => new Promise((resolve) => (answerSlowly = resolve)),
  });
  await screen.findByText("Emma");
  await user.click(screen.getByLabelText("Russian"));
  await user.click(screen.getByLabelText("Russian"));
  await act(async () => answerSlowly(page(book(3, "Anna Karenina"))));
  expect(screen.queryByText("Anna Karenina")).not.toBeInTheDocument();
  expect(screen.getByText("Emma")).toBeInTheDocument();
});

test("a Market page that doesn't exist opens the first page", async () => {
  const { router } = open("/market?page=99", <Market />, {
    "GET /market/?page=99": NO_PAGE,
    "GET /market/?": page(book(1, "Emma")),
  });
  expect(await screen.findByText("Emma")).toBeInTheDocument();
  expect(router.state.location.search).toBe("");
});

test("deleting the only book on the last page goes to the page before", async () => {
  let deleted = false;
  const { router, user } = open("/profile?page=2", <Profile />, {
    "GET /profile/stats/": [200, {}],
    "GET /profile/cities/": [200, []],
    "GET /listings/": ({ params }) => {
      if (params.page === 1) return [200, { count: 28, results: [book(1, "Emma")] }];
      return deleted ? NO_PAGE : [200, { count: 29, results: [book(2, "Dune")] }];
    },
    "DELETE /listings/2/": () => {
      deleted = true;
      return [204, ""];
    },
  });
  await screen.findByText("Dune");
  await user.click(screen.getByRole("button", { name: "Delete" }));
  await user.click(screen.getAllByRole("button", { name: "Delete" }).at(-1));
  expect(await screen.findByText("Emma")).toBeInTheDocument();
  await waitFor(() => expect(router.state.location.search).not.toContain("page"));
  expect(screen.queryByText("Your selling library is empty")).not.toBeInTheDocument();
});

test("my drafts have their own list, where a book can be edited or deleted", async () => {
  const asked = [];
  const draft = { ...book(5, "Dune"), status: "DRAFT", author: "", price: null, condition: "" };
  const { user } = open("/profile?library=SELL&show=DRAFT", <Profile />, {
    "GET /profile/stats/": [200, { active_selling: 0, active_wishlist: 0, drafts: 1 }],
    "GET /profile/cities/": [200, []],
    "GET /blocks/": [200, []],
    "GET /listings/": (config) => {
      asked.push([config.params.library, config.params.status]);
      return config.params.status === "DRAFT" ? page(draft) : page();
    },
  });
  expect(await screen.findByText("Dune")).toBeInTheDocument();
  expect(screen.getByText("Author not known")).toBeInTheDocument();
  expect(screen.getByText(/Only you can see drafts/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Delete" })).toBeInTheDocument();
  for (const name of ["Sold", "Reopen"]) expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Edit" })).toHaveAttribute("href", "/listings/5/edit");

  // a tab of its own, not a choice in the "Show" list
  expect(screen.getByRole("tab", { name: /^Drafts ?1$/ })).toHaveAttribute("aria-selected", "true");
  expect(screen.queryByRole("combobox", { name: "Show" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("tab", { name: /Selling library/ }));
  await waitFor(() => expect(asked.at(-1)).toEqual(["SELL", "ACTIVE"]));
  await user.click(screen.getByRole("combobox", { name: "Show" }));
  expect(screen.queryByRole("option", { name: "Drafts" })).not.toBeInTheDocument();
  await user.keyboard("{Escape}");
  await user.click(screen.getByRole("tab", { name: /Drafts/ }));
  expect(await screen.findByText("Dune")).toBeInTheDocument();

  await user.click(screen.getByRole("tab", { name: /Wishlist/ })); // the wishlist has no drafts
  await waitFor(() => expect(asked.at(-1)).toEqual(["BUY", "ACTIVE"]));
  expect(asked).not.toContainEqual(["BUY", "DRAFT"]);
});

test("books a moderator removed are next to Bought and Sold, and can be deleted", async () => {
  let removed = [{ ...book(4, "Bad ad"), status: "HIDDEN", final_price: null, closed_at: null }];
  const { user } = open("/profile/stats", <ExploreStats />, {
    "GET /profile/insights/": () => [
      200,
      { books_bought: 0, books_sold: 0, removed: removed.length, genres_bought: [], money_earned: 0, money_spent: 0 },
    ],
    "GET /listings/": ({ params }) => page(...(params.status === "HIDDEN" ? removed : [])),
    "DELETE /listings/4/": () => {
      removed = [];
      return [204, ""];
    },
  });
  await user.click(await screen.findByRole("tab", { name: /^Removed ?1$/ }));
  expect(await screen.findByText("Bad ad")).toBeInTheDocument();
  expect(screen.getByText("Removed by a moderator")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Delete" }));
  await user.click(screen.getAllByRole("button", { name: "Delete" }).at(-1));
  expect(await screen.findByText("Nothing was removed")).toBeInTheDocument();
  expect(await screen.findByRole("tab", { name: /^Removed ?0$/ })).toBeInTheDocument();
});

test("the profile's Show list has only what is for sale and what is sold", async () => {
  const { user } = open("/profile?library=SELL&show=HIDDEN", <Profile />, {
    "GET /profile/stats/": [200, {}],
    "GET /profile/cities/": [200, []],
    "GET /blocks/": [200, []],
    "GET /listings/": ({ params }) => (params.status === "ACTIVE" ? page(book(1, "Emma")) : page()),
  });
  expect(await screen.findByText("Emma")).toBeInTheDocument();
  await user.click(screen.getByRole("combobox", { name: "Show" }));
  expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["For sale", "Sold"]);
});

for (const [tab, status, money] of [
  ["Sold", "SOLD", "money_earned"],
  ["Bought", "BOUGHT", "money_spent"],
]) {
  test(`in My Stats the price of a ${tab.toLowerCase()} book can be corrected, and the book deleted`, async () => {
    let books = [{ ...book(6, "Emma"), status, final_price: "20.00", closed_at: "2026-12-20T10:00:00Z" }];
    const { user } = open("/profile/stats", <ExploreStats />, {
      "GET /profile/insights/": () => [
        200,
        { genres_bought: [], money_earned: 0, money_spent: 0, [money]: books[0]?.final_price ?? 0 },
      ],
      "GET /listings/": ({ params }) => page(...(params.status === status ? books : [])),
      "POST /listings/6/final-price/": ({ data }) => {
        books = [{ ...books[0], final_price: JSON.parse(data).final_price }];
        return [200, books[0]];
      },
      "DELETE /listings/6/": () => {
        books = [];
        return [204, ""];
      },
    });
    await user.click(await screen.findByRole("tab", { name: new RegExp(`^${tab}`) }));
    await user.click(await screen.findByRole("button", { name: "Edit price" }));
    const box = screen.getByRole("spinbutton");
    expect(box).toHaveValue(20); // the price it has now
    await user.clear(box);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByText("Enter the final price (0 or more).")).toBeInTheDocument();
    await user.type(box, "26.90");
    await user.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(screen.getAllByText(/26\.90/)).toHaveLength(2)); // in the list and in the total

    await user.click(screen.getByRole("button", { name: "Delete" }));
    expect(screen.getByText("It also won't count in your stats anymore.")).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Delete" }).at(-1));
    expect(await screen.findByText(`Nothing ${tab.toLowerCase()} yet`)).toBeInTheDocument();
  });
}

test("Add a book comes before Add a bookshelf, and in Drafts it opens the form for a draft", async () => {
  const { user } = open("/profile?library=SELL", <Profile />, {
    "GET /profile/stats/": [200, {}],
    "GET /profile/cities/": [200, []],
    "GET /listings/": page(book(1, "Emma")),
  });
  await screen.findByText("Emma");
  const buttons = () =>
    screen.getAllByRole("link", { name: /^Add / }).map((a) => [a.textContent, a.getAttribute("href")]);
  const shelf = ["Add a bookshelf", "/profile/shelf"];
  expect(buttons()).toEqual([["Add a book to sell", "/profile/add?library=SELL"], shelf]);
  await user.click(screen.getByRole("tab", { name: /Drafts/ }));
  await waitFor(() => expect(buttons()).toEqual([["Add a book", "/profile/add?library=SELL&draft=1"], shelf]));
});

test("a sold book can be marked as traded: no price is asked, and it can be corrected later", async () => {
  let mine = book(1, "Emma");
  const answers = {
    "GET /profile/stats/": [200, {}],
    "GET /profile/insights/": [200, { genres_bought: [] }],
    "GET /profile/cities/": [200, []],
    "GET /listings/": ({ params }) => page(...(params.status === mine.status ? [mine] : [])),
    "POST /listings/1/close/": ({ data }) => {
      sentToServer.push(JSON.parse(data));
      mine = { ...mine, status: "SOLD", traded: true, final_price: "0.00", closed_at: "2026-12-26T10:00:00Z" };
      return [200, mine];
    },
    "POST /listings/1/final-price/": ({ data }) => {
      sentToServer.push(JSON.parse(data));
      mine = { ...mine, traded: false, final_price: "30.00" };
      return [200, mine];
    },
  };
  const sentToServer = [];
  const { user } = open("/profile?library=SELL", <Profile />, answers);
  await user.click(await screen.findByRole("button", { name: "Sold" }));
  await user.click(screen.getByRole("checkbox", { name: "I traded this book for another one" }));
  expect(screen.queryByRole("spinbutton")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Mark as traded" }));
  expect(await screen.findByText("“Emma” marked as traded.")).toBeInTheDocument();
  cleanup();

  const stats = open("/profile/stats?history=SOLD", <ExploreStats />, answers);
  expect(await screen.findByText("Traded")).toBeInTheDocument();
  expect(screen.queryByText("₪0")).not.toBeInTheDocument();
  await stats.user.click(screen.getByRole("button", { name: "Edit price" }));
  await stats.user.click(screen.getByRole("checkbox")); // it was sold for money after all
  await stats.user.type(screen.getByRole("spinbutton"), "30");
  await stats.user.click(screen.getByRole("button", { name: "Save" }));
  expect(await screen.findByText("₪30")).toBeInTheDocument();
  expect(sentToServer).toEqual([{ traded: true }, { final_price: "30" }]);
});
