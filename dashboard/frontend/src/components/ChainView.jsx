import {
  LayersIcon,
  ShieldCheckIcon,
  ShieldAlertIcon,
  ClockIcon,
  FileTextIcon,
  InboxIcon,
} from "./Icons";
import CopyButton from "./CopyButton";

function truncHash(h) {
  if (!h) return "—";
  return h.length > 30 ? `${h.slice(0, 20)}…${h.slice(-6)}` : h;
}

function formatProb(p) {
  const v = parseFloat(p);
  if (Number.isNaN(v)) return p;
  return `${(v * 100).toFixed(1)}%`;
}

function formatTime(ts) {
  if (!ts) return "";
  return ts.replace("T", " ").replace("Z", " UTC");
}

function HashRow({ label, value }) {
  return (
    <div className="hash-row">
      <span className="hash-label">{label}</span>
      <span className="hash-val" title={value}>{truncHash(value)}</span>
      <CopyButton text={value} label={`Copiar ${label}`} />
    </div>
  );
}

export default function ChainView({ deviceId, chain, verify, loading, onFhir }) {
  if (!deviceId) {
    return (
      <div className="card">
        <div className="card-head">
          <span className="card-title">
            <span className="ico"><LayersIcon size={17} /></span>
            Cadena de provenance
          </span>
        </div>
        <div className="empty">
          <div className="empty-ico"><InboxIcon size={26} /></div>
          <div className="empty-title">Selecciona un dispositivo</div>
          <div className="empty-text">Elige uno de la lista para ver su cadena firmada y verificarla.</div>
        </div>
      </div>
    );
  }

  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title">
          <span className="ico"><LayersIcon size={17} /></span>
          Cadena de provenance
        </span>
        <span className="chain-device" title={deviceId}>{deviceId}</span>
      </div>

      <div className="card-body">
        {verify && (
          <div className={"verify " + (verify.valid ? "ok" : "bad")}>
            {verify.valid ? <ShieldCheckIcon size={18} /> : <ShieldAlertIcon size={18} />}
            <span>
              {verify.valid ? "Cadena íntegra" : "Cadena inválida"}
              <span className="sub">
                {" · "}{verify.n_blocks} bloque(s){" · "}
                {verify.valid
                  ? "firmas ECDSA P-256 verificadas"
                  : `${verify.errors?.length || 0} error(es)`}
              </span>
            </span>
          </div>
        )}

        {loading && (
          <div>
            <div className="skel skel-block" />
            <div className="skel skel-block" />
            <div className="skel skel-block" />
          </div>
        )}

        {!loading && chain && chain.blocks.length > 0 && (
          <div className="timeline">
            {chain.blocks.map((b) => {
              const pred = b.record.prediction;
              const isAnemia = pred === "anemia";
              return (
                <div className="tl-item" key={b.block_hash}>
                  <div className="tl-node">{b.index}</div>
                  <div className="block-card">
                    <div className="block-top">
                      <span className={"chip " + (isAnemia ? "anemia" : "normal")}>
                        <span className="dot" />
                        {String(pred).toUpperCase()}
                      </span>
                      <span className="prob">p(anemia) {formatProb(b.record.probability)}</span>
                      <span className="block-time">
                        <ClockIcon size={13} />
                        {formatTime(b.record.timestamp)}
                      </span>
                    </div>
                    <div className="hashes">
                      <HashRow label="hash" value={b.block_hash} />
                      <HashRow label="prev" value={b.prev_hash} />
                    </div>
                    <div className="block-foot">
                      <button className="btn-fhir" onClick={() => onFhir(deviceId, b.index)}>
                        <FileTextIcon size={14} />
                        Ver FHIR
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {!loading && chain && chain.blocks.length === 0 && (
          <div className="empty">
            <div className="empty-ico"><InboxIcon size={26} /></div>
            <div className="empty-title">Sin bloques</div>
            <div className="empty-text">Este dispositivo aún no ha enviado registros firmados.</div>
          </div>
        )}
      </div>
    </div>
  );
}
