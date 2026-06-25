import { DeviceIcon, ChevronRightIcon, InboxIcon } from "./Icons";

export default function DeviceList({ devices, selected, onSelect }) {
  return (
    <div className="card">
      <div className="card-head">
        <span className="card-title">
          <span className="ico"><DeviceIcon size={17} /></span>
          Dispositivos
        </span>
        <span className="count-badge">{devices.length}</span>
      </div>

      {devices.length === 0 ? (
        <div className="empty">
          <div className="empty-ico"><InboxIcon size={26} /></div>
          <div className="empty-title">Sin dispositivos</div>
          <div className="empty-text">Aún no hay claves públicas enroladas.</div>
        </div>
      ) : (
        <ul className="devlist">
          {devices.map((d) => {
            const sel = d.device_id === selected;
            return (
              <li
                key={d.device_id}
                className={"dev" + (sel ? " sel" : "")}
                onClick={() => onSelect(d.device_id)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(d.device_id)}
              >
                <span className="dev-avatar"><DeviceIcon size={18} /></span>
                <span className="dev-info">
                  <span className="dev-id" title={d.device_id}>{d.device_id}</span>
                  {d.enrolled_at && <span className="dev-meta">enrolado {String(d.enrolled_at).slice(0, 10)}</span>}
                </span>
                <span className="dev-badge">{d.n_blocks}</span>
                <span className="chev"><ChevronRightIcon size={16} /></span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
