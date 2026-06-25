import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { api } from "../api";
import { fetchAllRecords } from "../lib/records";
import { demoCoordForDevice, prevalenceColor } from "../lib/geo";
import { MapIcon, LayersIcon, DropIcon, DeviceIcon, ChartIcon, AlertOctagonIcon } from "./Icons";

const ALERT_THRESHOLD = 0.5; // prevalencia que dispara alerta

function pct(part, total) {
  return total ? Math.round((part / total) * 100) : 0;
}

/** Agrupa registros por día (YYYY-MM-DD) para la tendencia. */
function byDay(records) {
  const map = new Map();
  records.forEach((r) => {
    const day = (r.timestamp || "").slice(0, 10);
    if (!day) return;
    const e = map.get(day) || { day, total: 0, anemia: 0 };
    e.total++;
    if (r.prediction === "anemia") e.anemia++;
    map.set(day, e);
  });
  return [...map.values()].sort((a, b) => a.day.localeCompare(b.day));
}

/**
 * Construye el contenido de un popup de Leaflet como nodos DOM usando textContent.
 * NUNCA se interpola HTML (device_id u otros datos podrían contener marcado): se usa
 * textContent para neutralizar XSS almacenado. `lines` es un array de:
 *   - string  -> párrafo de texto plano
 *   - {strong:true, text} -> párrafo en negrita
 */
function popupNode(lines) {
  const root = document.createElement("div");
  root.className = "map-popup";
  lines.forEach((line) => {
    const row = document.createElement("div");
    if (typeof line === "string") {
      row.textContent = line;
    } else {
      if (line.strong) {
        const b = document.createElement("strong");
        b.textContent = line.text;
        row.appendChild(b);
      } else {
        row.textContent = line.text;
      }
    }
    root.appendChild(row);
  });
  return root;
}

export default function Epidemiologia({ devices }) {
  const [data, setData] = useState(null);
  const [geo, setGeo] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const mapRef = useRef(null);
  const mapInstance = useRef(null);
  const layerRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      // No reactivar el skeleton en refetch (polling) → mapa/KPIs se actualizan sin parpadeo.
      setError(null);
      try {
        const [d, g] = await Promise.all([fetchAllRecords(devices), api.geo().catch(() => [])]);
        if (!cancelled) {
          setData(d);
          setGeo(g);
        }
      } catch (e) {
        if (!cancelled) setError(e.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [devices]);

  // Inicializa el mapa una vez.
  useEffect(() => {
    if (mapInstance.current || !mapRef.current) return;
    const map = L.map(mapRef.current, { scrollWheelZoom: false, attributionControl: true }).setView([-11.5, -75], 5);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap",
      maxZoom: 12,
    }).addTo(map);
    mapInstance.current = map;
    return () => {
      map.remove();
      mapInstance.current = null;
    };
  }, []);

  // Dibuja el mapa: puntos REALES por GPS (color por predicción) si los hay; si no, demo por dispositivo.
  useEffect(() => {
    const map = mapInstance.current;
    if (!map || !data) return;
    if (layerRef.current) layerRef.current.remove();
    const layer = L.layerGroup().addTo(map);

    if (geo.length > 0) {
      geo.forEach((p) => {
        const anemia = p.prediction === "anemia";
        const color = anemia ? "#dc2626" : "#16a34a";
        L.circleMarker([p.lat, p.lng], { radius: 8, color, fillColor: color, fillOpacity: 0.55, weight: 2 })
          .bindPopup(
            popupNode([
              { strong: true, text: anemia ? "Posible anemia" : "Normal" },
              { text: p.device_id || "" },
              { text: (p.timestamp || "").replace("T", " ").replace("Z", " UTC") },
            ])
          )
          .addTo(layer);
      });
      const b = L.latLngBounds(geo.map((p) => [p.lat, p.lng]));
      if (b.isValid()) map.fitBounds(b.pad(0.4));
    } else {
      data.perDevice.forEach((d) => {
        if (!d.total) return;
        const { lat, lng, region } = demoCoordForDevice(d.device);
        const prev = d.anemia / d.total;
        const radius = Math.min(9 + d.total * 2.5, 32);
        const color = prevalenceColor(prev);
        L.circleMarker([lat, lng], { radius, color, fillColor: color, fillOpacity: 0.5, weight: 2 })
          .bindPopup(
            popupNode([
              { strong: true, text: region },
              { text: d.device },
              { text: `${d.total} clasificación(es)` },
              { strong: true, text: `Prevalencia: ${Math.round(prev * 100)}%` },
            ])
          )
          .addTo(layer);
      });
    }
    layerRef.current = layer;
  }, [data, geo]);

  const stats = useMemo(() => {
    if (!data) return { total: 0, anemia: 0, devices: 0, days: [] };
    const total = data.records.length;
    const anemia = data.records.filter((r) => r.prediction === "anemia").length;
    const activeDevices = data.perDevice.filter((d) => d.total > 0).length;
    return { total, anemia, devices: activeDevices, days: byDay(data.records) };
  }, [data]);

  const alerts = useMemo(() => {
    if (!data) return [];
    return data.perDevice
      .filter((d) => d.total > 0 && d.anemia / d.total >= ALERT_THRESHOLD)
      .map((d) => ({ ...d, region: demoCoordForDevice(d.device).region, prev: pct(d.anemia, d.total) }))
      .sort((a, b) => b.prev - a.prev);
  }, [data]);

  const maxDay = Math.max(1, ...stats.days.map((d) => d.total));

  return (
    <div className="section">
      <div className="section-head">
        <h2><MapIcon size={20} /> Vigilancia epidemiológica</h2>
        {error && <span className="muted">Error: {error}</span>}
      </div>

      {/* KPIs */}
      <div className="stats">
        <div className="stat"><div className="stat-icon t-brand"><LayersIcon size={22} /></div>
          <div className="stat-body"><div className="stat-num">{stats.total}</div><div className="stat-lbl">Clasificaciones</div></div></div>
        <div className="stat"><div className="stat-icon t-red"><DropIcon size={22} /></div>
          <div className="stat-body"><div className="stat-num" style={{ color: "var(--red-600)" }}>{pct(stats.anemia, stats.total)}%</div><div className="stat-lbl">Prevalencia de anemia</div></div></div>
        <div className="stat"><div className="stat-icon t-red"><AlertOctagonIcon size={22} /></div>
          <div className="stat-body"><div className="stat-num">{stats.anemia}</div><div className="stat-lbl">Casos con posible anemia</div></div></div>
        <div className="stat"><div className="stat-icon t-blue"><DeviceIcon size={22} /></div>
          <div className="stat-body"><div className="stat-num">{stats.devices}</div><div className="stat-lbl">Dispositivos activos</div></div></div>
      </div>

      {/* Mapa */}
      <div className="card" style={{ marginBottom: 18 }}>
        <div className="card-head">
          <span className="card-title"><span className="ico"><MapIcon size={17} /></span>Mapa de prevalencia</span>
          <span className="muted" style={{ fontSize: 12 }}>
            {geo.length > 0 ? `ubicaciones reales (GPS) · ${geo.length} punto(s)` : "ubicaciones de demostración"}
          </span>
        </div>
        <div
          ref={mapRef}
          className="map-box"
          role="application"
          aria-label="Mapa de prevalencia de anemia por zona. Los datos también están disponibles en la sección Evaluaciones."
        />
        <div className="map-legend">
          {geo.length > 0 ? (
            <>
              <span><span className="dot" style={{ background: "#dc2626" }} />Posible anemia</span>
              <span><span className="dot" style={{ background: "#16a34a" }} />Normal</span>
              <span className="legend-size">cada punto = una clasificación (GPS)</span>
            </>
          ) : (
            <>
              <span><span className="dot" style={{ background: "#16a34a" }} />Baja (&lt;33%)</span>
              <span><span className="dot" style={{ background: "#d97706" }} />Media (33–66%)</span>
              <span><span className="dot" style={{ background: "#dc2626" }} />Alta (&gt;66%)</span>
              <span className="legend-size">⬤ tamaño = nº de clasificaciones</span>
            </>
          )}
        </div>
      </div>

      <div className="summary-grid">
        {/* Tendencia */}
        <div className="card">
          <div className="card-head"><span className="card-title"><span className="ico"><ChartIcon size={17} /></span>Tendencia diaria</span></div>
          <div className="card-body">
            {stats.days.length === 0 ? (
              <p className="muted">Sin datos.</p>
            ) : (
              <div className="trend">
                {stats.days.map((d) => (
                  <div className="trend-col" key={d.day} title={`${d.day}: ${d.total} clasificación(es), ${d.anemia} anemia`}>
                    <div className="trend-bar-wrap">
                      <div className="trend-bar" style={{ height: `${(d.total / maxDay) * 100}%` }}>
                        <div className="trend-bar-anemia" style={{ height: `${pct(d.anemia, d.total)}%` }} />
                      </div>
                    </div>
                    <span className="trend-day">{d.day.slice(5)}</span>
                  </div>
                ))}
              </div>
            )}
            <div className="legend" style={{ marginTop: 10 }}>
              <span><span className="dot" style={{ background: "var(--red-600)" }} />Anemia</span>
              <span><span className="dot" style={{ background: "var(--brand-200)" }} />Total</span>
            </div>
          </div>
        </div>

        {/* Alertas */}
        <div className="card">
          <div className="card-head"><span className="card-title"><span className="ico"><AlertOctagonIcon size={17} /></span>Alertas</span></div>
          <div className="card-body">
            {alerts.length === 0 ? (
              <p className="muted">Sin zonas sobre el umbral de {Math.round(ALERT_THRESHOLD * 100)}%.</p>
            ) : (
              alerts.map((a) => (
                <div className="alert-row" key={a.device}>
                  <AlertOctagonIcon size={16} />
                  <div>
                    <div className="alert-zone">{a.region}</div>
                    <div className="alert-detail">{a.prev}% de prevalencia · {a.total} clasificación(es)</div>
                  </div>
                  <span className="alert-pct">{a.prev}%</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
