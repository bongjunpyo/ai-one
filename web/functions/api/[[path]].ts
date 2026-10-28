// Cloudflare Pages Functions — /api/* 를 Pi 터널의 숨은 주소로 그대로 넘긴다 (계획 C26 · OPS-03).
// 브라우저 입장에선 사이트(fde.stdrd.store)와 같은 출처라 httpOnly 쿠키 인증이 그대로 된다.
// 서버 쿠키는 Domain 없이 오므로(server/core/cookies.py) 사이트 주소에 붙는다.
// API_ORIGIN = 숨은 주소(예: https://fde-origin.stdrd.store) — Pages 설정 > 환경 변수에만 둔다(저장소에 적지 않음).
// 테스트는 src/ops/pagesProxy.test.ts — functions/ 안의 파일은 전부 경로가 되므로 여기 두지 않는다.

type Env = { API_ORIGIN?: string };
type Context = { request: Request; env: Env };

/** 넘기지 않는 요청 머리글 — Host는 숨은 주소로 바뀌고, 길이는 다시 계산되고, cf-* 는 Cloudflare가 다시 붙인다 */
const drop = (name: string) => name === "host" || name === "content-length" || name.startsWith("cf-");

export async function onRequest({ request, env }: Context): Promise<Response> {
  if (!env.API_ORIGIN) return new Response("API_ORIGIN이 설정되지 않았어요 (Cloudflare Pages 환경 변수)", { status: 502 });

  const url = new URL(request.url);
  const target = new URL(url.pathname + url.search, env.API_ORIGIN);
  const headers = new Headers();
  request.headers.forEach((v, k) => !drop(k) && headers.set(k, v));
  headers.set("x-forwarded-host", url.host);
  headers.set("x-forwarded-proto", url.protocol.replace(":", ""));
  const ip = request.headers.get("cf-connecting-ip");
  if (ip) headers.set("x-forwarded-for", ip);

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const res = await fetch(target, {
    method: request.method,
    headers,
    body: hasBody ? await request.arrayBuffer() : undefined,
    redirect: "manual",
  });
  // 상태 · 머리글(Set-Cookie 여러 개 포함) · 본문(PDF 같은 바이너리 포함)을 그대로 돌려준다 — R6
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers: res.headers });
}
