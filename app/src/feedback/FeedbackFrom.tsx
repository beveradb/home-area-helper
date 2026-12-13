import { useApp } from "../state/store";
import { FeedbackSheet, feedbackService } from "./FeedbackSheet";
import type { Sheet } from "../state/store";

/** The form for a `feedback` sheet: the region and the search come from the app; closing goes back. */
export function FeedbackFrom({ sheet }: { sheet: Extract<Sheet, { kind: "feedback" }> }) {
  const regionId = useApp((s) => s.regionId);
  const regionName = useApp((s) => s.regions?.find((r) => r.id === s.regionId)?.name);
  const hasSearch = useApp((s) => s.status === "done");
  const openSheet = useApp((s) => s.openSheet);
  const listings = useApp((s) => s.manifest?.listings?.url);
  // a search's own link (its places and choices), offered only once one has run; never ticked for them
  const link = hasSearch && location.hash.startsWith("#s=") ? `https://homearea.info${location.pathname}${location.hash}` : undefined;
  return (
    <FeedbackSheet
      context={{ region: regionId ?? undefined, page: sheet.page, doing: sheet.doing }}
      start={sheet.start}
      regionName={regionName}
      offer={{ ...sheet.offer, link }}
      onClose={() => openSheet(sheet.back ?? null)}
      service={feedbackService(listings)}
    />
  );
}
