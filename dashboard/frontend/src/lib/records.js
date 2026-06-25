import { api } from "../api";

/** Trae las cadenas de todos los dispositivos y las aplana en registros + resumen por dispositivo. */
export async function fetchAllRecords(devices) {
  const chains = await Promise.all(devices.map((d) => api.chain(d.device_id).catch(() => null)));
  const records = [];
  const perDevice = [];
  chains.forEach((c, i) => {
    const dev = devices[i];
    if (!c) {
      perDevice.push({ device: dev.device_id, total: 0, anemia: 0, normal: 0, n_blocks: 0, enrolled_at: dev.enrolled_at });
      return;
    }
    let a = 0;
    let n = 0;
    c.blocks.forEach((b) => {
      const anemia = b.record.prediction === "anemia";
      if (anemia) a++; else n++;
      records.push({
        device: c.device_id,
        index: b.index,
        prediction: b.record.prediction,
        probability: b.record.probability,
        timestamp: b.record.timestamp,
        blockHash: b.block_hash,
        caseCode: b.case_code || null,
        dni: b.dni || null,
        patientName: b.patient_name || null,
      });
    });
    perDevice.push({ device: dev.device_id, total: a + n, anemia: a, normal: n, n_blocks: c.blocks.length, enrolled_at: dev.enrolled_at });
  });
  records.sort((x, y) => (y.timestamp || "").localeCompare(x.timestamp || ""));
  return { records, perDevice };
}

// --- Minimización de PII (Ley 29733) -------------------------------------
// Por defecto la UI muestra/exporta la PII de menores ENMASCARADA (DNI parcial e
// iniciales del nombre). El dato completo solo debería revelarse bajo un permiso
// explícito (rol + justificación + auditoría) que aún no existe en el backend; ver
// needs_followup. Mientras tanto se enmascara siempre (anónimo por defecto).

/** Enmascara un DNI dejando solo los últimos 4 dígitos: 12345678 -> ****5678. */
export function maskDni(dni) {
  const s = String(dni ?? "").trim();
  if (!s) return "";
  if (s.length <= 4) return "*".repeat(s.length);
  return "*".repeat(s.length - 4) + s.slice(-4);
}

/** Enmascara un nombre dejando solo las iniciales: "Ana María Pérez" -> "A. M. P.". */
export function maskName(name) {
  const s = String(name ?? "").trim();
  if (!s) return "";
  return s
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => `${w[0].toUpperCase()}.`)
    .join(" ");
}

/**
 * Etiqueta de paciente lista para mostrar, SIEMPRE enmascarada.
 * Devuelve iniciales del nombre, o DNI parcial, o null si es anónimo.
 */
export function maskedPatientLabel(record) {
  if (record.patientName) return maskName(record.patientName);
  if (record.dni) return maskDni(record.dni);
  return null;
}

/** Descarga un texto como archivo (Blob) en el navegador. */
export function downloadBlob(filename, text, type) {
  const blob = new Blob([text], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/**
 * Serializa registros a CSV (comillas escapadas). La PII de menores se exporta
 * ENMASCARADA por defecto (DNI parcial e iniciales) para cumplir la minimización
 * de datos de la Ley 29733. Las columnas conservan su nombre para no romper
 * consumidores existentes.
 */
export function recordsToCsv(records) {
  const header = ["timestamp", "prediction", "probability", "case_code", "dni", "patient_name", "device_id", "block_index", "block_hash"];
  const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = [header.join(",")];
  records.forEach((r) =>
    lines.push([r.timestamp, r.prediction, r.probability, r.caseCode, maskDni(r.dni), maskName(r.patientName), r.device, r.index, r.blockHash].map(esc).join(","))
  );
  return lines.join("\n");
}
