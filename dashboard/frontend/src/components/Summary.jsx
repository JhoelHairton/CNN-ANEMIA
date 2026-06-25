import { useEffect, useState } from "react";
import { api } from "../api";
import StatCard from "./StatCard";
import { LayersIcon, DropIcon, CheckIcon, DeviceIcon, ClockIcon, InboxIcon } from "./Icons";

function pct(part, total) {
  if (!total) return 0;
  return Math.round((part / total) * 1000) / 10;
}

/** Serie diaria (últimos N días) de total y anemia, para los sparklines. */
function dailySeries(recent, days = 10) {
  const byDay = new Map();
  recent.forEach((r) => {
    const day = (r.ts || "").slice(0, 10);
    if (!day) return;
    const e = byDay.get(day) || { total: 0, anemia: 0 };
    e.total++;
    if (r.pred === "anemia") e.anemia++;
    byDay.set(day, e);
  });
  const ordered = [...byDay.entries()].sort((a, b) => a[0].localeCompare(b[0])).slice(-days);
  return {
    total: ordered.map(([, v]) => v.total),
    anemia: ordered.map(([, v]) => v.anemia),
    normal: ordered.map(([, v]) => v.total - v.anemia),
  };
}

function shortId(id) {
  return id.length > 22 ? `${id.slice(0, 20)}…` : id;
}

/** Donut SVG (anemia vs normal) con % de anemia al centro. Sin dependencias. */
function Donut({ anemia, normal, size = 132, stroke = 16 }) {
  const total = anemia + normal || 1;
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const anemiaLen = (anemia / total) * circ;
  const pctAnemia = Math.round((anemia / total) * 100);
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="donut" aria-label={`${pctAnemia}% posible anemia`}>
      <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--green-600)" strokeWidth={stroke} />
        <circle
          cx={size / 2} cy={size / 2} r={r} fill="none"
          stroke="var(--red-600)" strokeWidth={stroke}
          strokeDasharray={`${anemiaLen} ${circ - anemiaLen}`}
          strokeLinecap="butt"
        />
      </g>
      <text x="50%" y="46%" textAnchor="middle" className="donut-num">{pctAnemia}%</text>
      <text x="50%" y="60%" textAnchor="middle" className="donut-lbl">anemia</text>
    </svg>
  );
}

function formatTime(ts) {
  if (!ts) return "";
  return ts.replace("T", " ").replace("Z", " UTC");
}

/**
 * Vista de RESUMEN (capa supervisor): agrega las cadenas de todos los dispositivos en el cliente
 * (reutiliza /api/provenance/{id}) y muestra indicadores clínicos: total, % anemia, actividad
 * reciente y desglose por dispositivo. La pestaña "Provenance" mantiene la vista técnica (cadena/FHIR).
 */
export default function Summary({ devices }) {
  const [loading, setLoading] = useState(true);
  const [agg, setAgg] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      // Resumen agregado en 1 request (/api/summary) en vez de N cadenas (remedia el N+1).
      // No reactivar el skeleton en refetch (polling) → sin parpadeo (stale-while-revalidate).
      setError(null);
      try {
        const s = await api.summary();
        if (cancelled) return;
        setAgg({
          total: s.total,
          anemia: s.anemia,
          normal: s.normal,
          perDevice: s.per_device.map((d) => ({
            device: d.device_id,
            anemia: d.anemia,
            normal: d.normal,
            total: d.total,
          })),
          recent: s.recent.map((r) => ({
            device: r.device_id,
            pred: r.prediction,
            prob: r.probability,
            ts: r.timestamp,
          })),
        });
      } catch (e) {
        if (!cancelled) setError(e.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [devices]);

  if (loading && !agg) {
    return (
      <div>
        <div className="skel skel-block" style={{ height: 96 }} />
        <div className="skel skel-block" style={{ height: 220 }} />
      </div>
    );
  }

  if (error) {
    return <div className="alert alert-error"><span>No se pudo agregar el resumen: {error}</span></div>;
  }

  const a = agg || { anemia: 0, normal: 0, total: 0, recent: [], perDevice: [] };
  const anemiaPct = pct(a.anemia, a.total);
  const normalPct = pct(a.normal, a.total);
  const series = dailySeries(a.recent);

  return (
    <div className="summary">
      {/* Indicadores con sparkline */}
      <div className="stats">
        <StatCard
          icon={<LayersIcon size={22} />}
          value={a.total.toLocaleString("es-PE")}
          label="Evaluaciones registradas"
          tone="brand"
          spark={series.total}
        />
        <StatCard
          icon={<DropIcon size={22} />}
          value={a.anemia.toLocaleString("es-PE")}
          label={`Casos con posible anemia · ${anemiaPct}%`}
          tone="red"
          valueColor="var(--red-600)"
          spark={series.anemia}
        />
        <StatCard
          icon={<CheckIcon size={22} />}
          value={a.normal.toLocaleString("es-PE")}
          label={`Sin signos de anemia · ${normalPct}%`}
          tone="green"
          valueColor="var(--green-700)"
          spark={series.normal}
        />
        <StatCard
          icon={<DeviceIcon size={22} />}
          value={devices.length}
          label="Dispositivos en campo"
          tone="blue"
        />
      </div>

      {a.total === 0 ? (
        <div className="card">
          <div className="empty">
            <div className="empty-ico"><InboxIcon size={26} /></div>
            <div className="empty-title">Sin evaluaciones aún</div>
            <div className="empty-text">Cuando los dispositivos sincronicen registros, aparecerán aquí.</div>
          </div>
        </div>
      ) : (
        <div className="summary-grid">
          {/* Distribución */}
          <div className="card">
            <div className="card-head">
              <span className="card-title"><span className="ico"><DropIcon size={17} /></span>Distribución de clasificaciones</span>
            </div>
            <div className="card-body">
              <div className="dist-top">
                <Donut anemia={a.anemia} normal={a.normal} />
                <div className="dist-legend">
                  <div className="dist-leg-row">
                    <span><span className="dot" style={{ background: "var(--red-600)" }} />Posible anemia</span>
                    <strong style={{ color: "var(--red-600)" }}>{a.anemia} · {anemiaPct}%</strong>
                  </div>
                  <div className="dist-leg-row">
                    <span><span className="dot" style={{ background: "var(--green-600)" }} />Normal</span>
                    <strong style={{ color: "var(--green-700)" }}>{a.normal} · {normalPct}%</strong>
                  </div>
                  <div className="dist-leg-row total">
                    <span>Total clasificado</span>
                    <strong>{a.total}</strong>
                  </div>
                </div>
              </div>

              <div className="per-device">
                <div className="per-device-title">Por dispositivo</div>
                {a.perDevice.map((d) => {
                  const ap = pct(d.anemia, d.total);
                  return (
                    <div className="per-device-row" key={d.device}>
                      <span className="pd-id" title={d.device}>{shortId(d.device)}</span>
                      <div className="pd-bar">
                        {d.anemia > 0 && <div className="seg seg-anemia" style={{ width: `${ap}%` }} />}
                        {d.normal > 0 && <div className="seg seg-normal" style={{ width: `${100 - ap}%` }} />}
                      </div>
                      <span className="pd-count">{d.total}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Actividad reciente */}
          <div className="card">
            <div className="card-head">
              <span className="card-title"><span className="ico"><ClockIcon size={17} /></span>Actividad reciente</span>
            </div>
            <div className="card-body">
              {a.recent.map((r, i) => {
                const isAnemia = r.pred === "anemia";
                const p = Math.round((parseFloat(r.prob) || 0) * 1000) / 10;
                return (
                  <div className="recent-row" key={`${r.device}-${r.ts}-${i}`}>
                    <span className={"chip " + (isAnemia ? "anemia" : "normal")}>
                      <span className="dot" />
                      {isAnemia ? "ANEMIA" : "NORMAL"}
                    </span>
                    <span className="recent-prob">{p}%</span>
                    <span className="recent-dev" title={r.device}>{shortId(r.device)}</span>
                    <span className="recent-time">{formatTime(r.ts)}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
