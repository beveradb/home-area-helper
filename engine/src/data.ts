import { LRU } from "./lru";

/** Where the engine gets region data from: HTTP in the browser, the filesystem in tests. */

export interface DataSource {
  /** Bytes at a path relative to the region version root, or null if it doesn't exist. */
  getBytes(path: string): Promise<Uint8Array | null>;
}

export async function getJSON<T>(ds: DataSource, path: string): Promise<T> {
  const b = await ds.getBytes(path);
  if (!b) throw new Error(`missing ${path}`);
  return JSON.parse(new TextDecoder().decode(b)) as T;
}

/**
 * Fetches files under `baseUrl`, de-duplicating concurrent requests and keeping results in
 * memory (tiles are immutable per data version). Objects are served with Content-Encoding,
 * so the browser decompresses them.
 */
export class HttpDataSource implements DataSource {
  // Bounded: searches keep the tiles they use; this only de-duplicates and serves recent repeats
  // (the browser HTTP cache holds the rest). ~300 tiles is well under 200 MB even for drive tiles.
  private cache = new LRU<string, Promise<Uint8Array | null>>(300);
  constructor(
    readonly baseUrl: string,
    private readonly fetchFn: typeof fetch = (...a) => fetch(...a),
  ) {}

  getBytes(path: string): Promise<Uint8Array | null> {
    let p = this.cache.get(path);
    if (!p) {
      p = this.fetchFn(`${this.baseUrl.replace(/\/$/, "")}/${path}`).then(async (r) => {
        if (r.status === 404) return null;
        if (!r.ok) throw new Error(`HTTP ${r.status} for ${path}`);
        return new Uint8Array(await r.arrayBuffer());
      });
      p.catch(() => this.cache.delete(path)); // let a failed request be retried
      this.cache.set(path, p);
    }
    return p;
  }
}

/** In-memory source, handy in tests. */
export class MapDataSource implements DataSource {
  constructor(readonly files: Map<string, Uint8Array>) {}
  async getBytes(path: string): Promise<Uint8Array | null> {
    return this.files.get(path) ?? null;
  }
}
