// ESLint (flat config): npm run lint
import js from "@eslint/js";
import prettier from "eslint-config-prettier";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";

export default [
  { ignores: ["dist", "node_modules"] },
  js.configs.recommended,
  reactHooks.configs.flat.recommended,
  {
    files: ["**/*.{js,jsx}"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    rules: {
      // JSX components count as "used" for no-unused-vars (no eslint-plugin-react needed)
      "no-unused-vars": ["error", { varsIgnorePattern: "^[A-Z_]", argsIgnorePattern: "^_" }],
      // Our pages load data in effects and reset their loading/error state first when the URL changes
      // (the data-fetching pattern from the React docs). This newer, stricter rule flags exactly that.
      "react-hooks/set-state-in-effect": "off",
    },
  },
  {
    files: ["vite.config.js", "eslint.config.js", "scripts/**/*.mjs"],
    languageOptions: { globals: globals.node },
  },
  prettier, // last: turns off style rules that Prettier handles
];
