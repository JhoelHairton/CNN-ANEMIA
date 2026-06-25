import { useState } from "react";
import { api, setToken } from "../api";
import { DropIcon, ShieldCheckIcon, FileTextIcon } from "./Icons";

const FEATURES = [
  ["Clasificación no invasiva", "Foto de la conjuntiva, CNN en el dispositivo"],
  ["Procedencia firmada", "Cada resultado firmado · ECDSA P-256"],
  ["Interoperable", "Exportación HL7 FHIR R4"],
];

export default function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.login(username.trim(), password);
      setToken(res.access_token);
      onLogin({ username: res.username, full_name: res.full_name, role: res.role });
    } catch (err) {
      setError(err.message === "invalid_credentials" ? "Usuario o contraseña incorrectos." : err.message);
    } finally {
      setBusy(false);
    }
  };

  const featIcons = [<DropIcon size={18} />, <ShieldCheckIcon size={18} />, <FileTextIcon size={18} />];

  return (
    <div className="login-bg">
      <div className="login-split">
        {/* Panel de marca */}
        <div className="login-brand-panel">
          <div className="login-brand-head">
            <span className="brand-mark"><DropIcon size={22} /></span>
            <div>
              <p className="lbp-title">Anemia · Clasificación</p>
              <p className="lbp-sub">Prototipo académico de vigilancia</p>
            </div>
          </div>
          <h2 className="lbp-hero">Clasificación binaria de anemia infantil, con evidencia auditable.</h2>
          <p className="lbp-text">
            Prototipo académico para postas rurales del Perú. Resultados explicables y firmados de
            extremo a extremo.
          </p>
          <div className="lbp-feats">
            {FEATURES.map(([t, d], i) => (
              <div className="lbp-feat" key={t}>
                <span className="lbp-feat-ico">{featIcons[i]}</span>
                <div>
                  <p className="lbp-feat-t">{t}</p>
                  <p className="lbp-feat-d">{d}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Formulario */}
        <form className="login-form-panel" onSubmit={submit}>
          <div className="login-form-brand">
            <span className="brand-mark"><DropIcon size={22} /></span>
            <div>
              <p className="lbp-title" style={{ color: "var(--ink)" }}>Anemia · Clasificación</p>
              <p className="lbp-sub" style={{ color: "var(--muted)" }}>Prototipo académico de vigilancia</p>
            </div>
          </div>
          <h1 className="login-h1">Iniciar sesión</h1>
          <p className="login-p">Ingresa con tu cuenta institucional</p>

          {error && <div className="alert alert-error" style={{ margin: "0 0 14px" }}><span>{error}</span></div>}

          <label className="field">
            <span>Usuario</span>
            <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus autoComplete="username" />
          </label>
          <label className="field" style={{ marginTop: 14 }}>
            <span>Contraseña</span>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
          </label>

          <button className="btn btn-primary login-btn" style={{ marginTop: 18 }} disabled={busy || !username || !password}>
            {busy ? "Ingresando…" : "Ingresar"}
          </button>
          <p className="login-hint">Acceso por defecto: <code>admin</code> / <code>admin123</code></p>
          <p className="login-disclaimer">
            Prototipo académico · no es un dispositivo médico ni sustituye un diagnóstico profesional.
          </p>
        </form>
      </div>
    </div>
  );
}
