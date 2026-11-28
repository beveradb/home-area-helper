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

import { open } from "node:fs/promises";
import type { RangeResponse, Source } from "pmtiles";

/** PMTiles Source reading byte ranges from a local file. */
export class FilePMTilesSource implements Source {
  constructor(readonly path: string) {}
  getKey(): string {
    return this.path;
  }
  async getBytes(offset: number, length: number): Promise<RangeResponse> {
    const fh = await open(this.path, "r");
    try {
      const buf = Buffer.alloc(length);
      const { bytesRead } = await fh.read(buf, 0, length, offset);
      return { data: buf.buffer.slice(buf.byteOffset, buf.byteOffset + bytesRead) };
    } finally {
      await fh.close();
    }
  }
}
