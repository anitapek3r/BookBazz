// Runs before every test file: what a real browser has and jsdom (the pretend browser of the tests) doesn't.
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

window.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} }); // = reduced motion
window.scrollTo = () => {};
Element.prototype.scrollIntoView = () => {};
HTMLCanvasElement.prototype.getContext = () => new Proxy({}, { get: () => () => {} }); // drawing does nothing
window.ResizeObserver = class {
  observe() {}
  disconnect() {}
};
HTMLDialogElement.prototype.showModal ??= function () {
  this.open = true;
};
HTMLDialogElement.prototype.close ??= function () {
  this.open = false;
};
URL.createObjectURL = () => "blob:photo";
URL.revokeObjectURL = () => {};

// Only decoration, or heavy (the background tool loads an AI model): not what these tests are about.
vi.mock("../src/components/LivingGradient", () => ({ default: () => null }));
vi.mock("../src/components/Bookshelf", () => ({ default: () => null }));
vi.mock("../src/background", () => ({ getReady: () => Promise.resolve() }));

beforeEach(() => localStorage.clear());
afterEach(cleanup);
