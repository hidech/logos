import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const API = process.env.LOGOS_API_PORT ?? "8781";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: "127.0.0.1", // solo local
    port: Number(process.env.LOGOS_WEB_PORT ?? 5181),
    strictPort: true,
    proxy: { "/api": { target: `http://127.0.0.1:${API}`, changeOrigin: false } },
  },
  preview: { host: "127.0.0.1", port: Number(process.env.LOGOS_WEB_PORT ?? 5181), strictPort: true },
});
