// ask.ibetter.kr 공개 페이지 저빈도 관찰 — 10분 간격 × 18회(3시간)
// 기록: 상태코드, 응답시간, 엔트리 번들 해시(배포 감지), Cloudflare 엣지
const fs = require('fs');
const path = require('path');
const OUT = path.join(__dirname, 'monitor.jsonl');
const URL = 'https://ask.ibetter.kr/';
const INTERVAL = 10 * 60 * 1000, TIMES = 18;

async function probe() {
  const t0 = Date.now();
  const rec = { at: new Date().toISOString() };
  try {
    const res = await fetch(URL, { headers: { 'User-Agent': 'ai-one-research (student, low-rate)' } });
    const html = await res.text();
    rec.status = res.status;
    rec.ms = Date.now() - t0;
    rec.bundle = (html.match(/\/assets\/(index-[^"]+\.js)/) || [])[1] || null;
    rec.css = (html.match(/\/assets\/(index-[^"]+\.css)/) || [])[1] || null;
    rec.colo = (res.headers.get('cf-ray') || '').split('-')[1] || null;
    rec.cache = res.headers.get('cf-cache-status');
    if (rec.bundle) {
      const t1 = Date.now();
      const js = await fetch(new globalThis.URL('/assets/' + rec.bundle, URL));
      rec.bundleStatus = js.status;
      rec.bundleMs = Date.now() - t1;
      rec.bundleAge = js.headers.get('age');
      rec.bundleCache = js.headers.get('cf-cache-status');
    }
  } catch (e) {
    rec.error = e.message;
    rec.ms = Date.now() - t0;
  }
  fs.appendFileSync(OUT, JSON.stringify(rec) + '\n');
  console.log(JSON.stringify(rec));
}

(async () => {
  for (let i = 0; i < TIMES; i++) {
    await probe();
    if (i < TIMES - 1) await new Promise(r => setTimeout(r, INTERVAL));
  }
})();
