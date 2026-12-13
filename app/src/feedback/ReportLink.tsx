import { type Sheet, useApp } from "../state/store";

type Props = Omit<Extract<Sheet, { kind: "feedback" }>, "kind" | "back"> & { label?: string; className?: string };

/** "Report a problem": a quiet text action that opens the form, which returns here when closed. */
export function ReportLink({ label = "Report a problem", className = "link report", ...feedback }: Props) {
  return (
    <button
      type="button"
      className={className}
      // in a place search's list a press would blur the field and close the list before the click lands
      onMouseDown={(e) => e.preventDefault()}
      onClick={() => {
        const back = useApp.getState().sheet ?? undefined;
        useApp.getState().openSheet({ kind: "feedback", ...feedback, back });
      }}
    >
      {label}
    </button>
  );
}
