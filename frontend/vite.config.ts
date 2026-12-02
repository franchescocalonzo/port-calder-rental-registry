import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Fixed port, so the backend CORS setting (http://localhost:5173) always matches.
  server: { port: 5173, strictPort: true },
});
