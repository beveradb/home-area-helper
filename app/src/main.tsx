import "@fontsource-variable/nunito";
import "./styles.css";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { startAnalytics } from "./analytics";
import { REGIONS } from "./config";
import { isCitiesPath } from "./data/region";

// homearea.info/alerts#<token>: an email alert's own page (alerts/AlertPage.tsx), without the map
const ALERTS_PATH = "/alerts";
const AlertPage = lazy(() => import("./alerts/AlertPage"));
const onAlertsPage = location.pathname.replace(/\/+$/, "") === ALERTS_PATH;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {onAlertsPage ? (
      <Suspense fallback={null}>
        <AlertPage />
      </Suspense>
    ) : (
      <App />
    )}
  </StrictMode>,
);

// counts visits on homearea.info only, no cookies (analytics.ts); the alert's token is in the fragment, never counted
const regionPaths = new Set(Object.values(REGIONS).map((r) => r.path));
startAnalytics((p) => regionPaths.has(p) || isCitiesPath(p) || p === ALERTS_PATH);

if (import.meta.env.DEV) {
  // dev-only handle for debugging in the browser console
  void import("./state/store").then(({ useApp }) => Object.assign(window, { __hah: useApp }));
}
