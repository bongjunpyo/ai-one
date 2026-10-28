import { defineConfig } from "@playwright/test";

// INT-3 e2e smoke(e2e/smoke.spec.ts). compose 스택(db · api · mailpit) + `npm run dev`를 띄운 뒤 `npm run e2e`.
// 스택 없이 목 백엔드로는 `npm run e2e:mock`(playwright.mock.config.ts).
export default defineConfig({
  testDir: "e2e",
  reporter: "list",
  use: { baseURL: "http://localhost:5173", locale: "ko-KR", actionTimeout: 15_000 },
});
