import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  worker: { format: "es" }, // src/background/worker.js
  server: { port: 5173 },
  test: { environment: "jsdom", setupFiles: "tests/setup.js", include: ["tests/**/*.test.jsx"] }, // npm test
});
