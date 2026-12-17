// A short burst of plain HTTP requests at a deployed URL: the page, its assets and the health route, with a fixed
// number in flight. Reports status codes and latency. Usage: node tests/sim/load.mjs <url ending in /> [requests] [in flight]
const url = process.argv[2];
const total = Number(process.argv[3] ?? 1000);
const inflight = Number(process.argv[4] ?? 25);
const page = await (await fetch(url)).text();
const assets = [...page.matchAll(/(?:href|src)="\.\/([^"]+)"/g)].map((m) => new URL(m[1], url).href);
const targets = [url, url, url, ...assets, new URL('healthz', url).href];
const times = [], codes = {};
let sent = 0;
const started = Date.now();
await Promise.all(Array.from({ length: inflight }, async () => {
  while (sent < total) {
    const target = targets[sent++ % targets.length];
    const t = performance.now();
    try { const r = await fetch(target); await r.arrayBuffer(); codes[r.status] = (codes[r.status] ?? 0) + 1; }
    catch { codes.error = (codes.error ?? 0) + 1; }
    times.push(performance.now() - t);
  }
}));
times.sort((a, b) => a - b);
const p = (q) => Math.round(times[Math.min(times.length - 1, Math.floor(q * times.length))]);
console.log(JSON.stringify({ url, requests: total, in_flight: inflight, seconds: (Date.now() - started) / 1000, per_second: Math.round(total / ((Date.now() - started) / 1000)), codes, ms: { p50: p(0.5), p95: p(0.95), p99: p(0.99), max: Math.round(times.at(-1)) } }, null, 2));
