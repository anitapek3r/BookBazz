import { lazy, Suspense } from "react";

// The film is loaded only when it is opened. If it can't be (no network), the page goes on without it.
const IntroDialog = lazy(() => import("./IntroDialog").catch(() => ({ default: () => null })));

export default function IntroPopup({ onClose }) {
  return (
    <Suspense fallback={null}>
      <IntroDialog onClose={onClose} />
    </Suspense>
  );
}
