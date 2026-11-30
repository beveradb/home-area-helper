import "@fontsource-variable/nunito";
import "./styles.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

if (import.meta.env.DEV) {
  // dev-only handle for debugging in the browser console
  void import("./state/store").then(({ useApp }) => Object.assign(window, { __hah: useApp }));
}
