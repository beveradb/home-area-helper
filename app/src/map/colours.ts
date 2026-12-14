/**
 * The map's colours, apart from the map itself (style.ts), so the sheets that show a key
 * (WhySheet) don't pull the map's libraries into the main bundle.
 */

export const INK = "#2A2233";
/** The one action colour: buttons, and the answer on the map (both are things you can tap). */
export const ACTION = "#4338F0";
/** "Ruled out by your neighbourhood choices": a quiet plum-grey, never louder than the answer. */
export const RULED_OUT = "#8A7F8E";
/**
 * Each way of travelling's reach in "Why these areas?": muted and told apart by lightness as
 * well as hue, none near the indigo answer or the ruled-out grey.
 */
export const MODE_COLOURS: Record<string, string> = {
  drive: "#B5470B",
  transit: "#155E54",
  train: "#0F6E8C",
  bus: "#946200",
  coach: "#6B4226",
  cycle: "#B03A7A",
  walk: "#3F7D20",
};

/** Decile 1 (most deprived) .. 10 (least deprived): rust through pale to deep teal. */
export const DECILE_COLOURS = ["#8C2D04", "#B5470B", "#D66E2C", "#E9A06A", "#F2CFA8", "#CFE3DC", "#93C6B7", "#5BA394", "#2F7F72", "#155E54"];

/** Choropleth id for walkability (the rest are deprivation indicator ids). */
export const WALK_SHADE = "walkability";

/** Walkability bands 10..90: pale through deep blue. */
export const WALK_COLOURS = ["#EEF2F7", "#DCE6F1", "#C2D5EA", "#A3C1E0", "#7FA8D3", "#5A8EC5", "#3C74B3", "#255C9C", "#14437C"];
