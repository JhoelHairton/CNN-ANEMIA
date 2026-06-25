import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { fetchAllRecords, recordsToCsv, downloadBlob, maskedPatientLabel } from "../lib/records";
import { LayersIcon, DownloadIcon, SearchIcon, ClockIcon, InboxIcon } from "./Icons";

function fmtTime(ts) {
  return ts ? ts.replace("T", " ").replace("Z", " UTC") : "";
}
function pct(p) {
  const v = parseFloat(p);
  return Number.isNaN(v) ? p : `${(v * 100).toFixed(1)}%`;
}
function trunc(h) {
  return h && h.length > 20 ? `${h.slice(0, 14)}…${h.slice(-6)}` : h;
}

export default function Evaluaciones({ devices }) {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [q, setQ] = useState("");
  const [result, setResult] = useState("todos");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      // No reactivar el skeleton en refetch (polling) → sin parpadeo (stale-while-revalidate).
      setError(null);
      try {
        const { records } = await fetchAllRecords(devices);
        if (!cancelled) setRecords(records);
      } catch (e) {
        if (!cancelled) setError(e.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [devices]);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return records.filter((r) => {
      if (result !== "todos" && r.prediction !== result) return false;
      if (needle && !r.device.toLowerCase().includes(needle)) return false;
      return true;
    });
  }, [records, q, result]);

  const exportCsv = () => {
    downloadBlob("evaluaciones.csv", recordsToCsv(filtered), "text/csv;charset=utf-8");
  };

  const exportFhir = async () => {
    setExporting(true);
    setError(null);
    try {
      const entries = await Promise.all(
        filtered.map((r) => api.fhir(r.device, r.index).then((res) => ({ resource: res })).catch(() => null))
      );
      const bundle = { resourceType: "Bundle", type: "collection", entry: entries.filter(Boolean) };
      downloadBlob("provenance_fhir_bundle.json", JSON.stringify(bundle, null, 2), "application/json");
    } catch (e) {
      setError(e.message);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="section">
      <div className="section-head">
        <h2><LayersIcon size={20} /> Evaluaciones</h2>
        <span className="muted">{filtered.length} de {records.length}</span>
      </div>

      {error && <div className="alert alert-error"><span>{error}</span></div>}

      <div className="card">
        <div className="card-body">
          <div className="filters">
            <div className="search-box">
              <SearchIcon size={15} />
              <input placeholder="Buscar dispositivo…" value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
            <select className="role-select" value={result} onChange={(e) => setResult(e.target.value)}>
              <option value="todos">Todos</option>
              <option value="anemia">Posible anemia</option>
              <option value="normal">Normal</option>
            </select>
            <div className="filters-spacer" />
            <button className="btn btn-ghost" onClick={exportCsv} disabled={!filtered.length}>
              <DownloadIcon size={15} /> CSV
            </button>
            <button className="btn btn-ghost" onClick={exportFhir} disabled={!filtered.length || exporting}>
              <DownloadIcon size={15} /> {exporting ? "FHIR…" : "FHIR"}
            </button>
          </div>

          {loading ? (
            <div className="skel skel-block" style={{ height: 200, marginTop: 14 }} />
          ) : filtered.length === 0 ? (
            <div className="empty">
              <div className="empty-ico"><InboxIcon size={26} /></div>
              <div className="empty-title">Sin evaluaciones</div>
              <div className="empty-text">No hay registros que coincidan con el filtro.</div>
            </div>
          ) : (
            <div className="tablewrap" style={{ marginTop: 14 }}>
              <table className="etable">
                <thead>
                  <tr><th scope="col">Fecha (UTC)</th><th scope="col">Resultado</th><th scope="col">Prob.</th><th scope="col">Paciente</th><th scope="col">Caso</th><th scope="col">Dispositivo</th><th scope="col">Hash</th></tr>
                </thead>
                <tbody>
                  {filtered.map((r) => {
                    const anemia = r.prediction === "anemia";
                    return (
                      <tr key={r.blockHash}>
                        <td className="et-time"><ClockIcon size={12} /> {fmtTime(r.timestamp)}</td>
                        <td>
                          <span className={"chip " + (anemia ? "anemia" : "normal")}>
                            <span className="dot" />{anemia ? "ANEMIA" : "NORMAL"}
                          </span>
                        </td>
                        <td className="mono">{pct(r.probability)}</td>
                        <td title="PII enmascarada (Ley 29733)">{maskedPatientLabel(r) || <span className="muted">Anónimo</span>}</td>
                        <td className="mono">{r.caseCode || "—"}</td>
                        <td className="mono et-dev" title={r.device}>{r.device}</td>
                        <td className="mono et-hash" title={r.blockHash}>{trunc(r.blockHash)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
