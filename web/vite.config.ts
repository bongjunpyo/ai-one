import { configDefaults, defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath, URL } from "node:url";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    // 개발 중 API는 FastAPI(8000, docker compose up api)로 넘긴다.
    // 프론트는 상대 경로 /api/v1만 쓴다 — 운영에서는 Cloudflare Pages Functions(functions/api/[[path]].ts)가 같은 일을 한다 (계획 C26).
    proxy: { "/api": "http://localhost:8000" },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["src/test/setup.ts"],
    css: false,
    // e2e/*.spec.ts는 Playwright 몫(npm run e2e) — vitest가 집어 가지 않게
    exclude: [...configDefaults.exclude, "e2e/**"],
  },
});
