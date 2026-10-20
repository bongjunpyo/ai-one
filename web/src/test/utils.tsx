import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { qk } from "@/api/queries";
import { routes } from "@/app/routes";
import type { Me } from "@/api/types";

/** 라우터 + 쿼리 캐시를 붙여 path를 그린다. me를 미리 넣어 네트워크 없이 로그인/로그아웃 상태를 만든다. */
export function renderRoute(path: string, { me = null }: { me?: Me | null } = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
  qc.setQueryData(qk.me, me);
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  const view = render(
    <QueryClientProvider client={qc}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { ...view, router, qc };
}
