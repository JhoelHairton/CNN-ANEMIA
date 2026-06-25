// Stat card con mini-sparkline + delta (lenguaje visual portado del diseño de Claude AI Design,
// pero alimentado con datos REALES del backend). El sparkline es un SVG inline (sin dependencias).

function Sparkline({ data, color }) {
  if (!data || data.length < 2) return null;
  const w = 80;
  const h = 32;
  const min = Math.min(...data);
  const max = Math.max(...data);
  const span = max - min || 1;
  const pts = data.map((v, i) => {
    const x = (i / (data.length - 1)) * w;
    const y = h - ((v - min) / span) * (h - 4) - 2;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} className="spark" aria-hidden="true" preserveAspectRatio="none">
      <polyline points={pts.join(" ")} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const TONES = {
  brand: { ic: "t-brand", spark: "var(--brand-600)" },
  red: { ic: "t-red", spark: "var(--red-600)" },
  green: { ic: "t-green", spark: "var(--green-600)" },
  blue: { ic: "t-blue", spark: "var(--blue-600)" },
};

/**
 * Tarjeta de indicador: ícono, número grande, etiqueta, delta opcional (▲/▼ %) y sparkline.
 * `valueColor` permite teñir el número (p.ej. rojo para casos de anemia).
 */
export default function StatCard({ icon, value, label, tone = "brand", delta, deltaUp, spark, valueColor }) {
  const t = TONES[tone] || TONES.brand;
  return (
    <div className="statcard">
      <div className="statcard-top">
        <div className={"stat-icon " + t.ic}>{icon}</div>
        {delta != null && (
          <span className={"delta " + (deltaUp ? "up" : "down")}>
            {deltaUp ? "▲" : "▼"} {delta}
          </span>
        )}
      </div>
      <div className="statcard-mid">
        <div className="statcard-body">
          <div className="stat-num" style={valueColor ? { color: valueColor } : undefined}>{value}</div>
          <div className="stat-lbl">{label}</div>
        </div>
        {spark && <Sparkline data={spark} color={t.spark} />}
      </div>
    </div>
  );
}
