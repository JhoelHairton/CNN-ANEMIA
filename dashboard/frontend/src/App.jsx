import { useCallback, useEffect, useRef, useState } from "react";
import { api, getToken, clearToken, setUnauthorizedHandler } from "./api";
import DeviceList from "./components/DeviceList";
import ChainView from "./components/ChainView";
import FhirModal from "./components/FhirModal";
import Summary from "./components/Summary";
import Epidemiologia from "./components/Epidemiologia";
import Evaluaciones from "./components/Evaluaciones";
import Dispositivos from "./components/Dispositivos";
import Users from "./components/Users";
import Profile from "./components/Profile";
import Configuracion from "./components/Configuracion";
import Login from "./components/Login";
import {
  DropIcon,
  AlertTriangleIcon,
  ChartIcon,
  ShieldCheckIcon,
  UsersIcon,
  UserIcon,
  LogOutIcon,
  LayersIcon,
  DeviceIcon,
  MapIcon,
  SettingsIcon,
  SunIcon,
  MoonIcon,
} from "./components/Icons";

const LEVELS = { promotor: 1, supervisor: 2, admin: 3 };
// Menú agrupado por área (mejor arquitectura de información que una lista plana).
const NAV_GROUPS = [
  {
    group: "Vigilancia",
    items: [
      { key: "resumen", label: "Resumen", Icon: ChartIcon, min: 2 },
      { key: "mapa", label: "Mapa", Icon: MapIcon, min: 2 },
      { key: "evaluaciones", label: "Evaluaciones", Icon: LayersIcon, min: 2 },
      { key: "dispositivos", label: "Dispositivos", Icon: DeviceIcon, min: 2 },
    ],
  },
  {
    group: "Auditoría",
    items: [{ key: "provenance", label: "Trazabilidad", Icon: ShieldCheckIcon, min: 2 }],
  },
  {
    group: "Administración",
    items: [
      { key: "usuarios", label: "Usuarios", Icon: UsersIcon, min: 3 },
      { key: "config", label: "Configuración", Icon: SettingsIcon, min: 1 },
      { key: "perfil", label: "Perfil", Icon: UserIcon, min: 1 },
    ],
  },
];
const NAV = NAV_GROUPS.flatMap((g) => g.items);
const DATA_SECTIONS = ["resumen", "mapa", "evaluaciones", "dispositivos", "provenance"];
const SUBTITLES = {
  resumen: "Panorama general de las clasificaciones",
  mapa: "Distribución geográfica de la prevalencia",
  evaluaciones: "Registro auditable de clasificaciones",
  dispositivos: "Postas y equipos enrolados",
  provenance: "Cadena criptográfica de procedencia",
  usuarios: "Gestión de cuentas y roles",
  config: "Sistema, modelo y seguridad",
  perfil: "Tu cuenta y sesión",
};
const firstSection = (role) => (NAV.find((n) => (LEVELS[role] || 0) >= n.min) || { key: "perfil" }).key;

/** Etiqueta relativa "hace Xs / X min" para el indicador en vivo. */
function relTime(ts) {
  const s = Math.max(0, Math.round((Date.now() - ts) / 1000));
  if (s < 5) return "ahora";
  if (s < 60) return `hace ${s} s`;
  return `hace ${Math.round(s / 60)} min`;
}

/**
 * Indicador "En vivo" con ticker PROPIO (5s). Aislado en su propio componente para que el tick
 * NO re-renderice toda la app (antes un forceTick global re-renderizaba todas las secciones).
 */
function LiveLabel({ lastUpdated }) {
  const [, tick] = useState(0);
  useEffect(() => {
    const id = setInterval(() => tick((t) => t + 1), 5000);
    return () => clearInterval(id);
  }, []);
  return (
    <span className="live" title="Datos en vivo — se actualizan automáticamente">
      <span className="live-dot" />
      En vivo
      {lastUpdated && <span className="live-ago">· {relTime(lastUpdated)}</span>}
    </span>
  );
}

export default function App() {
  const [booting, setBooting] = useState(true);
  const [user, setUser] = useState(null);
  const [section, setSection] = useState("resumen");

  const [stats, setStats] = useState(null);
  const [version, setVersion] = useState(null);
  const [devices, setDevices] = useState([]);
  const [selected, setSelected] = useState(null);
  const [chain, setChain] = useState(null);
  const [verify, setVerify] = useState(null);
  const [fhir, setFhir] = useState(null);
  const [error, setError] = useState(null);
  const [loadingChain, setLoadingChain] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [dark, setDark] = useState(() => localStorage.getItem("anemia_dark") === "1");

  // Aplica/persiste el modo oscuro en <html> (CSS usa .dark para los tokens).
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("anemia_dark", dark ? "1" : "0");
  }, [dark]);

  // Arranque: registra el handler de 401 y valida el token guardado.
  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    (async () => {
      if (getToken()) {
        try {
          const me = await api.me();
          setUser(me);
          setSection(firstSection(me.role));
        } catch {
          clearToken();
        }
      }
      setBooting(false);
    })();
  }, []);

  const refresh = useCallback(async () => {
    setError(null);
    try {
      const [s, v, d] = await Promise.all([
        api.stats(),
        api.version().catch(() => null),
        api.devices(),
      ]);
      setStats(s);
      setVersion(v);
      setDevices(d);
      setLastUpdated(Date.now());
    } catch (e) {
      setError("No se pudieron cargar los datos. " + e.message);
    }
  }, []);

  // Auto-actualización en vivo (sin botón): poll periódico + refetch al volver el foco a la pestaña.
  // Para datos de baja frecuencia es el patrón moderno (no WebSocket/SSE). Cada poll renueva `devices`,
  // lo que dispara el refetch de la sección visible (stale-while-revalidate, sin parpadeo).
  useEffect(() => {
    if (!user || (LEVELS[user.role] || 0) < 2) return;
    refresh();
    const id = setInterval(refresh, 20000);
    const onFocus = () => { if (document.visibilityState === "visible") refresh(); };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onFocus);
    return () => {
      clearInterval(id);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onFocus);
    };
  }, [user, refresh]);

  const reqRef = useRef(0);
  const selectDevice = async (id) => {
    const token = ++reqRef.current; // token de petición: descarta respuestas obsoletas
    setSelected(id);
    setChain(null);
    setVerify(null);
    setLoadingChain(true);
    setError(null);
    try {
      const [c, vr] = await Promise.all([api.chain(id), api.verify(id)]);
      if (reqRef.current !== token) return;
      setChain(c);
      setVerify(vr);
    } catch (e) {
      if (reqRef.current === token) setError(e.message);
    } finally {
      if (reqRef.current === token) setLoadingChain(false);
    }
  };

  const showFhir = async (id, idx) => {
    setError(null);
    try {
      setFhir(await api.fhir(id, idx));
    } catch (e) {
      setError(e.message);
    }
  };

  const logout = () => {
    clearToken();
    setUser(null);
  };

  const openChain = (id) => {
    setSection("provenance");
    selectDevice(id);
  };

  if (booting) {
    return (
      <div className="boot">
        <div className="boot-spin" />
      </div>
    );
  }
  if (!user) {
    return <Login onLogin={(u) => { setUser(u); setSection(firstSection(u.role)); }} />;
  }

  const navItems = NAV.filter((n) => (LEVELS[user.role] || 0) >= n.min);
  const current = NAV.find((n) => n.key === section) || navItems[0] || NAV[3];
  const canRead = (LEVELS[user.role] || 0) >= 2;

  return (
    <div className="shell">
      <a href="#main-content" className="skip-link">Saltar al contenido</a>
      <aside className="sidebar">
        <div className="sidebar-brand">
          <span className="brand-mark"><DropIcon size={20} /></span>
          <div>
            <h1>Anemia</h1>
            <span className="brand-sub">Clasificación</span>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Navegación principal">
          {NAV_GROUPS.map((g) => {
            const items = g.items.filter((n) => (LEVELS[user.role] || 0) >= n.min);
            if (items.length === 0) return null;
            return (
              <div className="nav-group" key={g.group}>
                <div className="nav-group-title">{g.group}</div>
                {items.map(({ key, label, Icon }) => (
                  <button
                    key={key}
                    className={"nav-item " + (section === key ? "active" : "")}
                    onClick={() => setSection(key)}
                  >
                    <Icon size={18} />
                    <span>{label}</span>
                  </button>
                ))}
              </div>
            );
          })}
        </nav>

        <div className="sidebar-foot">
          <div className="sidebar-user">
            <span className="sidebar-avatar"><UserIcon size={16} /></span>
            <div className="su-info">
              <div className="su-name">{user.full_name || user.username}</div>
              <div className="su-role">{user.role}</div>
            </div>
          </div>
          <button className="nav-item logout" onClick={logout}>
            <LogOutIcon size={18} />
            <span>Cerrar sesión</span>
          </button>
        </div>
      </aside>

      <main className="main" id="main-content">
        <header className="main-top">
          <div className="main-titles">
            <h2 className="main-title">{current.label}</h2>
            {SUBTITLES[section] && <p className="main-sub">{SUBTITLES[section]}</p>}
          </div>
          <div className="main-actions">
            <button
              className="icon-btn dark-toggle"
              onClick={() => setDark((d) => !d)}
              title={dark ? "Modo claro" : "Modo oscuro"}
              aria-label={dark ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            >
              {dark ? <SunIcon size={17} /> : <MoonIcon size={17} />}
            </button>
            <span className={"conn " + (version ? "up" : "down")} title="Estado del backend">
              <span className="dot" />
              {version ? `v${version.version}` : "offline"}
            </span>
            {DATA_SECTIONS.includes(section) && <LiveLabel lastUpdated={lastUpdated} />}
          </div>
        </header>

        <div className="main-content">
          {error && (
            <div className="alert alert-error">
              <AlertTriangleIcon size={18} />
              <span>{error}</span>
            </div>
          )}

          {section === "resumen" && canRead && <Summary devices={devices} />}

          {section === "mapa" && canRead && <Epidemiologia devices={devices} />}

          {section === "evaluaciones" && canRead && <Evaluaciones devices={devices} />}

          {section === "dispositivos" && canRead && (
            <Dispositivos devices={devices} onOpenChain={openChain} />
          )}

          {section === "provenance" && canRead && (
            <div className="grid">
              <DeviceList devices={devices} selected={selected} onSelect={selectDevice} />
              <ChainView
                deviceId={selected}
                chain={chain}
                verify={verify}
                loading={loadingChain}
                onFhir={showFhir}
              />
            </div>
          )}

          {section === "usuarios" && user.role === "admin" && <Users currentUser={user} />}

          {section === "config" && <Configuracion version={version} />}

          {section === "perfil" && <Profile user={user} version={version} onLogout={logout} />}
        </div>

        <footer className="med-disclaimer" role="contentinfo">
          <AlertTriangleIcon size={14} />
          <span>
            Prototipo académico de clasificación binaria asistida por IA. No es un dispositivo médico
            registrado ante DIGEMID ni sustituye un diagnóstico profesional; los resultados son orientativos.
          </span>
        </footer>
      </main>

      {fhir && <FhirModal data={fhir} onClose={() => setFhir(null)} />}
    </div>
  );
}
