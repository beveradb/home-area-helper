/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

// Every release gets its own asset addresses, so a file cached wrongly under one release's
// address (see docs/OPERATIONS.md, "Asset caching") can never outlive that release.
const rel = (JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf8")) as { version: string }).version;
const named = (ext: string) => `assets/[name]-${rel}-[hash]${ext}`;

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // the release, for "Report a problem" (it says which version the person was using)
  define: { __APP_VERSION__: JSON.stringify(rel) },
  build: {
    target: "es2022",
    sourcemap: true,
    chunkSizeWarningLimit: 1500,
    rollupOptions: { output: { entryFileNames: named(".js"), chunkFileNames: named(".js"), assetFileNames: named("[extname]") } },
  },
  worker: { format: "es", rollupOptions: { output: { entryFileNames: named(".js"), chunkFileNames: named(".js"), assetFileNames: named("[extname]") } } },
  server: { port: 5173 },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    setupFiles: ["src/test/setup.ts"],
  },
});
