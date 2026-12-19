import Icon from "./Icon";
import { useEffect, useRef } from "react";
import { translate as t } from "../i18n";

/**
 * Accessible modal built on the native <dialog> element: focus is trapped, Esc closes it,
 * and the page behind is inert. Clicking the dark backdrop also closes it.
 * `required`: it can't be closed, only answered (no onClose).
 */
export default function Modal({ open, onClose, title, children, wide = false, required = false }) {
  const ref = useRef(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className={`modal ${wide ? "modal-wide" : ""}`}
      aria-labelledby="modal-title"
      // browsers close a dialog on a second Esc, whatever we say: open a required one again
      onClose={required ? () => open && ref.current?.showModal() : onClose}
      onCancel={(e) => {
        e.preventDefault();
        onClose?.();
      }}
      onClick={(e) => {
        if (e.target === ref.current) onClose?.(); // click on the backdrop
      }}
    >
      {open && (
        <div className="modal-body">
          <div className="modal-head">
            <h2 id="modal-title">{title}</h2>
            {!required && (
              <button type="button" className="btn btn-ghost btn-small" onClick={onClose} aria-label={t("Close")}>
                <Icon name="close" size={18} />
              </button>
            )}
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}
