import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Set API_URL when the backend runs on a port other than 8000.
    proxy: { "/api": process.env.API_URL ?? "http://localhost:8000" },
  },
});
