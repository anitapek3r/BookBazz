// Photo of a shelf (pages/ShelfReader.jsx, docs/spiral/turn-1.md).
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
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

function open() {
  render(
    <I18nProvider>
      <MemoryRouter>
        <ShelfReader />
      </MemoryRouter>
    </I18nProvider>,
  );
  return userEvent.setup();
}

const choose = (user, file = photo()) => user.upload(screen.getByLabelText(/Choose a photo|Try another photo/), file);
const press = (user, name) => user.click(screen.getByRole("button", { name }));
const sentPhotos = (requests) => sent(requests, READ).map((r) => r.data.get("image").name);

test("the books that were read are listed, and the page says nothing was saved", async () => {
  const requests = fakeServer({ [READ]: [200, { books: BOOKS }] });
  const user = open();
  await choose(user);
  await press(user, "Read the shelf");

  expect(await screen.findByRole("heading", { name: "2 books found" })).toHaveFocus();
  const [first, second] = within(screen.getByRole("list")).getAllByRole("listitem");
  expect(first).toHaveTextContent("The HobbitJ.R.R. Tolkien · English");
  expect(second).toHaveTextContent("אניגמהAuthor not read · Hebrew");
  expect(screen.getByText(/Nothing was added to your library yet/)).toBeInTheDocument();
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
  await screen.findByText("The Hobbit");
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
  await screen.findByText("The Hobbit");
  await choose(user, photo("dark.jpg"));
  await press(user, "Read the shelf");

  await screen.findByRole("alert");
  expect(screen.queryByText("The Hobbit")).not.toBeInTheDocument();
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
  await screen.findByText("The Hobbit");
  await press(user, "Turn left");
  expect(screen.queryByText("The Hobbit")).not.toBeInTheDocument(); // that list was for the photo as it was
  await press(user, "Read the shelf");
  await screen.findByText("The Hobbit");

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
  await screen.findByText("The Hobbit");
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
  expect(await screen.findByText("The Hobbit")).toBeInTheDocument();
});

test("a photo of 1200 pixels on its longer side gets no warning", async () => {
  fakeServer({});
  const user = open();
  await choose(user);
  loaded(800, 1200);
  expect(screen.queryByText(/This photo is small/)).not.toBeInTheDocument();
});
