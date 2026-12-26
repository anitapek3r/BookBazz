// Finishing drafts and publishing them (pages/ListingForm.jsx, docs/spiral/turn-3.md).
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router-dom";
import { expect, test } from "vitest";
import { I18nProvider } from "../src/i18n";
import ListingForm from "../src/pages/ListingForm";
import { fakeServer, sent } from "./server";

const PUBLISH = "POST /listings/5/publish/";
const SAVE = "PATCH /listings/5/";
const photo = (name = "book.jpg") => new File(["picture"], name, { type: "image/jpeg" });

const draft = (id, title, more = {}) => ({
  id,
  title,
  author: "Someone",
  language: "EN",
  library: "SELL",
  status: "DRAFT",
  is_bundle: false,
  condition: "",
  price: null,
  details: "",
  isbn: "",
  cover_url: "",
  genres: [],
  photos: [],
  translations: [],
  bundle_items: [],
  owner: { id: 1 },
  ...more,
});
const READY = { condition: "GOOD", price: "35.00", genres: [7], photos: [{ id: 1, image: "/a.jpg" }] };

function Profile() {
  const { search, state } = useLocation();
  return <p>{`Profile ${search} ${state?.toast ?? ""}`}</p>;
}

/** Open draft 5. The list has 4, 5, 6 and 7, in this order. */
async function open(more = {}, { ids = [4, 5, 6, 7], state = { ordering: "title" }, ...answers } = {}) {
  const asked = [];
  const requests = fakeServer({
    "GET /genres/": [200, [{ id: 7, name: "Fantasy" }]],
    "GET /listings/": ({ params }) => {
      asked.push(params);
      const results = ids.slice((params.page - 1) * 28, params.page * 28).map((id) => ({ id }));
      return [200, { count: ids.length, results }];
    },
    "GET /listings/5/": [200, draft(5, "Dune", more)],
    "GET /listings/6/": [200, draft(6, "Emma")],
    "GET /listings/7/": [200, draft(7, "Ulysses")],
    [PUBLISH]: [200, {}],
    [SAVE]: [200, {}],
    ...answers,
  });
  const router = createMemoryRouter(
    [
      { path: "/listings/:id/edit", element: <ListingForm /> },
      { path: "/profile", element: <Profile /> },
    ],
    { initialEntries: [{ pathname: "/listings/5/edit", state }] },
  );
  render(
    <I18nProvider>
      <RouterProvider router={router} />
    </I18nProvider>,
  );
  expect(await screen.findByDisplayValue("Dune")).toBeInTheDocument();
  return { requests, asked, router, user: userEvent.setup() };
}
const press = (user, name) => user.click(screen.getByRole("button", { name }));

test("the seller fills in what is missing, publishes, and the next draft opens", async () => {
  const { requests, asked, user } = await open({}, { "POST /listings/5/photos/": [201, { id: 1, image: "/a.jpg" }] });
  expect(screen.getByRole("heading", { name: "Finish the draft" })).toBeInTheDocument();
  expect(screen.getByText(/2 more drafts after this one/)).toBeInTheDocument();
  expect(asked[0]).toMatchObject({ library: "SELL", status: "DRAFT", ordering: "title" }); // R35: the seller's order
  expect(screen.getByRole("combobox", { name: "Condition" })).toHaveTextContent("Choose"); // R34: nothing is guessed

  await user.click(screen.getByRole("combobox", { name: "Condition" }));
  await user.click(screen.getByRole("option", { name: "Good" }));
  await user.type(screen.getByLabelText("Price (₪)"), "35");
  await user.click(await screen.findByRole("button", { name: "Fantasy" }));
  await user.upload(screen.getByLabelText("Add photos"), photo());
  await screen.findByAltText("Photo 1");
  await press(user, "Publish");

  expect(await screen.findByDisplayValue("Emma")).toBeInTheDocument();
  expect(sent(requests, PUBLISH)[0].data).toEqual({
    title: "Dune",
    author: "Someone",
    condition: "GOOD",
    language: "EN",
    genres: [7],
    price: "35",
    details: "",
    isbn: "",
  });
  expect(screen.getByText("“Dune” is for sale now.")).toBeInTheDocument();
  expect(screen.getByText(/1 more draft after this one/)).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("heading", { name: "Finish the draft" })).toHaveFocus());
  expect(screen.getByLabelText("Price (₪)")).toHaveValue(null); // the price of the last book didn't stay
  expect(asked).toHaveLength(1);
});

test("after the last draft the selling library opens", async () => {
  const { user } = await open(READY, { ids: [4, 5] });
  expect(screen.queryByRole("button", { name: "Skip" })).not.toBeInTheDocument();
  await press(user, "Publish");
  expect(await screen.findByText("Profile ?library=SELL “Dune” is for sale now.")).toBeInTheDocument();
});

test("everything that is missing is marked, and nothing is sent", async () => {
  const { requests, user } = await open({ author: "", language: "" });
  await press(user, "Publish");
  expect(screen.getByRole("alert")).toHaveTextContent("Fill in the marked fields.");
  expect(screen.getByLabelText("Author")).toBeInvalid();
  expect(screen.getByLabelText("Price (₪)")).toHaveAccessibleDescription("Enter a price (0 or more).");
  expect(screen.getByRole("combobox", { name: "Condition" })).toBeInvalid();
  expect(screen.getByRole("combobox", { name: "Language" })).toBeInvalid();
  expect(screen.getByText("Choose at least one genre.")).toBeInTheDocument();
  expect(screen.getByText("Add at least one photo of your copy.")).toBeInTheDocument();
  expect(screen.getByLabelText("Title")).toBeValid();
  expect(sent(requests, PUBLISH)).toHaveLength(0);

  await user.type(screen.getByLabelText("Author"), "Frank Herbert");
  expect(screen.getByLabelText("Author")).toBeValid();
});

test("when the server refuses, the draft stays open with the message", async () => {
  const { user } = await open(READY, { [PUBLISH]: [400, { detail: "This book isn't a draft any more." }] });
  await press(user, "Publish");
  expect(await screen.findByRole("alert")).toHaveTextContent("isn't a draft any more");
  expect(screen.getByRole("button", { name: "Publish" })).toBeEnabled();
});

test("a half-finished draft is saved for later", async () => {
  const { requests, user } = await open();
  await user.type(screen.getByLabelText("Details (optional)"), "Signed");
  await press(user, "Save draft");
  expect(await screen.findByText(/show=DRAFT “Dune” was saved as a draft/)).toBeInTheDocument();
  expect(sent(requests, SAVE)[0].data).toMatchObject({ title: "Dune", details: "Signed", price: null, condition: "" });
});

test("a draft isn't saved without a title or with a price below 0", async () => {
  const { requests, user } = await open();
  await user.type(screen.getByLabelText("Price (₪)"), "-5");
  await press(user, "Save draft");
  expect(screen.getByLabelText("Price (₪)")).toBeInvalid();
  await user.clear(screen.getByLabelText("Price (₪)"));
  await user.clear(screen.getByLabelText("Title"));
  await press(user, "Save draft");
  expect(screen.getByLabelText("Title")).toBeInvalid();
  expect(sent(requests, SAVE)).toHaveLength(0);
});

test("Skip opens the next draft, and skipped drafts don't come back", async () => {
  const { requests, user } = await open();
  await press(user, "Skip");
  await screen.findByDisplayValue("Emma");
  await press(user, "Skip");
  await screen.findByDisplayValue("Ulysses");
  expect(screen.queryByRole("button", { name: "Skip" })).not.toBeInTheDocument();
  expect(requests.filter((r) => !r.call.startsWith("GET"))).toEqual([]);
});

test.each([
  ["Skip", () => screen.findByDisplayValue("Emma")],
  ["Cancel", () => screen.findByText(/Profile \?library=SELL&show=DRAFT/)],
])("%s asks before changes are thrown away", async (button, arrived) => {
  const { user } = await open();
  await user.type(screen.getByLabelText("Title"), "!");
  await press(user, button);
  expect(screen.getByRole("heading", { name: "Leave without saving?" })).toBeInTheDocument();
  await press(user, "Keep editing");
  expect(screen.getByLabelText("Title")).toHaveValue("Dune!");
  await press(user, button);
  await press(user, "Leave");
  expect(await arrived()).toBeInTheDocument();
});

test("a draft can lose its only photo", async () => {
  const { user } = await open(READY, { "DELETE /listings/5/photos/1/": [204, ""] });
  await press(user, "Remove photo 1");
  await waitFor(() => expect(screen.queryByAltText("Photo 1")).not.toBeInTheDocument());
});

test("Read the cover also adds the photo to a draft that has none", async () => {
  const read = { title: "Dune", author: "Frank Herbert", language: "EN", series: "", genre_ids: [7] };
  const { requests, user } = await open(
    {},
    { "POST /ai/read-cover/": [200, read], "POST /listings/5/photos/": [201, { id: 1, image: "/a.jpg" }] },
  );
  await user.upload(screen.getByLabelText("Read the cover"), photo("cover.jpg"));
  expect(await screen.findByAltText("Photo 1")).toBeInTheDocument();
  expect(sent(requests, "POST /listings/5/photos/")[0].data.get("image").name).toBe("cover.jpg");
});

test("more than one page of drafts: the next one is found on the second page", async () => {
  const ids = Array.from({ length: 30 }, (_, i) => (i === 27 ? 5 : i === 28 ? 6 : 100 + i));
  const { user } = await open({}, { ids });
  expect(screen.getByText(/2 more drafts after this one/)).toBeInTheDocument();
  await press(user, "Skip");
  expect(await screen.findByDisplayValue("Emma")).toBeInTheDocument();
});

/** The empty form, opened from "Add a book" in my drafts. */
async function openNew(answers, address = "/profile/add?library=SELL&draft=1") {
  const requests = fakeServer({
    "GET /genres/": [200, [{ id: 7, name: "Fantasy" }]],
    "GET /listings/": [200, { count: 1, results: [{ id: 5 }] }],
    "GET /listings/5/": [200, draft(5, "Dune")],
    "POST /listings/drafts/": [201, { created: 1, ids: [5] }],
    "POST /listings/5/photos/": [201, { id: 1, image: "/a.jpg" }],
    [SAVE]: [200, {}],
    ...answers,
  });
  const router = createMemoryRouter(
    [
      { path: "/profile/add", element: <ListingForm /> },
      { path: "/listings/:id/edit", element: <ListingForm /> },
      { path: "/profile", element: <Profile /> },
    ],
    { initialEntries: [address] },
  );
  render(
    <I18nProvider>
      <RouterProvider router={router} />
    </I18nProvider>,
  );
  await screen.findByRole("heading", { name: "Add a book to sell" });
  return { requests, user: userEvent.setup() };
}

test("a new book from my drafts is saved as a draft, with its photo and what was filled in", async () => {
  const { requests, user } = await openNew();
  await press(user, "Save draft");
  expect(screen.getByRole("alert")).toHaveTextContent("Enter the title.");
  await user.type(screen.getByLabelText("Title"), "Dune");
  await user.type(screen.getByLabelText("Price (₪)"), "35");
  await user.upload(screen.getByLabelText("Add photos"), photo());
  await press(user, "Save draft");
  expect(await screen.findByText(/show=DRAFT “Dune” was saved as a draft/)).toBeInTheDocument();
  expect(sent(requests, "POST /listings/drafts/").map((r) => r.data)).toEqual([
    { books: [{ title: "Dune", author: "", language: "" }] },
  ]);
  expect(sent(requests, "POST /listings/5/photos/")).toHaveLength(1);
  expect(sent(requests, SAVE)[0].data).toMatchObject({ title: "Dune", price: "35" });
});

test("when a photo of the new draft fails, the saved draft opens instead of a second one", async () => {
  const { requests, user } = await openNew({ "POST /listings/5/photos/": [400, { image: ["Too big."] }] });
  await user.type(screen.getByLabelText("Title"), "Dune");
  await user.upload(screen.getByLabelText("Add photos"), photo());
  await press(user, "Save draft");
  expect(await screen.findByRole("heading", { name: "Finish the draft" })).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent(
    "The draft was saved, but something is missing: Photo: Too big.",
  );
  expect(sent(requests, "POST /listings/drafts/")).toHaveLength(1);
});

test("only a single book from my drafts has Save draft", async () => {
  const { user } = await openNew();
  await user.click(screen.getByRole("radio", { name: /Bundle/ }));
  expect(screen.queryByRole("button", { name: "Save draft" })).not.toBeInTheDocument();
});

test("the usual Add a book form has no Save draft", async () => {
  await openNew({}, "/profile/add?library=SELL");
  expect(screen.queryByRole("button", { name: "Save draft" })).not.toBeInTheDocument();
});

test("a book a moderator removed can't be edited, and the page says why", async () => {
  fakeServer({
    "GET /genres/": [200, []],
    "GET /listings/5/": [200, draft(5, "Dune", { ...READY, status: "HIDDEN" })],
  });
  const router = createMemoryRouter([{ path: "/listings/:id/edit", element: <ListingForm /> }], {
    initialEntries: ["/listings/5/edit"],
  });
  render(
    <I18nProvider>
      <RouterProvider router={router} />
    </I18nProvider>,
  );
  expect(await screen.findByText("A moderator removed this book. You can only delete it.")).toBeInTheDocument();
});
