// Zero-dependency static file server for ZCode Sites packages.
// Usage: node static-server.mjs <site-dir>
// Env: PORT (default 3000), SPA_FALLBACK=1 to answer unknown extensionless paths with index.html.
import { createReadStream } from "node:fs";
import { readFile, stat } from "node:fs/promises";
import { createServer, request as proxyRequest } from "node:http";
import { extname, join, normalize, resolve, sep } from "node:path";

const root = resolve(process.argv[2] ?? ".");
const port = Number(process.env.PORT ?? 3000);
const spaFallback = process.env.SPA_FALLBACK === "1";
const demoSamples = new Set(["tomato-mold", "insect", "cotton-weed-a", "cotton-weed-b"]);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".webp": "image/webp",
  ".ico": "image/x-icon",
  ".mp4": "video/mp4",
  ".pdf": "application/pdf",
};

async function fileAt(path) {
  try {
    const info = await stat(path);
    return info.isFile() ? { path, size: info.size } : undefined;
  } catch {
    return undefined;
  }
}

async function resolveFile(urlPath) {
  const rel = normalize(decodeURIComponent(urlPath)).replace(/^([/\\])+/, "");
  const base = join(root, rel);
  if (base !== root && !base.startsWith(root + sep)) return undefined;
  return (
    (await fileAt(base)) ??
    (await fileAt(`${base}.html`)) ??
    (await fileAt(join(base, "index.html")))
  );
}

function send(req, res, status, file) {
  const type = MIME[extname(file.path).toLowerCase()] ?? "application/octet-stream";
  res.writeHead(status, {
    "Content-Type": type,
    "Content-Length": file.size,
    "Cache-Control": "no-cache",
  });
  if (req.method === "HEAD") return res.end();
  createReadStream(file.path).pipe(res);
}

createServer(async (req, res) => {
  let pathname;
  try {
    pathname = new URL(req.url ?? "/", "http://localhost").pathname;
    decodeURIComponent(pathname);
  } catch {
    res.writeHead(400).end();
    return;
  }
  if (pathname.startsWith("/gradio_api/file=")) {
    const path = decodeURIComponent(pathname).slice("/gradio_api/file=".length);
    if (!/^\/var\/cache\/huiyan-model\/[a-f0-9]+\/[^/\\]+\.(?:jpg|jpeg|png|webp)$/i.test(path)) {
      return res.writeHead(404).end();
    }
  }
  if (req.method === "POST" && pathname.startsWith("/demo-sample/")) {
    const sample = pathname.slice("/demo-sample/".length);
    if (!demoSamples.has(sample)) return res.writeHead(404).end();
    try {
      const filename = `${sample}.jpg`;
      const image = await readFile(join(root, "assets", "demo-samples", filename));
      const body = new FormData();
      body.append("files", new Blob([image], { type: "image/jpeg" }), filename);
      const upload = await fetch("http://127.0.0.1:7862/gradio_api/upload", {
        method: "POST", body, signal: AbortSignal.timeout(5000),
      });
      if (!upload.ok) return res.writeHead(502).end();
      const result = await upload.text();
      return res.writeHead(200, { "Content-Type": "application/json" }).end(result);
    } catch {
      return res.writeHead(502).end();
    }
  }
  if (/^\/gradio_api\/(?:info$|upload$|file=|call\/(?:detect_unified|detect_pest|detect_weed)(?:\/|$))/.test(pathname)) {
    if (pathname === "/gradio_api/upload" && Number(req.headers["content-length"]) > 16 * 1024 * 1024) {
      res.writeHead(413).end("Image too large");
      return;
    }
    const upstream = proxyRequest({ hostname: "127.0.0.1", port: 7862, path: req.url,
      method: req.method, headers: { ...req.headers, host: "127.0.0.1:7862" } }, response => {
      res.writeHead(response.statusCode ?? 502, response.headers);
      response.pipe(res);
    });
    upstream.on("error", () => { if (!res.headersSent) res.writeHead(502).end("Model service unavailable"); });
    req.pipe(upstream);
    return;
  }
  if (req.method !== "GET" && req.method !== "HEAD") {
    res.writeHead(405, { Allow: "GET, HEAD" }).end();
    return;
  }
  const file = await resolveFile(pathname);
  if (file) return send(req, res, 200, file);
  if (spaFallback && !extname(pathname)) {
    const index = await fileAt(join(root, "index.html"));
    if (index) return send(req, res, 200, index);
  }
  res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" }).end("Not Found");
}).listen(port, "127.0.0.1", () => {
  console.log(`static-server: serving ${root} on 0.0.0.0:${port}`);
});
