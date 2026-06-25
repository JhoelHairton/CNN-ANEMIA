import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Proxy de desarrollo: el dashboard hace fetch a rutas del mismo origen (/api, /healthz, ...)
// y Vite las reenvía al backend FastAPI en http://localhost:8000. Así no hace falta CORS en dev.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      "/healthz": "http://localhost:8000",
      "/readyz": "http://localhost:8000",
      "/version": "http://localhost:8000",
    },
  },
});
