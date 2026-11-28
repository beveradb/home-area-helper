import type { PMTiles } from "pmtiles";
import type { ZoneTileSource } from "./zones";

/** Zone tiles straight from a PMTiles archive (the same archive MapLibre renders). */
export class PMTilesZoneSource implements ZoneTileSource {
  constructor(private readonly pm: PMTiles) {}
  async getTile(z: number, x: number, y: number): Promise<Uint8Array | null> {
    const r = await this.pm.getZxy(z, x, y);
    return r ? new Uint8Array(r.data) : null;
  }
}
