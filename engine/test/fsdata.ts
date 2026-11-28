import { readFile } from "node:fs/promises";
import { join } from "node:path";
import type { DataSource } from "../src/data";

/** Reads region files from a directory (tests, benchmarks). */
export class FsDataSource implements DataSource {
  bytesRead = 0;
  constructor(readonly root: string) {}
  async getBytes(path: string): Promise<Uint8Array | null> {
    try {
      const b = new Uint8Array(await readFile(join(this.root, path)));
      this.bytesRead += b.byteLength;
      return b;
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code === "ENOENT") return null;
      throw e;
    }
  }
}

export const FIXTURE = new URL("./fixtures/tiny", import.meta.url).pathname;
