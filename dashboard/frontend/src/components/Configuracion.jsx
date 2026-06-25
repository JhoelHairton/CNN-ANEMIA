import { SettingsIcon, DropIcon } from "./Icons";

/** Configuración / Acerca de: información del sistema, modelo y proyecto (solo lectura). */
export default function Configuracion({ version }) {
  return (
    <div className="section">
      <div className="section-head">
        <h2><SettingsIcon size={20} /> Configuración</h2>
      </div>

      <div className="summary-grid">
        <div className="card">
          <div className="card-head"><span className="card-title">Sistema</span></div>
          <div className="card-body">
            <dl className="cfg-dl">
              <div><dt>Backend</dt><dd>{version ? `Operativo · v${version.version}` : "—"}</dd></div>
              <div><dt>Proyecto</dt><dd>{version?.project || "anemia-cnn-provenance"}</dd></div>
              <div><dt>Ruta de implementación</dt><dd>{version?.ruta || "B"}</dd></div>
            </dl>
          </div>
        </div>

        <div className="card">
          <div className="card-head"><span className="card-title">Modelo y seguridad</span></div>
          <div className="card-body">
            <dl className="cfg-dl">
              <div><dt>Modelo</dt><dd className="mono">mobilenet_v3_small_rgb_fp16</dd></div>
              <div><dt>Firma</dt><dd>ECDSA P-256 (Android Keystore)</dd></div>
              <div><dt>Cadena</dt><dd>append-only, tamper-evident</dd></div>
              <div><dt>Interoperabilidad</dt><dd>FHIR Provenance R4</dd></div>
            </dl>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: 18 }}>
        <div className="card-body cfg-about">
          <span className="brand-mark"><DropIcon size={22} /></span>
          <div>
            <div className="cfg-title">Anemia Conjuntival — clasificación + provenance</div>
            <p className="muted">
              Clasificación binaria no invasiva de anemia infantil a partir de una foto de la conjuntiva,
              con una CNN ligera y explicable en el dispositivo + procedencia criptográfica. Prototipo
              académico — Tesis, Universidad Peruana Unión (UPeU).
            </p>
            <p className="muted" style={{ fontSize: 12 }}>
              Estimación asistida por IA (prototipo académico). No constituye diagnóstico médico.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
