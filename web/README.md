# web — AI:ON 프론트엔드

React 19 + Vite + TypeScript + Tailwind 4. 규칙은 루트 [`CLAUDE.md`](../CLAUDE.md), 작업은 [계획서](../docs/plan/2026-10-19-implementation-plan.html) FE-xx.

```bash
npm ci                      # 의존성 (node 22+)
npm run dev                 # http://localhost:5173 — API는 `docker compose up -d db api mailpit`(8000)로 프록시
npm run gen:api             # docs/api/openapi.yaml → src/api/schema.d.ts (명세가 바뀌면 다시)
npm run test && npm run build && npm run lint
```
