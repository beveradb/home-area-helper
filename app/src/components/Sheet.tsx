import { type ReactNode, useEffect, useRef } from "react";
import { Icon } from "./Icon";

/**
 * A sheet built on the native <dialog>: a bottom sheet on phones, a panel on desktop.
 *
 * `edit` sheets change the answer, so they are not modal: there is no scrim, they dock over
 * the left column on desktop, and the map stays usable underneath (you can click it to place
 * the pin a sheet is asking about). `modal` sheets (Homes, Info) take the screen.
 */
export function Sheet({ title, onClose, children, variant = "modal", short = false }: { title: string; onClose(): void; children: ReactNode; variant?: "edit" | "modal"; short?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    // focus returns to whatever opened the sheet when it goes away
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (!d.open) {
      // jsdom has neither method
      if (variant === "modal" && typeof d.showModal === "function") d.showModal();
      else if (typeof d.show === "function") d.show();
      else d.setAttribute("open", "");
    }
    // a non-modal dialog has no Escape handling of its own
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && variant === "edit") closeRef.current();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      if (opener?.isConnected) opener.focus();
    };
  }, [variant]);

  return (
    <dialog
      ref={ref}
      className={`sheet ${variant}${short ? " short" : ""}`}
      aria-labelledby="sheet-title"
      onClose={onClose}
      onCancel={onClose}
      onClick={(e) => {
        if (variant === "modal" && e.target === ref.current) onClose(); // the backdrop
      }}
    >
      <div className="sheet-in">
        <header className="sheet-head">
          <h2 id="sheet-title">{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close" autoFocus={variant === "edit"}>
            <Icon name="close" />
          </button>
        </header>
        {children}
        <button className={variant === "edit" ? "btn primary wide" : "btn quiet wide"} onClick={onClose}>
          Done
        </button>
      </div>
    </dialog>
  );
}
