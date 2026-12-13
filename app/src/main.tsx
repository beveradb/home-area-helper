import "@fontsource-variable/nunito";
import "./styles.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { startAnalytics } from "./analytics";
import { REGIONS } from "./config";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// counts visits on homearea.info only, no cookies (analytics.ts)
const regionPaths = new Set(Object.values(REGIONS).map((r) => r.path));
startAnalytics((p) => regionPaths.has(p));

if (import.meta.env.DEV) {
  // dev-only handle for debugging in the browser console
  void import("./state/store").then(({ useApp }) => Object.assign(window, { __hah: useApp }));
}
