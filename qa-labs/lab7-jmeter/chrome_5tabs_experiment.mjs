#!/usr/bin/env node
/**
 * Lab 7 Part 2: Open https://httpbin.org/get simultaneously in 5 real Chrome tabs,
 * reload all 5 tabs simultaneously via CDP, and capture real Navigation Timing metrics.
 * Requires Node.js 22+ (built-in WebSocket & fetch).
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const TARGET_URL = "https://httpbin.org/get";
const DEBUG_PORT = 9222;
const TAB_COUNT = 5;
const OUT_FILE = path.resolve(
  "e:/Уник/TestingUniver/qa-labs/lab7-jmeter/results/chrome_5tabs_metrics.json"
);

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.nextId = 1;
    this.pending = new Map();
    this.eventHandlers = new Map();
  }

  async connect() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((resolve, reject) => {
      this.ws.addEventListener("open", resolve, { once: true });
      this.ws.addEventListener("error", reject, { once: true });
    });
    this.ws.addEventListener("message", (evt) => {
      const msg = JSON.parse(String(evt.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(JSON.stringify(msg.error)));
        else resolve(msg.result);
      } else if (msg.method && this.eventHandlers.has(msg.method)) {
        for (const fn of this.eventHandlers.get(msg.method)) fn(msg.params);
      }
    });
  }

  on(method, fn) {
    if (!this.eventHandlers.has(method)) this.eventHandlers.set(method, []);
    this.eventHandlers.get(method).push(fn);
  }

  send(method, params = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  waitForEvent(method, timeoutMs = 20000) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(
        () => reject(new Error(`Timeout waiting for ${method}`)),
        timeoutMs
      );
      const handler = (params) => {
        clearTimeout(timer);
        const arr = this.eventHandlers.get(method) || [];
        const idx = arr.indexOf(handler);
        if (idx >= 0) arr.splice(idx, 1);
        resolve(params);
      };
      this.on(method, handler);
    });
  }

  close() {
    try {
      this.ws?.close();
    } catch {}
  }
}

async function waitForDebugger(port, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (res.ok) return await res.json();
    } catch {}
    await sleep(250);
  }
  throw new Error("Chrome debugging endpoint did not become ready");
}

async function createTab(port, url = "about:blank") {
  const res = await fetch(
    `http://127.0.0.1:${port}/json/new?${encodeURIComponent(url)}`,
    { method: "PUT" }
  );
  if (!res.ok) throw new Error(`Failed to create tab: ${res.status}`);
  return await res.json();
}

async function captureNavTiming(client) {
  const evalRes = await client.send("Runtime.evaluate", {
    expression: `(() => {
      const nav = performance.getEntriesByType('navigation')[0];
      const paint = performance.getEntriesByType('paint').map(p => ({ name: p.name, startTime: p.startTime }));
      if (!nav) return null;
      return {
        name: nav.name,
        type: nav.type,
        protocol: nav.nextHopProtocol,
        startTime: nav.startTime,
        redirectStart: nav.redirectStart,
        redirectEnd: nav.redirectEnd,
        fetchStart: nav.fetchStart,
        domainLookupStart: nav.domainLookupStart,
        domainLookupEnd: nav.domainLookupEnd,
        connectStart: nav.connectStart,
        secureConnectionStart: nav.secureConnectionStart,
        connectEnd: nav.connectEnd,
        requestStart: nav.requestStart,
        responseStart: nav.responseStart,
        responseEnd: nav.responseEnd,
        domInteractive: nav.domInteractive,
        domContentLoadedEventEnd: nav.domContentLoadedEventEnd,
        loadEventEnd: nav.loadEventEnd,
        transferSize: nav.transferSize,
        encodedBodySize: nav.encodedBodySize,
        decodedBodySize: nav.decodedBodySize,
        responseStatus: nav.responseStatus ?? null,
        timeOrigin: performance.timeOrigin,
        bodyPreview: (document.body?.innerText || "").slice(0, 120),
        ttfb_ms: nav.responseStart - nav.requestStart,
        response_total_ms: nav.responseEnd - nav.requestStart,
        load_event_total_ms: nav.loadEventEnd - nav.startTime,
        dns_ms: nav.domainLookupEnd - nav.domainLookupStart,
        tcp_tls_ms: nav.connectEnd - nav.connectStart,
        dom_render_ms: nav.loadEventEnd - nav.responseEnd,
        paint
      };
    })()`,
    returnByValue: true,
  });
  return evalRes.result.value;
}

async function main() {
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), "lab7-chrome-"));
  const chromeArgs = [
    `--remote-debugging-port=${DEBUG_PORT}`,
    `--user-data-dir=${userDataDir}`,
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--window-size=1280,800",
    "about:blank",
  ];
  // Run headless=new so it works reliably on automated sessions while running full Blink/V8/HTTP stack
  chromeArgs.unshift("--headless=new");

  const proc = spawn(CHROME_PATH, chromeArgs, { stdio: "ignore" });
  try {
    const version = await waitForDebugger(DEBUG_PORT);
    console.log("Chrome:", version.Browser);

    // Get initial blank tab and create 4 more so we have 5 tabs in the same Chrome window
    const listRes = await fetch(`http://127.0.0.1:${DEBUG_PORT}/json/list`);
    const initialTargets = (await listRes.json()).filter((t) => t.type === "page");
    const targets = [initialTargets[0]];
    for (let i = 1; i < TAB_COUNT; i++) {
      targets.push(await createTab(DEBUG_PORT, "about:blank"));
    }

    const clients = [];
    for (const t of targets) {
      const c = new CDPClient(t.webSocketDebuggerUrl);
      await c.connect();
      await c.send("Page.enable");
      await c.send("Runtime.enable");
      clients.push(c);
    }

    // Step 1: Initial simultaneous load of https://httpbin.org/get in all 5 tabs
    console.log("Phase 1: Opening URL in 5 tabs simultaneously...");
    const t0Initial = Date.now();
    await Promise.all(
      clients.map(async (c) => {
        const loadPromise = c.waitForEvent("Page.loadEventFired", 25000);
        await c.send("Page.navigate", { url: TARGET_URL });
        await loadPromise;
      })
    );
    const initialWallMs = Date.now() - t0Initial;
    const initialMetrics = await Promise.all(
      clients.map(async (c, i) => ({
        tab: i + 1,
        ...(await captureNavTiming(c)),
      }))
    );

    // Short pause to let connections sit open (mimicking user with 5 open tabs before hitting refresh)
    await sleep(1500);

    // Step 2: Simultaneous reload across all 5 tabs (ignoreCache: false — normal F5 refresh)
    console.log("Phase 2: Reloading all 5 tabs simultaneously...");
    const t0Reload = Date.now();
    const reloadPerTab = await Promise.all(
      clients.map(async (c, i) => {
        const dispatchOffsetMs = Date.now() - t0Reload;
        const loadPromise = c.waitForEvent("Page.loadEventFired", 25000);
        await c.send("Page.reload", { ignoreCache: false });
        await loadPromise;
        const wallFinishMs = Date.now() - t0Reload;
        const nav = await captureNavTiming(c);
        return {
          tab: i + 1,
          dispatch_offset_ms: dispatchOffsetMs,
          wall_finish_ms: wallFinishMs,
          ...nav,
        };
      })
    );
    const reloadWallMs = Date.now() - t0Reload;

    const result = {
      timestamp_iso: new Date().toISOString(),
      chrome_version: version.Browser,
      target_url: TARGET_URL,
      tab_count: TAB_COUNT,
      mode: "headless=new (same Chrome process & window, 5 tabs, keep-alive preserved on reload)",
      initial_load_wall_ms: initialWallMs,
      initial_load_tabs: initialMetrics,
      simultaneous_reload_wall_ms: reloadWallMs,
      simultaneous_reload_tabs: reloadPerTab,
    };

    fs.mkdirSync(path.dirname(OUT_FILE), { recursive: true });
    fs.writeFileSync(OUT_FILE, JSON.stringify(result, null, 2), "utf8");
    console.log(`Saved: ${OUT_FILE}`);
    console.log("\n=== INITIAL LOAD ===");
    for (const m of initialMetrics) {
      console.log(
        `Tab ${m.tab}: proto=${m.protocol} status=${m.responseStatus} dns=${m.dns_ms.toFixed(1)} tcp/tls=${m.tcp_tls_ms.toFixed(1)} TTFB=${m.ttfb_ms.toFixed(1)} resp=${m.response_total_ms.toFixed(1)} load=${m.load_event_total_ms.toFixed(1)} render=${m.dom_render_ms.toFixed(1)} transfer=${m.transferSize}B`
      );
    }
    console.log(`Wall time (all 5 initial): ${initialWallMs} ms`);
    console.log("\n=== SIMULTANEOUS RELOAD ===");
    for (const m of reloadPerTab) {
      console.log(
        `Tab ${m.tab}: proto=${m.protocol} status=${m.responseStatus} dns=${m.dns_ms.toFixed(1)} tcp/tls=${m.tcp_tls_ms.toFixed(1)} TTFB=${m.ttfb_ms.toFixed(1)} resp=${m.response_total_ms.toFixed(1)} load=${m.load_event_total_ms.toFixed(1)} render=${m.dom_render_ms.toFixed(1)} transfer=${m.transferSize}B wall=${m.wall_finish_ms}ms`
      );
    }
    console.log(`Wall time (all 5 reload): ${reloadWallMs} ms`);

    clients.forEach((c) => c.close());
  } finally {
    proc.kill();
    await sleep(500);
    try {
      fs.rmSync(userDataDir, { recursive: true, force: true });
    } catch {}
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
