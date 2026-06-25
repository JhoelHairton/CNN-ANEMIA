import { DeviceIcon, LayersIcon, PulseIcon } from "./Icons";

export default function StatsBar({ stats, version }) {
  const up = Boolean(version);
  return (
    <div className="stats">
      <div className="stat">
        <div className="stat-icon t-brand">
          <DeviceIcon size={22} />
        </div>
        <div className="stat-body">
          <div className="stat-num">{stats ? stats.devices : "—"}</div>
          <div className="stat-lbl">Dispositivos enrolados</div>
        </div>
      </div>

      <div className="stat">
        <div className="stat-icon t-blue">
          <LayersIcon size={22} />
        </div>
        <div className="stat-body">
          <div className="stat-num">{stats ? stats.blocks : "—"}</div>
          <div className="stat-lbl">Bloques de provenance</div>
        </div>
      </div>

      <div className="stat">
        <div className={"stat-icon " + (up ? "t-green" : "t-red")}>
          <PulseIcon size={22} />
        </div>
        <div className="stat-body">
          <div className={"stat-num sm"} style={{ color: up ? "var(--green-700)" : "var(--red-600)" }}>
            {up ? "Operativo" : "Sin conexión"}
          </div>
          <div className="stat-lbl">{up ? `Backend v${version.version}` : "Backend desconectado"}</div>
        </div>
      </div>
    </div>
  );
}
