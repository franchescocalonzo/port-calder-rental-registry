import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Fixed port inside the container. Docker Compose publishes it on your computer as 54173, which the backend CORS setting allows.
  server: { port: 5173, strictPort: true },
});
