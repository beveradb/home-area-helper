/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

// Every release gets its own asset addresses, so a file cached wrongly under one release's
// address (see docs/OPERATIONS.md, "Asset caching") can never outlive that release.
const rel = (JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf8")) as { version: string }).version;
const named = (ext: string) => `assets/[name]-${rel}-[hash]${ext}`;

export default defineConfig(({ isSsrBuild }) => ({
  plugins: [react(), tailwindcss()],
  // the release, for "Report a problem" (it says which version the person was using)
  define: { __APP_VERSION__: JSON.stringify(rel) },
  build: isSsrBuild
    ? // the regions' pages, made for Node and run once by scripts/prerender.mjs (src/seo/page.tsx);
      // its pictures keep the addresses the app's build gave them, so a page points at real files
      { target: "node22", outDir: "dist-ssr", emptyOutDir: true, copyPublicDir: false, rollupOptions: { input: "src/seo/page.tsx", output: { entryFileNames: "[name].js", assetFileNames: named("[extname]") } } }
    : {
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
}));
