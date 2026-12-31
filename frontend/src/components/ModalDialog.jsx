import React, { useEffect, useId, useRef } from "react";
import { X } from "lucide-react";

/**
 * Accessible native <dialog> modal following Modern Web Guidance:
 * - Opened via showModal() so browser provides inert background, focus trap, Esc, and focus return.
 * - Uses closedby="any" with pointerdown/pointerup outside-click fallback where unsupported.
 * - Resets returnValue on close and omits redundant role="dialog" / aria-modal.
 */
export function ModalDialog({ open, onClose, title, subtitle, maxWidthClass = "max-w-2xl", children }) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const pressedOutsideRef = useRef(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return undefined;

    const handleClose = () => {
      dialog.returnValue = "";
      onClose?.();
    };

    const isOutside = (e) => {
      const rect = dialog.getBoundingClientRect();
      return (
        e.clientX < rect.left ||
        e.clientX > rect.right ||
        e.clientY < rect.top ||
        e.clientY > rect.bottom
      );
    };

    const handlePointerDown = (e) => {
      if (!("closedBy" in HTMLDialogElement.prototype)) {
        pressedOutsideRef.current = isOutside(e);
      }
    };

    const handlePointerUp = (e) => {
      if (!("closedBy" in HTMLDialogElement.prototype)) {
        if (pressedOutsideRef.current && isOutside(e)) {
          dialog.close();
        }
        pressedOutsideRef.current = false;
      }
    };

    dialog.addEventListener("close", handleClose);
    dialog.addEventListener("pointerdown", handlePointerDown);
    dialog.addEventListener("pointerup", handlePointerUp);
    return () => {
      dialog.removeEventListener("close", handleClose);
      dialog.removeEventListener("pointerdown", handlePointerDown);
      dialog.removeEventListener("pointerup", handlePointerUp);
    };
  }, [onClose]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      closedby="any"
      className={`w-full ${maxWidthClass} bg-transparent`}
    >
      {open ? (
        <div className="flex max-h-[88vh] flex-col overflow-hidden rounded-card border border-line bg-surface shadow-popover">
          <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
            <div className="min-w-0">
              <h1 id={titleId} className="text-lg font-semibold text-ink">
                {title}
              </h1>
              {subtitle ? (
                <p className="mt-0.5 text-sm text-muted">{subtitle}</p>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              aria-label="Close dialog"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-control text-muted hover:bg-surface-subtle hover:text-ink"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <div className="overflow-y-auto px-6 py-5">{children}</div>
        </div>
      ) : null}
    </dialog>
  );
}
