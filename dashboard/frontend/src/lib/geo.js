// Geolocalización de DEMOSTRACIÓN para el mapa epidemiológico.
// El GPS real se capturaría en el móvil (trabajo futuro); aquí asignamos a cada dispositivo una
// ubicación determinista cerca de una ciudad del Perú, solo para demostrar la visualización.

const REGIONS = [
  { name: "Lima", lat: -12.05, lng: -77.04 },
  { name: "Juliaca (Puno)", lat: -15.5, lng: -70.13 },
  { name: "Cusco", lat: -13.53, lng: -71.97 },
  { name: "Arequipa", lat: -16.41, lng: -71.54 },
  { name: "Iquitos (Loreto)", lat: -3.75, lng: -73.25 },
  { name: "Huancayo (Junín)", lat: -12.07, lng: -75.21 },
  { name: "Cajamarca", lat: -7.16, lng: -78.51 },
  { name: "Ayacucho", lat: -13.16, lng: -74.22 },
];

function hashStr(s) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

/** Coordenada de DEMO determinista para un device_id (región + jitter reproducible). */
export function demoCoordForDevice(deviceId) {
  const h = hashStr(deviceId || "x");
  const region = REGIONS[h % REGIONS.length];
  const jLat = ((h % 1000) / 1000 - 0.5) * 0.3;
  const jLng = (((h >>> 10) % 1000) / 1000 - 0.5) * 0.3;
  return { lat: region.lat + jLat, lng: region.lng + jLng, region: region.name };
}

/** Color tipo semáforo según prevalencia (0..1). */
export function prevalenceColor(p) {
  if (p >= 0.66) return "#dc2626"; // rojo
  if (p >= 0.33) return "#d97706"; // ámbar
  return "#16a34a"; // verde
}
