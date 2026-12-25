// Adding a book for sale (pages/ListingForm.jsx).
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { expect, test } from "vitest";
import { I18nProvider } from "../src/i18n";
import ListingForm from "../src/pages/ListingForm";
import { fakeServer, sent } from "./server";

const SAVE = "POST /listings/";
const SERVER = {
  "GET /genres/": [
    200,
    [
      { id: 7, name: "Fantasy" },
      { id: 9, name: "History" },
    ],
  ],
  [SAVE]: [201, { id: 42 }],
};
const photo = (name = "cover.jpg") => new File(["picture"], name, { type: "image/jpeg" });

function open() {
  render(
    <I18nProvider>
      <MemoryRouter initialEntries={["/profile/add?library=SELL"]}>
        <Routes>
          <Route path="/profile/add" element={<ListingForm />} />
          <Route path="/listings/42" element={<h1>The new listing</h1>} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
  return userEvent.setup();
}

async function choose(user, label, option) {
  await user.click(screen.getByRole("combobox", { name: label }));
  await user.click(await screen.findByRole("option", { name: option }));
}

/** Everything a book for sale needs, except the photo. */
async function fillIn(user) {
  await user.type(screen.getByLabelText("Title"), "The Hobbit");
  await user.type(screen.getByLabelText("Author"), "J.R.R. Tolkien");
  await choose(user, "Condition", "Good");
  await choose(user, "Language", "English");
  await user.type(screen.getByLabelText("Price (₪)"), "35");
  await user.click(await screen.findByRole("button", { name: "Fantasy" }));
}

const save = (user) => user.click(screen.getByRole("button", { name: "Put up for sale" }));

test("a complete book is sent to the server and its page opens", async () => {
  const requests = fakeServer(SERVER);
  const user = open();
  await fillIn(user);
  await user.upload(screen.getByLabelText("Add photos"), photo());
  await save(user);

  expect(await screen.findByText("The new listing")).toBeInTheDocument();
  const { data } = sent(requests, SAVE)[0];
  expect(Object.fromEntries(data)).toMatchObject({
    library: "SELL",
    title: "The Hobbit",
    author: "J.R.R. Tolkien",
    condition: "GOOD",
    language: "EN",
    price: "35",
    genres: "7",
    is_bundle: "false",
  });
  expect(data.getAll("uploaded_photos").map((file) => file.name)).toEqual(["cover.jpg"]);
});

test("a book for sale without a photo is not sent", async () => {
  const requests = fakeServer(SERVER);
  const user = open();
  await fillIn(user);
  await save(user);
  expect(screen.getByRole("alert")).toHaveTextContent("Add at least one photo of your copy.");
  expect(sent(requests, SAVE)).toHaveLength(0);
});

test("more than 10 photos are refused", async () => {
  fakeServer(SERVER);
  const user = open();
  const photos = Array.from({ length: 11 }, (_, i) => photo(`${i}.jpg`));
  await user.upload(screen.getByLabelText("Add photos"), photos);
  expect(screen.getByRole("alert")).toHaveTextContent("A listing can have at most 10 photos.");
  expect(screen.queryByAltText("Photo 1")).not.toBeInTheDocument();
});

test("a bundle needs at least 2 books", async () => {
  const requests = fakeServer(SERVER);
  const user = open();
  await user.click(screen.getByRole("radio", { name: /^Bundle/ }));
  await user.type(screen.getByLabelText("Series name"), "Mistborn");
  await user.type(screen.getByLabelText("Author"), "Brandon Sanderson");
  await user.type(screen.getByLabelText("Book 1 title"), "The Final Empire");
  await save(user);
  expect(screen.getByRole("alert")).toHaveTextContent("A bundle needs at least 2 books.");
  expect(sent(requests, SAVE)).toHaveLength(0);
});

test("a bundle stops at 50 books and the details at 5000 letters, like on the server", async () => {
  fakeServer(SERVER);
  const user = open();
  expect(screen.getByLabelText("Details (optional)")).toHaveAttribute("maxlength", "5000");
  await user.click(screen.getByRole("radio", { name: /^Bundle/ }));
  const add = screen.getByRole("button", { name: "Add another book" });
  for (let n = 0; n < 60 && !add.disabled; n += 1) fireEvent.click(add);
  expect(screen.getAllByLabelText(/^Book \d+ title$/)).toHaveLength(50);
});

test("what the server says is wrong is shown, and the form keeps what was typed", async () => {
  fakeServer({ ...SERVER, [SAVE]: [400, { price: ["Ensure this value is correct."] }] });
  const user = open();
  await fillIn(user);
  await user.upload(screen.getByLabelText("Add photos"), photo());
  await save(user);
  expect(await screen.findByRole("alert")).toHaveTextContent("Price: Ensure this value is correct.");
  expect(screen.getByLabelText("Title")).toHaveValue("The Hobbit");
});
