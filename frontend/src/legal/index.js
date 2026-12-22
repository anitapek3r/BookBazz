/**
 * The privacy policy and the terms of use, each in both languages. They describe what the code really does: when
 * what we store or send to other companies changes, change the text in the same commit.
 *
 * Format: sections of { title, text: [paragraphs], list: [items] }; an item is a text or [name, text].
 * Links inside a text: [label](/page).
 */
export { default as privacy } from "./privacy";
export { default as terms } from "./terms";

// The date of the texts. After a change that matters, set a new date here and in backend/config/settings.py
// (TERMS_VERSION): everyone is then asked to accept them again.
export const TERMS_VERSION = "2026-12-22";

// Where readers can write to us. Set VITE_CONTACT_EMAIL when the site is built; needed before the site opens.
export const CONTACT_EMAIL = import.meta.env.VITE_CONTACT_EMAIL || "";
