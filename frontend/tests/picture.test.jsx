// My profile picture (components/PictureEditor.jsx) and how other readers see it.
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { tokens } from "../src/api/client";
import { AuthProvider, useAuth } from "../src/auth/AuthContext";
import PictureEditor from "../src/components/PictureEditor";
import ProfilePicture from "../src/components/ProfilePicture";
import * as crops from "../src/lib/cropPicture";
import { fakeServer, sent } from "./server";

const NOA = { id: 1, display_name: "Noa", gender: "F", picture: null };
const MINE = { ...NOA, picture: "/media/profiles/a.jpg" };
const PICTURE = "/auth/me/picture/";
const PHOTO = { width: 400, height: 200 };

beforeEach(() => {
  tokens.save({ access: "a", refresh: "r" });
  URL.createObjectURL = () => "blob:chosen";
  URL.revokeObjectURL = () => {};
});

function Page() {
  return useAuth().user && <PictureEditor />;
}

async function open(me, answers = {}) {
  const requests = fakeServer({ "GET /auth/me/": [200, me], ...answers });
  render(
    <AuthProvider>
      <Page />
    </AuthProvider>,
  );
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: /profile picture/ }));
  return { requests, user };
}

const chosen = () => document.querySelector(".picture-stage img");
async function choose(user) {
  await user.upload(
    screen.getByLabelText("Choose a photo", { selector: "input" }),
    new File(["x"], "me.jpg", { type: "image/jpeg" }),
  );
  Object.defineProperties(chosen(), { naturalWidth: { value: PHOTO.width }, naturalHeight: { value: PHOTO.height } });
  fireEvent.load(chosen());
}

test("choose a photo, move and zoom it, save: the part in the circle is sent", async () => {
  const file = new File(["cut"], "picture.jpg", { type: "image/jpeg" });
  const cut = vi.spyOn(crops, "cutPicture").mockResolvedValue(file);
  const { requests, user } = await open(NOA, { [`PUT ${PICTURE}`]: [200, MINE] });
  await choose(user);
  fireEvent.change(screen.getByLabelText("Zoom"), { target: { value: "2" } });
  screen.getByRole("group").focus();
  await user.keyboard("{ArrowRight}");
  await user.click(screen.getByRole("button", { name: "Save picture" }));

  await waitFor(() => expect(screen.queryByRole("button", { name: "Save picture" })).not.toBeInTheDocument());
  expect(cut.mock.calls[0][1]).toEqual({ x: 205, y: 100, zoom: 2 }); // a step is a 20th of the 100 pixels shown
  expect(sent(requests, `PUT ${PICTURE}`)[0].data.get("image")).toBe(file);
  expect(screen.getByRole("button", { name: "Change your profile picture" }).querySelector("img").src).toMatch(
    /\/media\/profiles\/a\.jpg$/,
  );
});

test("removing it brings the mascot back", async () => {
  const { requests, user } = await open(MINE, { [`DELETE ${PICTURE}`]: [200, NOA] });
  await user.click(screen.getByRole("button", { name: "Remove picture" }));
  expect(await screen.findByRole("button", { name: "Add a profile picture" })).toBeInTheDocument();
  expect(sent(requests, `DELETE ${PICTURE}`)).toHaveLength(1);
});

test("without a picture there is nothing to remove", async () => {
  await open(NOA);
  expect(screen.queryByRole("button", { name: "Remove picture" })).not.toBeInTheDocument();
});

test("a file the browser can't show is refused before sending", async () => {
  const { user } = await open(NOA);
  await user.upload(
    screen.getByLabelText("Choose a photo", { selector: "input" }),
    new File(["x"], "me.jpg", { type: "image/jpeg" }),
  );
  fireEvent.error(chosen());
  expect(screen.getByRole("alert")).toHaveTextContent("This file isn't a photo we can use.");
  expect(screen.queryByRole("button", { name: "Save picture" })).not.toBeInTheDocument();
});

test("when saving fails the window stays open with the reason", async () => {
  vi.spyOn(crops, "cutPicture").mockResolvedValue(new File(["cut"], "p.jpg"));
  const { user } = await open(NOA, { [`PUT ${PICTURE}`]: [400, { detail: "Not a photo." }] });
  await choose(user);
  await user.click(screen.getByRole("button", { name: "Save picture" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Not a photo.");
  expect(screen.getByRole("button", { name: "Save picture" })).toBeEnabled();
});

test("the circle never leaves the photo", () => {
  const start = crops.startCrop(PHOTO);
  expect(start).toEqual({ x: 200, y: 100, zoom: 1 });
  expect(crops.moveCrop(PHOTO, start, { x: -50, y: 500 })).toEqual({ x: 100, y: 100, zoom: 1 });
  const corner = crops.moveCrop(PHOTO, start, { x: 1000, y: 1000, zoom: 2 });
  expect(corner).toEqual({ x: 350, y: 150, zoom: 2 });
  expect(crops.moveCrop(PHOTO, corner, { zoom: 1 })).toEqual({ x: 300, y: 100, zoom: 1 });
  expect(crops.photoStyle(PHOTO, corner)).toEqual({ width: "400%", left: "-300%", top: "-100%" });
});

test("a picture that doesn't load shows the mascot", () => {
  const { container } = render(<ProfilePicture src="/media/profiles/gone.jpg" />);
  const img = container.querySelector("img");
  expect(img.src).toContain("gone.jpg");
  fireEvent.error(img);
  expect(img.src).toContain("profile-pic");
});
