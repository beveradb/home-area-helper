declare const __APP_VERSION__: string;

/** This release's version (vite.config.ts `define`), or "dev" where it isn't defined. */
export const APP_VERSION: string = typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "dev";
