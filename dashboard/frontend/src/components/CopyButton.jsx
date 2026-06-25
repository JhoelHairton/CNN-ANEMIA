import { useState } from "react";
import { CopyIcon, CheckIcon } from "./Icons";

/** Botón de copiar al portapapeles con feedback efímero (✓). Degrada sin error si no hay clipboard API. */
export default function CopyButton({ text, label = "Copiar", className = "copybtn", size = 14 }) {
  const [done, setDone] = useState(false);
  const onCopy = async () => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        setDone(true);
        setTimeout(() => setDone(false), 1200);
      }
    } catch {
      /* portapapeles no disponible: no-op */
    }
  };
  return (
    <button
      type="button"
      className={className + (done ? " done" : "")}
      onClick={onCopy}
      title={done ? "Copiado" : label}
      aria-label={label}
    >
      {done ? <CheckIcon size={size} /> : <CopyIcon size={size} />}
    </button>
  );
}
