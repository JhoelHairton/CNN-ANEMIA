import { useEffect, useState } from "react";
import { api } from "../api";
import { DeviceIcon, ShieldCheckIcon, InboxIcon, ChevronRightIcon } from "./Icons";

export default function Dispositivos({ devices, onOpenChain }) {
  const [perDevice, setPerDevice] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      // Agregado en 1 request (/api/summary) en vez de N cadenas (remedia el N+1).
      setError(null);
      try {
        const s = await api.summary();
        if (cancelled) return;
        setPerDevice(
          s.per_device.map((d) => ({
            device: d.device_id,
            total: d.total,
            anemia: d.anemia,
            normal: d.normal,
            n_blocks: d.total,
            enrolled_at: d.enrolled_at,
          }))
        );
      } catch (e) {
        if (!cancelled) setError(e.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [devices]);

  return (
    <div className="section">
      <div className="section-head">
        <h2><DeviceIcon size={20} /> Dispositivos</h2>
        <span className="muted">{devices.length} en campo</span>
      </div>

      {error && <div className="alert alert-error"><span>{error}</span></div>}

      {loading ? (
        <div className="skel skel-block" style={{ height: 200 }} />
      ) : perDevice.length === 0 ? (
        <div className="card"><div className="empty">
          <div className="empty-ico"><InboxIcon size={26} /></div>
          <div className="empty-title">Sin dispositivos</div>
          <div className="empty-text">Aún no hay dispositivos enrolados.</div>
        </div></div>
      ) : (
        <div className="dev-grid">
          {perDevice.map((d) => (
            <div className="card dev-card" key={d.device}>
              <div className="card-body">
                <div className="dev-card-head">
                  <span className="dev-avatar"><DeviceIcon size={18} /></span>
                  <span className="dev-id mono" title={d.device}>{d.device}</span>
                </div>
                <div className="dev-meta-row">
                  {d.enrolled_at && <span>Enrolado {String(d.enrolled_at).slice(0, 10)}</span>}
                  <span>·</span>
                  <span>{d.total} evaluación(es)</span>
                </div>
                <div className="dev-split">
                  <div className="split-bar">
                    {d.anemia > 0 && <div className="seg seg-anemia" style={{ width: `${(d.anemia / Math.max(d.total, 1)) * 100}%` }} />}
                    {d.normal > 0 && <div className="seg seg-normal" style={{ width: `${(d.normal / Math.max(d.total, 1)) * 100}%` }} />}
                  </div>
                  <div className="dev-counts">
                    <span className="c-anemia">{d.anemia} anemia</span>
                    <span className="c-normal">{d.normal} normal</span>
                  </div>
                </div>
                <button className="btn-fhir dev-open" onClick={() => onOpenChain(d.device)}>
                  <ShieldCheckIcon size={14} /> Ver cadena <ChevronRightIcon size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
