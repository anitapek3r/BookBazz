import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Content Security Policy: what the built site may load and talk to. A script that someone manages to slip into a
 * page doesn't run, and can't send anything to another server. Written into index.html at build time, because the
 * API's address is only known then (the other security headers are in render.yaml).
 */
function contentSecurityPolicy(env) {
  const api = new URL(env.VITE_API_URL || "http://127.0.0.1:8000").origin;
  const socket = new URL(env.VITE_WS_URL || api.replace(/^http/, "ws")).origin;
  const rules = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self' 'unsafe-inline'", // the barcode scanner sets styles itself
    "font-src": "'self' data:",
    // photos: Cloudinary (or the API's own /media/); covers: Open Library, which forwards to archive.org
    "img-src": `'self' data: blob: ${api} https://res.cloudinary.com https://covers.openlibrary.org https://archive.org https://*.archive.org https://books.google.com`,
    "media-src": "'self' blob:",
    "connect-src": `'self' ${api} ${socket}`,
    "object-src": "'none'",
    "base-uri": "'none'",
    "form-action": "'self'",
  };
  const content = Object.entries(rules)
    .map(([name, value]) => `${name} ${value}`)
    .join("; ");
  return {
    name: "content-security-policy",
    apply: "build",
    transformIndexHtml: () => [
      { tag: "meta", attrs: { "http-equiv": "Content-Security-Policy", content }, injectTo: "head-prepend" },
    ],
  };
}

export default defineConfig(({ mode }) => ({
  plugins: [react(), contentSecurityPolicy(loadEnv(mode, process.cwd(), "VITE_"))],
  server: { port: 5173 },
}));
