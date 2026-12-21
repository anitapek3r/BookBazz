import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
// Fonts are bundled with the app (no Google Fonts request). Rubik (text) covers Latin, Hebrew and Cyrillic;
// Frank Ruhl Libre (headings) covers Latin and Hebrew, Lora adds Cyrillic headings; Lilita One is only the logo.
import "@fontsource/lilita-one/400.css";
import "@fontsource/frank-ruhl-libre/500.css";
import "@fontsource/frank-ruhl-libre/700.css";
import "@fontsource/lora/cyrillic-600.css";
import "@fontsource/rubik/400.css";
import "@fontsource/rubik/500.css";
import "@fontsource/rubik/700.css";
import "@fontsource/rubik/800.css"; /* TRADE */
// Global styles must load before any page's CSS so page styles can override them.
import "./styles/global.css";
import App from "./App";
import { AuthProvider } from "./auth/AuthContext";
import { I18nProvider, useT } from "./i18n";
import ServerWaking from "./components/ServerWaking";
import { RealtimeProvider } from "./realtime/RealtimeContext";
// Device rules (fingers, sideways phones, smallest phones): after every page's CSS so they win.
import "./styles/responsive.css";

// Switching language re-creates the pages (key = language), so every text and date is redrawn in the new one.
function LocalizedApp() {
  const { lang } = useT();
  return (
    <>
      <App key={lang} />
      <ServerWaking />
    </>
  );
}

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <I18nProvider>
      <BrowserRouter>
        <AuthProvider>
          <RealtimeProvider>
            <LocalizedApp />
          </RealtimeProvider>
        </AuthProvider>
      </BrowserRouter>
    </I18nProvider>
  </StrictMode>,
);
