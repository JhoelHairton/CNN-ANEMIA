import { useState } from "react";
import { api } from "../api";
import { UserIcon, LogOutIcon } from "./Icons";

const ROLE_LABEL = {
  promotor: "Promotor / personal de salud",
  supervisor: "Supervisor / coordinador",
  admin: "Administrador / investigador",
};

export default function Profile({ user, version, onLogout }) {
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [msg, setMsg] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);

  const change = async (e) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    if (next !== confirm) { setErr("Las contraseñas no coinciden."); return; }
    if (next.length < 6) { setErr("La nueva contraseña debe tener al menos 6 caracteres."); return; }
    setBusy(true);
    try {
      await api.changePassword(cur, next);
      setMsg("Contraseña actualizada correctamente.");
      setCur(""); setNext(""); setConfirm("");
    } catch (e) {
      setErr(e.message === "wrong_current_password" ? "La contraseña actual es incorrecta." : e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="section">
      <div className="section-head">
        <h2><UserIcon size={20} /> Perfil</h2>
      </div>

      <div className="profile-cols">
        <div className="card">
          <div className="card-body">
            <div className="profile-row">
              <span className="profile-avatar"><UserIcon size={26} /></span>
              <div>
                <div className="profile-name">{user.full_name || user.username}</div>
                <div className="muted mono">{user.username}</div>
              </div>
            </div>

            <dl className="profile-dl">
              <div><dt>Rol</dt><dd><span className={"role-chip role-" + user.role}>{ROLE_LABEL[user.role] || user.role}</span></dd></div>
              <div><dt>Backend</dt><dd>{version ? `Operativo · v${version.version}` : "—"}</dd></div>
            </dl>

            <button className="btn btn-ghost logout-btn" onClick={onLogout}>
              <LogOutIcon size={16} /> Cerrar sesión
            </button>
          </div>
        </div>

        <div className="card">
          <div className="card-head"><span className="card-title">Cambiar contraseña</span></div>
          <form className="card-body" onSubmit={change}>
            {err && <div className="alert alert-error"><span>{err}</span></div>}
            {msg && <div className="alert alert-ok"><span>{msg}</span></div>}
            <label className="field"><span>Contraseña actual</span>
              <input type="password" value={cur} onChange={(e) => setCur(e.target.value)} autoComplete="current-password" required />
            </label>
            <label className="field" style={{ marginTop: 12 }}><span>Nueva contraseña</span>
              <input type="password" value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" minLength={6} required />
            </label>
            <label className="field" style={{ marginTop: 12 }}><span>Confirmar nueva contraseña</span>
              <input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" required />
            </label>
            <button className="btn btn-primary" style={{ marginTop: 14 }} disabled={busy || !cur || !next}>
              {busy ? "Guardando…" : "Cambiar contraseña"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
