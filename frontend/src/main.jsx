import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
// Fonts are bundled with the app (no Google Fonts request). Rubik covers Latin, Hebrew and Cyrillic.
import "@fontsource/lilita-one/400.css";
import "@fontsource/rubik/400.css";
import "@fontsource/rubik/500.css";
import "@fontsource/rubik/700.css";
// Global styles must load before any page's CSS so page styles can override them.
import "./styles/global.css";
import App from "./App";
import { AuthProvider } from "./auth/AuthContext";
import { I18nProvider, useT } from "./i18n";
import ServerWaking from "./components/ServerWaking";
import { RealtimeProvider } from "./realtime/RealtimeContext";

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
