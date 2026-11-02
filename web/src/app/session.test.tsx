import { waitFor } from "@testing-library/react";
import { afterAll, beforeAll, beforeEach, expect, test } from "vitest";
import { server } from "@/mocks/server";
import { db, DEMO, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";
import { installSessionLostHandler } from "./session";

beforeAll(() => server.listen({ onUnhandledRequest: "bypass" }));
afterAll(() => server.close());
beforeEach(() => resetMockDb());

// C40 — 화면이 들고 있던 me는 "승인"인데 서버에서는 승인 전(예: 오래 열어 둔 탭)이면 403 VERIFICATION_REQUIRED.
// 그때 me를 다시 읽어 RequireAuth가 서류 인증 화면으로 보낸다.
test("403 VERIFICATION_REQUIRED를 받으면 me를 다시 읽고 /verify로", async () => {
  const u = db.users.find((x) => x.email === DEMO.email)!;
  const stale = meOf(u); // 승인된 상태로 캐시에 넣어 둔다
  u.verification = { status: "pending", doc_type: "student_card", submitted_at: "2026-11-03T09:00:00+09:00", decided_at: null, reject_reason: null };
  session.set(u.user_id);
  const { router, qc } = renderRoute("/roadmap", { me: stale });
  installSessionLostHandler(qc);
  await waitFor(() => expect(router.state.location.pathname).toBe("/verify"), { timeout: 3000 });
});
