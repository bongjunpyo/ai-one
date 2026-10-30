import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// INT-3 smoke를 목 백엔드로 — compose 스택 없이 화면 흐름만 확인할 때(`npm run e2e:mock`).
// dev:mock을 5174에 띄우고(이미 떠 있으면 그대로 씀), 스펙은 E2E_MOCK=1이면 인증번호를 목의 123456으로 넣는다.
process.env.E2E_MOCK = "1";

export default defineConfig({
  ...base,
  use: { ...base.use, baseURL: "http://localhost:5174" },
  webServer: { command: "npm run dev:mock -- --port 5174 --strictPort", url: "http://localhost:5174", reuseExistingServer: true, timeout: 120_000 },
});
