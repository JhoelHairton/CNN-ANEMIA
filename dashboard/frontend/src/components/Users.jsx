import { useEffect, useState } from "react";
import { api } from "../api";
import { UsersIcon, CheckIcon, CloseIcon } from "./Icons";

const ROLES = ["promotor", "supervisor", "admin"];
const EMPTY = { username: "", password: "", full_name: "", role: "promotor" };

export default function Users({ currentUser }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setUsers(await api.listUsers());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const translateErr = (m) =>
    ({ username_taken: "Ese nombre de usuario ya existe.", cannot_delete_self: "No puedes eliminar tu propia cuenta." }[m] || m);

  const create = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.createUser(form);
      setForm(EMPTY);
      await load();
    } catch (e) {
      setError(translateErr(e.message));
    } finally {
      setBusy(false);
    }
  };

  const act = async (fn) => {
    setError(null);
    try {
      await fn();
      await load();
    } catch (e) {
      setError(translateErr(e.message));
    }
  };

  return (
    <div className="section">
      <div className="section-head">
        <h2><UsersIcon size={20} /> Usuarios</h2>
        <span className="muted">{users.length} cuenta(s)</span>
      </div>

      {error && <div className="alert alert-error"><span>{error}</span></div>}

      {/* Crear usuario */}
      <div className="card">
        <div className="card-head"><span className="card-title">Nuevo usuario</span></div>
        <form className="card-body user-form" onSubmit={create}>
          <div className="user-form-grid">
            <label className="field"><span>Usuario</span>
              <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required minLength={3} />
            </label>
            <label className="field"><span>Nombre completo</span>
              <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </label>
            <label className="field"><span>Contraseña</span>
              <input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={6} />
            </label>
            <label className="field"><span>Rol</span>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </label>
          </div>
          <button className="btn btn-primary" disabled={busy}>{busy ? "Creando…" : "Crear usuario"}</button>
        </form>
      </div>

      {/* Lista */}
      <div className="card" style={{ marginTop: 18 }}>
        <div className="card-head"><span className="card-title">Cuentas</span></div>
        <div className="card-body">
          {loading ? (
            <div className="skel skel-block" style={{ height: 120 }} />
          ) : (
            <table className="utable">
              <thead>
                <tr><th scope="col">Usuario</th><th scope="col">Nombre</th><th scope="col">Rol</th><th scope="col">Estado</th><th scope="col"><span className="sr-only">Acciones</span></th></tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="mono">{u.username}{u.username === currentUser.username && <span className="you"> (tú)</span>}</td>
                    <td>{u.full_name || "—"}</td>
                    <td>
                      <select className="role-select" value={u.role} onChange={(e) => act(() => api.updateUser(u.id, { role: e.target.value }))}>
                        {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                      </select>
                    </td>
                    <td>
                      <button className={"pill-btn " + (u.is_active ? "on" : "off")} onClick={() => act(() => api.updateUser(u.id, { is_active: !u.is_active }))}>
                        {u.is_active ? <CheckIcon size={13} /> : <CloseIcon size={13} />}
                        {u.is_active ? "Activo" : "Inactivo"}
                      </button>
                    </td>
                    <td className="utable-actions">
                      {u.username !== currentUser.username && (
                        <button className="link-danger" onClick={() => act(() => api.deleteUser(u.id))}>Eliminar</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
