#!/usr/bin/env node
/**
 * Serve the real JMeter HTML Dashboard for 01_base_httpbin_get over localhost
 * and capture a crisp screenshot to qa-labs/docs/assets/lab7_base_dashboard.png.
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";

const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const DASH_DIR = path.resolve(
  "e:/Уник/TestingUniver/qa-labs/lab7-jmeter/results/01_base_httpbin_get_dashboard"
);
const OUT_PNG = path.resolve(
  "e:/Уник/TestingUniver/qa-labs/docs/assets/lab7_base_dashboard.png"
);
const DEBUG_PORT = 9223;

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".ttf": "font/ttf",
  ".eot": "application/vnd.ms-fontobject",
  ".gif": "image/gif",
  ".ico": "image/x-icon",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
      let filePath = path.join(rootDir, urlPath === "/" ? "index.html" : urlPath);
      if (!filePath.startsWith(rootDir)) {
        res.writeHead(403);
        res.end("Forbidden");
        return;
      }
      if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
        filePath = path.join(filePath, "index.html");
      }
      if (!fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}/index.html` });
    });
  });
}

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

class CDP {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.id = 1;
    this.pending = new Map();
  }
  async connect() {
    await new Promise((res, rej) => {
      this.ws.addEventListener("open", res, { once: true });
      this.ws.addEventListener("error", rej, { once: true });
    });
    this.ws.addEventListener("message", (evt) => {
      const m = JSON.parse(String(evt.data));
      if (m.id && this.pending.has(m.id)) {
        const { res, rej } = this.pending.get(m.id);
        this.pending.delete(m.id);
        if (m.error) rej(new Error(JSON.stringify(m.error)));
        else res(m.result);
      }
    });
  }
  send(method, params = {}) {
    const id = this.id++;
    return new Promise((res, rej) => {
      this.pending.set(id, { res, rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() {
    try { this.ws.close(); } catch {}
  }
}

async function waitReady(port) {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/json/list`);
      if (r.ok) return await r.json();
    } catch {}
    await sleep(250);
  }
  throw new Error("Chrome CDP not ready");
}

async function main() {
  const { server, url } = await startStaticServer(DASH_DIR);
  const userDir = fs.mkdtempSync(path.join(os.tmpdir(), "lab7-dash-"));
  const proc = spawn(
    CHROME_PATH,
    [
      "--headless=new",
      `--remote-debugging-port=${DEBUG_PORT}`,
      `--user-data-dir=${userDir}`,
      "--window-size=1440,1150",
      "--hide-scrollbars",
      "about:blank",
    ],
    { stdio: "ignore" }
  );

  try {
    const targets = await waitReady(DEBUG_PORT);
    const tab = targets.find((t) => t.type === "page");
    const cdp = new CDP(tab.webSocketDebuggerUrl);
    await cdp.connect();
    await cdp.send("Page.enable");
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1440,
      height: 1120,
      deviceScaleFactor: 1,
      mobile: false,
    });

    await cdp.send("Page.navigate", { url });
    // Wait for dashboard JS (DataTables + Flot pie chart) to render
    await sleep(2500);

    // Measure full document height so Summary + APDEX + Requests Summary + Statistics fit nicely
    const evalH = await cdp.send("Runtime.evaluate", {
      expression: `(() => {
        // Hide noisy empty Top 5 Errors if desired? Keep authentic real dashboard!
        const page = document.getElementById('page-wrapper');
        const nav = document.querySelector('nav');
        const h = Math.max(page ? page.scrollHeight + (nav ? nav.offsetHeight : 0) : 0, document.documentElement.scrollHeight);
        return { fullH: Math.min(Math.max(h, 960), 1400), tables: document.querySelectorAll('table').length, statsText: document.body.innerText.includes('GET /get') };
      })()`,
      returnByValue: true,
    });
    console.log("Dashboard info:", evalH.result.value);

    const clipH = evalH.result.value.fullH;
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: 1440,
      height: clipH,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await sleep(400);

    const shot = await cdp.send("Page.captureScreenshot", {
      format: "png",
      clip: { x: 0, y: 0, width: 1440, height: clipH, scale: 1 },
    });
    fs.mkdirSync(path.dirname(OUT_PNG), { recursive: true });
    fs.writeFileSync(OUT_PNG, Buffer.from(shot.data, "base64"));
    console.log(`Saved: ${OUT_PNG} (${fs.statSync(OUT_PNG).size} bytes, 1440x${clipH})`);
    cdp.close();
  } finally {
    proc.kill();
    server.close();
    await sleep(400);
    try { fs.rmSync(userDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
