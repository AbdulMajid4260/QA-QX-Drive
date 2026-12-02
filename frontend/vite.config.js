import { defineConfig } from "vite";
export default defineConfig({
  base: "/static/portal/",
  build: { chunkSizeWarningLimit: 700 },
});
