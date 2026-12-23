// Photo of a shelf (pages/ShelfReader.jsx, components/ShelfList.jsx; docs/spiral/turn-1.md and turn-2.md).
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { expect, test, vi } from "vitest";
import { I18nProvider } from "../src/i18n";
import { rotatePhoto } from "../src/lib/rotatePhoto";
import ShelfReader from "../src/pages/ShelfReader";
import { fakeServer, sent } from "./server";

const READ = "POST /ai/read-shelf/";
const BOOKS = [
  { title: "The Hobbit", author: "J.R.R. Tolkien", language: "EN" },
  { title: "אניגמה", author: "", language: "HE" },
];
const photo = (name = "shelf.jpg") => new File(["picture"], name, { type: "image/jpeg" });

// jsdom can't draw a turned picture, so a turned photo is a file whose name says by how much
vi.mock("../src/lib/rotatePhoto", () => ({
  rotatePhoto: vi.fn(async (file, degrees) => new File(["turned"], `${degrees}-${file.name}`, { type: "image/jpeg" })),
}));

function Elsewhere() {
  const { pathname, search } = useLocation();
  return <p>{`Now at ${pathname}${search}`}</p>;
}

function open() {
  render(
    <I18nProvider>
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<ShelfReader />} />
          <Route path="*" element={<Elsewhere />} />
        </Routes>
      </MemoryRouter>
    </I18nProvider>,
  );
  return userEvent.setup();
}

const choose = (user, file = photo()) => user.upload(screen.getByLabelText(/Choose a photo|Try another photo/), file);
const press = (user, name) => user.click(screen.getByRole("button", { name }));
const sentPhotos = (requests) => sent(requests, READ).map((r) => r.data.get("image").name);

test("the books that were read are listed, ready to be corrected", async () => {
  const requests = fakeServer({ [READ]: [200, { books: BOOKS }] });
  const user = open();
  await choose(user);
  await press(user, "Read the shelf");

  expect(await screen.findByRole("heading", { name: "2 books found" })).toHaveFocus();
  expect(screen.getByLabelText("Title of book 1")).toHaveValue("The Hobbit");
  expect(screen.getByLabelText("Author of book 1")).toHaveValue("J.R.R. Tolkien");
  expect(screen.getByRole("combobox", { name: "Language of book 1" })).toHaveTextContent("English");
  expect(screen.getByLabelText("Title of book 2")).toHaveValue("אניגמה");
  expect(screen.getByLabelText("Author of book 2")).toHaveValue("");
  expect(screen.getByRole("checkbox", { name: "Save book 1" })).toBeChecked();
  expect(sentPhotos(requests)).toEqual(["shelf.jpg"]);
});

test("while the shelf is read the page says so, and no second photo can be sent", async () => {
  let finish;
  fakeServer({ [READ]: () => new Promise((resolve) => (finish = () => resolve([200, { books: BOOKS }]))) });
  const user = open();
  await choose(user);
  await press(user, "Read the shelf");

  expect(screen.getByRole("status")).toHaveTextContent("Reading the shelf…");
  expect(screen.getByRole("img", { name: "The photo you chose" })).toBeInTheDocument();
  expect(screen.getByLabelText("Try another photo")).toBeDisabled();
  for (const name of ["Turn left", "Turn right", "Read the shelf"])
    expect(screen.getByRole("button", { name })).toBeDisabled();
  finish();
  await screen.findByDisplayValue("The Hobbit");
  expect(screen.getByLabelText("Try another photo")).toBeEnabled();
});

test.each([
  [422, "No books could be read in this photo. Try a sharp, closer photo with good light."],
  [503, "Reading a shelf needs the AI, which isn't available right now."],
])("a %i answer shows its message and a way to add a book by hand", async (status, detail) => {
  fakeServer({ [READ]: [status, { detail }] });
  const user = open();
  await choose(user);
  await press(user, "Read the shelf");

  expect(await screen.findByRole("alert")).toHaveTextContent(detail);
  expect(screen.getByRole("link", { name: "Add a book by hand" })).toHaveAttribute("href", "/profile/add?library=SELL");
  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});

test("the old list goes away when the next photo can't be read", async () => {
  const answers = [
    [200, { books: BOOKS }],
    [422, { detail: "No books could be read in this photo." }],
  ];
  fakeServer({ [READ]: () => answers.shift() });
  const user = open();
  await choose(user);
  await press(user, "Read the shelf");
  await screen.findByDisplayValue("The Hobbit");
  await choose(user, photo("dark.jpg"));
  await press(user, "Read the shelf");

  await screen.findByRole("alert");
  expect(screen.queryByDisplayValue("The Hobbit")).not.toBeInTheDocument();
});

test("a photo over 10 MB is not sent", async () => {
  const requests = fakeServer({});
  const user = open();
  const big = photo("big.jpg");
  Object.defineProperty(big, "size", { value: 10 * 1024 * 1024 + 1 });
  await choose(user, big);

  expect(await screen.findByRole("alert")).toHaveTextContent("is bigger than 10 MB");
  expect(requests).toEqual([]);
});

// ---------------------------------------------------------------- R12: turn the photo first

test("nothing is sent before Read the shelf is pressed", async () => {
  const requests = fakeServer({});
  const user = open();
  expect(screen.queryByRole("button", { name: "Read the shelf" })).not.toBeInTheDocument();
  await choose(user);
  await press(user, "Turn right");

  expect(screen.getByRole("button", { name: "Read the shelf" })).toBeInTheDocument();
  expect(requests).toEqual([]);
});

test("the photo is sent the way it was turned, always turned from the original", async () => {
  const requests = fakeServer({ [READ]: [200, { books: BOOKS }] });
  const user = open();
  await choose(user);
  await press(user, "Turn left");
  await press(user, "Read the shelf");
  await screen.findByDisplayValue("The Hobbit");
  await press(user, "Turn left");
  expect(screen.queryByDisplayValue("The Hobbit")).not.toBeInTheDocument(); // that list was for the photo as it was
  await press(user, "Read the shelf");
  await screen.findByDisplayValue("The Hobbit");

  expect(sentPhotos(requests)).toEqual(["270-shelf.jpg", "180-shelf.jpg"]);
});

test("the photo can't be read while it is still being turned", async () => {
  fakeServer({});
  let finish;
  rotatePhoto.mockImplementationOnce((file) => new Promise((resolve) => (finish = () => resolve(file))));
  const user = open();
  await choose(user);
  await press(user, "Turn right");
  expect(screen.getByRole("button", { name: "Read the shelf" })).toBeDisabled();
  finish();
  await waitFor(() => expect(screen.getByRole("button", { name: "Read the shelf" })).toBeEnabled());
});

test("a photo that can't be turned says so and can still be read", async () => {
  const requests = fakeServer({ [READ]: [200, { books: BOOKS }] });
  rotatePhoto.mockRejectedValueOnce(new Error("no"));
  const user = open();
  await choose(user);
  await press(user, "Turn right");
  expect(await screen.findByRole("alert")).toHaveTextContent("Couldn't turn the photo.");
  await press(user, "Read the shelf");
  await screen.findByDisplayValue("The Hobbit");
  expect(sentPhotos(requests)).toEqual(["shelf.jpg"]);
});

// ---------------------------------------------------------------- R13: a small photo

/** The browser tells the page how big the picture is when it has loaded. */
function loaded(width, height) {
  const img = screen.getByRole("img", { name: "The photo you chose" });
  Object.defineProperties(img, {
    naturalWidth: { value: width, configurable: true },
    naturalHeight: { value: height, configurable: true },
  });
  fireEvent.load(img);
}

test("a small photo gets a warning and can still be read", async () => {
  fakeServer({ [READ]: [200, { books: BOOKS }] });
  const user = open();
  await choose(user);
  loaded(1199, 800);
  expect(screen.getByText(/This photo is small/)).toBeInTheDocument();
  await press(user, "Read the shelf");
  expect(await screen.findByDisplayValue("The Hobbit")).toBeInTheDocument();
});

test("a photo of 1200 pixels on its longer side gets no warning", async () => {
  fakeServer({});
  const user = open();
  await choose(user);
  loaded(800, 1200);
  expect(screen.queryByText(/This photo is small/)).not.toBeInTheDocument();
});

// ---------------------------------------------------------------- turn 2: correct the list and save drafts

const SAVE = "POST /listings/drafts/";

/** The page with the list of BOOKS on it. */
async function openList(answers = {}, books = BOOKS) {
  const requests = fakeServer({ [READ]: [200, { books }], [SAVE]: [201, { created: 1 }], ...answers });
  const user = open();
  await choose(user);
  await press(user, "Read the shelf");
  await screen.findByRole("heading", { name: /found/ });
  return { user, requests };
}
const savedBooks = (requests) => sent(requests, SAVE).map((r) => r.data.books);

test("the corrected books are saved as drafts, and the page goes to them", async () => {
  const { user, requests } = await openList();
  const author = screen.getByLabelText("Author of book 2");
  await user.type(author, "מיכאל בר זוהר");
  await user.clear(screen.getByLabelText("Title of book 1"));
  await user.type(screen.getByLabelText("Title of book 1"), "Emma");
  await user.click(screen.getByRole("combobox", { name: "Language of book 1" }));
  await user.click(screen.getByRole("option", { name: "Russian" }));
  await press(user, "Save 2 books as drafts");

  expect(await screen.findByText("Now at /profile?library=SELL&show=DRAFT")).toBeInTheDocument();
  expect(savedBooks(requests)).toEqual([
    [
      { title: "Emma", author: "J.R.R. Tolkien", language: "RU" },
      { title: "אניגמה", author: "מיכאל בר זוהר", language: "HE" },
    ],
  ]);
});

test("unchecked and removed books aren't saved, and added ones are", async () => {
  const more = { title: "Dune", author: "Frank Herbert", language: "EN" };
  const { user, requests } = await openList({}, [...BOOKS, more]);
  await user.click(screen.getByRole("checkbox", { name: "Save book 1" }));
  await press(user, "Remove book 2");
  await press(user, "Add a missing book");
  await waitFor(() => expect(screen.getByLabelText("Title of book 3")).toHaveFocus());
  await user.keyboard("Dune");
  await user.type(screen.getByLabelText("Author of book 3"), "Frank Herbert");
  await press(user, "Save 2 books as drafts");

  await screen.findByText(/Now at/);
  expect(savedBooks(requests)).toEqual([[more, more]]); // R20: the same title and author twice, like two volumes
});

test("nothing is saved while a checked book has no title", async () => {
  const { user, requests } = await openList();
  await user.clear(screen.getByLabelText("Title of book 2"));
  await press(user, "Save 2 books as drafts");

  expect(screen.getByText("Write the title, or uncheck this book.")).toBeInTheDocument();
  expect(screen.getByLabelText("Title of book 2")).toHaveFocus();
  expect(screen.getByLabelText("Title of book 2")).toBeInvalid();
  expect(savedBooks(requests)).toEqual([]);

  await user.click(screen.getByRole("checkbox", { name: "Save book 2" }));
  expect(screen.queryByText("Write the title, or uncheck this book.")).not.toBeInTheDocument();
  await press(user, "Save 1 book as a draft");
  await screen.findByText(/Now at/);
  expect(savedBooks(requests)).toEqual([[BOOKS[0]]]);
});

test("a book the seller already has starts unchecked and can still be checked", async () => {
  const { user } = await openList({}, [{ ...BOOKS[0], owned: true }, BOOKS[1]]);
  expect(screen.getByRole("checkbox", { name: "Save book 1" })).not.toBeChecked();
  expect(screen.getAllByText("You already have this book")).toHaveLength(1);
  expect(screen.getByRole("button", { name: "Save 1 book as a draft" })).toBeEnabled();
  await user.click(screen.getByRole("checkbox", { name: "Save book 1" }));
  expect(screen.getByRole("button", { name: "Save 2 books as drafts" })).toBeEnabled();
});

test("more than 40 books, or none, can't be saved", async () => {
  const forty = Array.from({ length: 40 }, (_, i) => ({ title: `Book ${i}`, author: "", language: "EN" }));
  const { user } = await openList({}, forty);
  await press(user, "Add a missing book");
  expect(screen.getByText(/At most 40 books/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Save 41 books as drafts" })).toBeDisabled();
  await user.click(screen.getByRole("checkbox", { name: "Save book 1" }));
  expect(screen.getByRole("button", { name: "Save 40 books as drafts" })).toBeEnabled();
});

test("when saving fails the list stays, with the server's message", async () => {
  const { user } = await openList({ [SAVE]: [400, { detail: "You can have at most 200 drafts." }] });
  await press(user, "Save 2 books as drafts");
  expect(await screen.findByRole("alert")).toHaveTextContent("You can have at most 200 drafts.");
  expect(screen.getByLabelText("Title of book 1")).toHaveValue("The Hobbit");
  expect(screen.getByRole("button", { name: "Save 2 books as drafts" })).toBeEnabled();
});

const REPLACING = [
  ["turning the photo", (user) => press(user, "Turn right")],
  ["reading it again", (user) => press(user, "Read the shelf")],
  ["another photo", (user) => choose(user, photo("other.jpg"))],
];

test.each(REPLACING)("%s asks before a changed list is replaced", async (_, replace) => {
  const { user, requests } = await openList();
  await user.type(screen.getByLabelText("Title of book 1"), "!");
  await replace(user);
  expect(screen.getByRole("heading", { name: "Replace the list?" })).toBeInTheDocument();
  await press(user, "Keep the list");
  expect(screen.getByLabelText("Title of book 1")).toHaveValue("The Hobbit!");
  expect(sent(requests, READ)).toHaveLength(1);

  await replace(user);
  await press(user, "Replace");
  await waitFor(() => expect(screen.queryByDisplayValue("The Hobbit!")).not.toBeInTheDocument());
});

test.each(REPLACING)("%s doesn't ask when nothing was changed", async (_, replace) => {
  const { user } = await openList();
  await replace(user);
  expect(screen.queryByRole("heading", { name: "Replace the list?" })).not.toBeInTheDocument();
});
