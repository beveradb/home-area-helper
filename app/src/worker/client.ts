import { wrap, type Remote } from "comlink";
import type { EngineApi } from "./engine.worker";

let remote: Remote<EngineApi> | null = null;

export function engineWorker(): Remote<EngineApi> {
  if (!remote) {
    const w = new Worker(new URL("./engine.worker.ts", import.meta.url), { type: "module", name: "homearea-engine" });
    remote = wrap<EngineApi>(w);
  }
  return remote;
}
