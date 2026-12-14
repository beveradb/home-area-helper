import type { PortalId } from "@homearea/engine";

/** The property sites an area can be handed to, as each names itself. */
export const PORTAL_NAMES: Record<PortalId, string> = { zoopla: "Zoopla", rightmove: "Rightmove", onthemarket: "OnTheMarket", funda: "Funda", finn: "FINN", immoweb: "Immoweb", fotocasa: "Fotocasa", athome: "athome.lu", boligsiden: "Boligsiden", immoscout: "ImmoScout24", bienici: "Bien'ici", imovirtual: "Imovirtual", otodom: "Otodom", idealista: "idealista" };

/** "Zoopla, Rightmove and OnTheMarket", "Funda" */
export const andList = (xs: string[]): string => (xs.length < 2 ? (xs[0] ?? "") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

/** The names of the portals a manifest lists (ids without a name are left out). */
export const portalNames = (ids: string[]): string[] => ids.map((p) => PORTAL_NAMES[p as PortalId]).filter(Boolean);
