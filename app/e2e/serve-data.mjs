// Minimal static file server with Range + CORS for the e2e data (no dependencies).
import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";

const root = new URL("./data", import.meta.url).pathname;
const port = Number(process.env.PORT ?? 8799);
const types = { ".json": "application/json", ".pmtiles": "application/octet-stream", ".bin": "application/octet-stream" };

createServer((req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "Range");
  res.setHeader("Access-Control-Expose-Headers", "Content-Range, Content-Length");
  if (req.method === "OPTIONS") return res.writeHead(204).end();
  const path = normalize(join(root, decodeURIComponent(new URL(req.url, "http://x").pathname)));
  if (!path.startsWith(root)) return res.writeHead(403).end();
  let st;
  try {
    st = statSync(path);
    if (!st.isFile()) throw new Error();
  } catch {
    return res.writeHead(404).end();
  }
  const type = types[extname(path)] ?? "application/octet-stream";
  const m = /bytes=(\d+)-(\d*)/.exec(req.headers.range ?? "");
  if (m) {
    const start = Number(m[1]);
    const end = Math.min(m[2] ? Number(m[2]) : st.size - 1, st.size - 1);
    res.writeHead(206, { "Content-Type": type, "Content-Range": `bytes ${start}-${end}/${st.size}`, "Content-Length": end - start + 1 });
    return createReadStream(path, { start, end }).pipe(res);
  }
  res.writeHead(200, { "Content-Type": type, "Content-Length": st.size });
  createReadStream(path).pipe(res);
}).listen(port, () => console.log(`e2e data on http://localhost:${port}`));
