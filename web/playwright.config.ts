import { defineConfig } from "@playwright/test";

// e2e smoke는 INT-3(11-02~03)에서 e2e/smoke.spec.ts로 들어온다. compose 스택 + `npm run dev`를 띄운 뒤 `npm run e2e`.
export default defineConfig({
  testDir: "e2e",
  reporter: "list",
  use: { baseURL: "http://localhost:5173", locale: "ko-KR" },
});
