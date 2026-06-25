import { useEffect, useRef, useState } from "react";
import { FileTextIcon, CloseIcon, CopyIcon, CheckIcon } from "./Icons";

export default function FhirModal({ data, onClose }) {
  const [copied, setCopied] = useState(false);
  const modalRef = useRef(null);
  const json = JSON.stringify(data, null, 2);

  // Accesibilidad: Escape cierra; foco atrapado dentro del modal; se restaura al cerrar.
  useEffect(() => {
    const prevFocus = document.activeElement;
    const node = modalRef.current;
    node?.focus();
    const onKey = (e) => {
      if (e.key === "Escape") {
        onClose();
        return;
      }
      if (e.key === "Tab" && node) {
        const focusables = node.querySelectorAll(
          'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      if (prevFocus && prevFocus.focus) prevFocus.focus(); // restaura el foco al disparador
    };
  }, [onClose]);

  const copyJson = async () => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(json);
        setCopied(true);
        setTimeout(() => setCopied(false), 1200);
      }
    } catch {
      /* no-op */
    }
  };

  return (
    <div className="modal-bg" onClick={onClose}>
      <div
        className="modal"
        ref={modalRef}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="fhir-modal-title"
      >
        <div className="modal-head">
          <span className="modal-title" id="fhir-modal-title">
            <span className="ico"><FileTextIcon size={18} /></span>
            FHIR Provenance R4
          </span>
          <div className="modal-actions">
            <button className={"icon-btn" + (copied ? " done" : "")} onClick={copyJson} title="Copiar JSON" aria-label="Copiar JSON">
              {copied ? <CheckIcon size={17} /> : <CopyIcon size={17} />}
            </button>
            <button className="icon-btn" onClick={onClose} title="Cerrar" aria-label="Cerrar">
              <CloseIcon size={18} />
            </button>
          </div>
        </div>
        <pre className="json">{json}</pre>
      </div>
    </div>
  );
}
