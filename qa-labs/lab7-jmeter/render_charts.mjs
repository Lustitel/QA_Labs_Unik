#!/usr/bin/env node
/**
 * Generate publication-grade PNG charts directly from REAL .jtl and all_runs_analysis.json
 * using crisp HTML/SVG rendered via headless Chrome:
 *   1. qa-labs/docs/assets/lab7_aggregate_comparison.png
 *   2. qa-labs/docs/assets/lab7_response_times_over_time.png
 */

import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const RESULTS_DIR = path.resolve("e:/Уник/TestingUniver/qa-labs/lab7-jmeter/results");
const ASSETS_DIR = path.resolve("e:/Уник/TestingUniver/qa-labs/docs/assets");
const DEBUG_PORT = 9224;

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function parseCsvLine(line) {
  const out = [];
  let cur = "";
  let inQ = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQ && line[i + 1] === '"') { cur += '"'; i++; }
      else inQ = !inQ;
    } else if (ch === "," && !inQ) {
      out.push(cur);
      cur = "";
    } else cur += ch;
  }
  out.push(cur);
  return out;
}

function loadJtl(name) {
  const raw = fs.readFileSync(path.join(RESULTS_DIR, `${name}.jtl`), "utf8").replace(/^\uFEFF/, "");
  const lines = raw.trim().split(/\r?\n/);
  const headers = parseCsvLine(lines[0]);
  return lines.slice(1).map((ln) => {
    const vals = parseCsvLine(ln);
    const obj = {};
    headers.forEach((h, idx) => (obj[h] = vals[idx]));
    obj.ts = Number(obj.timeStamp);
    obj.elapsed = Number(obj.elapsed);
    obj.ok = obj.success.trim().toLowerCase() === "true";
    obj.code = obj.responseCode;
    return obj;
  });
}

function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function buildAggregateSvg(analysis) {
  const byName = Object.fromEntries(analysis.plans.map((p) => [p.name, p]));
  const base = byName["01_base_httpbin_get"];
  const var4 = byName["05_var4_high_load_get"];
  const var1 = byName["02_var1_delay_1"];

  const groups = [
    {
      label: "Базовый тест\nGET /get (10 thr / 10s)",
      sub: `n=${base.jtl_exact.samples}, Err=${base.summary_csv_row["Error %"]}%`,
      avg: Number(base.summary_csv_row["Average (ms)"]),
      med: Number(base.summary_csv_row["Median (ms)"]),
      p90: Number(base.summary_csv_row["90% Line (ms)"]),
      max: Number(base.summary_csv_row["Max (ms)"]),
      thr: Number(base.summary_csv_row["Throughput (req/s)"]),
      errPct: Number(base.summary_csv_row["Error %"]),
    },
    {
      label: "Вариант 4 (пик)\nGET /get (25 thr / 2s)",
      sub: `n=${var4.jtl_exact.samples}, Err=${var4.summary_csv_row["Error %"]}%`,
      avg: Number(var4.summary_csv_row["Average (ms)"]),
      med: Number(var4.summary_csv_row["Median (ms)"]),
      p90: Number(var4.summary_csv_row["90% Line (ms)"]),
      max: Number(var4.summary_csv_row["Max (ms)"]),
      thr: Number(var4.summary_csv_row["Throughput (req/s)"]),
      errPct: Number(var4.summary_csv_row["Error %"]),
    },
    {
      label: "Вариант 1 (задержка)\nGET /delay/1 (10 thr / 10s)",
      sub: `n=${var1.jtl_exact.samples}, Err=${var1.summary_csv_row["Error %"]}%`,
      avg: Number(var1.summary_csv_row["Average (ms)"]),
      med: Number(var1.summary_csv_row["Median (ms)"]),
      p90: Number(var1.summary_csv_row["90% Line (ms)"]),
      max: Number(var1.summary_csv_row["Max (ms)"]),
      thr: Number(var1.summary_csv_row["Throughput (req/s)"]),
      errPct: Number(var1.summary_csv_row["Error %"]),
    },
  ];

  // Left chart: Response Time (ms) grouped bars
  const maxRtRaw = Math.max(...groups.flatMap((g) => [g.avg, g.med, g.p90, g.max]));
  const yMaxRt = Math.ceil((maxRtRaw * 1.12) / 200) * 200;
  const rtX0 = 72, rtY0 = 96, rtW = 790, rtH = 400;
  const metrics = [
    { key: "avg", name: "Average", color: "#2F5496" },
    { key: "med", name: "Median", color: "#2E8B57" },
    { key: "p90", name: "90% Line", color: "#ED7D31" },
    { key: "max", name: "Max", color: "#C0392B" },
  ];

  let rtGrid = "";
  for (let i = 0; i <= 5; i++) {
    const val = (yMaxRt / 5) * i;
    const y = rtY0 + rtH - (val / yMaxRt) * rtH;
    rtGrid += `<line x1="${rtX0}" y1="${y}" x2="${rtX0 + rtW}" y2="${y}" stroke="#E2E8F0" stroke-width="1"/>`;
    rtGrid += `<text x="${rtX0 - 10}" y="${y + 4}" text-anchor="end" font-size="12" fill="#475569">${Math.round(val)}</text>`;
  }

  let rtBars = "";
  const grpSlot = rtW / groups.length;
  const barW = 40;
  const barGap = 8;
  const clusterW = metrics.length * barW + (metrics.length - 1) * barGap;

  groups.forEach((g, gi) => {
    const cx = rtX0 + gi * grpSlot + grpSlot / 2;
    const startX = cx - clusterW / 2;
    metrics.forEach((m, mi) => {
      const val = g[m.key];
      const h = Math.max(2, (val / yMaxRt) * rtH);
      const x = startX + mi * (barW + barGap);
      const y = rtY0 + rtH - h;
      rtBars += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW}" height="${h.toFixed(1)}" rx="3" fill="${m.color}"/>`;
      const lbl = val >= 1000 ? `${Math.round(val)}` : (Number.isInteger(val) ? `${val}` : val.toFixed(0));
      rtBars += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="600" fill="#1E293B">${lbl}</text>`;
    });
    const lines = g.label.split("\n");
    rtBars += `<text x="${cx}" y="${rtY0 + rtH + 22}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#0F172A">${esc(lines[0])}</text>`;
    rtBars += `<text x="${cx}" y="${rtY0 + rtH + 39}" text-anchor="middle" font-size="11.5" fill="#475569">${esc(lines[1])}</text>`;
    rtBars += `<text x="${cx}" y="${rtY0 + rtH + 56}" text-anchor="middle" font-size="11" fill="${g.errPct > 0 ? '#B91C1C' : '#15803D'}" font-weight="600">${esc(g.sub)}</text>`;
  });

  // Right chart: Throughput (req/s)
  const maxThrRaw = Math.max(...groups.map((g) => g.thr));
  const yMaxThr = Math.ceil((maxThrRaw * 1.18) / 5) * 5;
  const thX0 = 960, thY0 = 96, thW = 390, thH = 400;
  let thGrid = "";
  for (let i = 0; i <= 5; i++) {
    const val = (yMaxThr / 5) * i;
    const y = thY0 + thH - (val / yMaxThr) * thH;
    thGrid += `<line x1="${thX0}" y1="${y}" x2="${thX0 + thW}" y2="${y}" stroke="#E2E8F0" stroke-width="1"/>`;
    thGrid += `<text x="${thX0 - 10}" y="${y + 4}" text-anchor="end" font-size="12" fill="#475569">${val.toFixed(0)}</text>`;
  }

  let thBars = "";
  const thSlot = thW / groups.length;
  const thBarW = 68;
  const thColors = ["#2F5496", "#7C3AED", "#0D9488"];
  const shortLabels = ["Базовый\n(10 thr/10s)", "Вариант 4\n(25 thr/2s)", "Вариант 1\n(/delay/1)"];
  groups.forEach((g, gi) => {
    const cx = thX0 + gi * thSlot + thSlot / 2;
    const h = Math.max(2, (g.thr / yMaxThr) * thH);
    const x = cx - thBarW / 2;
    const y = thY0 + thH - h;
    thBars += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${thBarW}" height="${h.toFixed(1)}" rx="4" fill="${thColors[gi]}"/>`;
    thBars += `<text x="${cx}" y="${(y - 8).toFixed(1)}" text-anchor="middle" font-size="13" font-weight="700" fill="#0F172A">${g.thr.toFixed(2)}</text>`;
    const okThr = g.thr * (1 - g.errPct / 100);
    if (g.errPct > 0.1) {
      const okH = Math.max(0, (okThr / yMaxThr) * thH);
      const errY = y;
      const errH = h - okH;
      // Hatched overlay for error portion so viewer sees OK vs 429 throughput honestly
      thBars += `<rect x="${x.toFixed(1)}" y="${errY.toFixed(1)}" width="${thBarW}" height="${errH.toFixed(1)}" rx="4" fill="url(#errHatch)" opacity="0.9"/>`;
      thBars += `<text x="${cx}" y="${(y - 24).toFixed(1)}" text-anchor="middle" font-size="10.5" fill="#B91C1C" font-weight="600">OK: ${okThr.toFixed(1)} rps</text>`;
    }
    const sl = shortLabels[gi].split("\n");
    thBars += `<text x="${cx}" y="${thY0 + thH + 22}" text-anchor="middle" font-size="12" font-weight="600" fill="#0F172A">${esc(sl[0])}</text>`;
    thBars += `<text x="${cx}" y="${thY0 + thH + 39}" text-anchor="middle" font-size="11" fill="#475569">${esc(sl[1])}</text>`;
  });

  // Legend top-left for RT
  let legend = "";
  let lx = rtX0;
  metrics.forEach((m) => {
    legend += `<rect x="${lx}" y="62" width="14" height="14" rx="2" fill="${m.color}"/>`;
    legend += `<text x="${lx + 20}" y="73" font-size="12.5" font-weight="600" fill="#334155">${m.name}</text>`;
    lx += 115;
  });

  return `<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { width: 1400px; height: 635px; background: #FFFFFF; font-family: "Segoe UI", Calibri, Arial, sans-serif; overflow: hidden; }
  </style></head><body>
  <svg width="1400" height="635" viewBox="0 0 1400 635" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <pattern id="errHatch" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill="#DC2626" opacity="0.25"/>
        <line x1="0" y1="0" x2="0" y2="8" stroke="#991B1B" stroke-width="2.5"/>
      </pattern>
    </defs>
    <rect x="0" y="0" width="1400" height="635" fill="#FFFFFF"/>
    <rect x="16" y="14" width="1368" height="607" rx="10" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>
    <text x="40" y="42" font-size="18.5" font-weight="700" fill="#1F3864">Aggregate Graph: сравнение времени отклика (мс) и пропускной способности (req/s)</text>
    <text x="1360" y="42" text-anchor="end" font-size="11.5" fill="#64748B">Источник: реальные JMeter statistics.json и .jtl</text>
    <line x1="40" y1="53" x2="1360" y2="53" stroke="#E2E8F0" stroke-width="1"/>

    ${legend}
    <text x="${rtX0 + rtW / 2}" y="73" text-anchor="middle" font-size="12" font-weight="600" fill="#64748B" transform="translate(200,0)"></text>
    <text x="20" y="${rtY0 + rtH / 2}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#334155" transform="rotate(-90 28 ${rtY0 + rtH / 2})">Время отклика, мс</text>
    ${rtGrid}
    <line x1="${rtX0}" y1="${rtY0}" x2="${rtX0}" y2="${rtY0 + rtH}" stroke="#64748B" stroke-width="1.4"/>
    <line x1="${rtX0}" y1="${rtY0 + rtH}" x2="${rtX0 + rtW}" y2="${rtY0 + rtH}" stroke="#64748B" stroke-width="1.4"/>
    ${rtBars}

    <!-- Separator -->
    <line x1="896" y1="68" x2="896" y2="565" stroke="#CBD5E1" stroke-width="1" stroke-dasharray="5 5"/>

    <!-- Throughput title & legend -->
    <text x="${thX0 + thW / 2}" y="73" text-anchor="middle" font-size="13.5" font-weight="700" fill="#1F3864">Пропускная способность (Throughput), req/s</text>
    <text x="916" y="${thY0 + thH / 2}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#334155" transform="rotate(-90 916 ${thY0 + thH / 2})">req / s</text>
    ${thGrid}
    <line x1="${thX0}" y1="${thY0}" x2="${thX0}" y2="${thY0 + thH}" stroke="#64748B" stroke-width="1.4"/>
    <line x1="${thX0}" y1="${thY0 + thH}" x2="${thX0 + thW}" y2="${thY0 + thH}" stroke="#64748B" stroke-width="1.4"/>
    ${thBars}

    <!-- Footer note -->
    <rect x="960" y="555" width="14" height="10" rx="2" fill="url(#errHatch)" stroke="#991B1B" stroke-width="0.6"/>
    <text x="980" y="564" font-size="11" fill="#475569">Штриховка — доля ответов с ошибкой (HTTP 429 rate-limit)</text>
    <text x="40" y="598" font-size="11" fill="#64748B">Примечание: в Варианте 1 (/delay/1) серверная пауза = 1000 мс (Server-Timing: initial_delay;dur=1000.00). В Варианте 4 при 25 потоках за 2 с сработал внешний rate-limit httpbin.org.</text>
  </svg></body></html>`;
}

function buildOverTimeSvg(analysis) {
  const byName = Object.fromEntries(analysis.plans.map((p) => [p.name, p]));
  const baseRows = loadJtl("01_base_httpbin_get").sort((a, b) => a.ts - b.ts);
  const var4Rows = loadJtl("05_var4_high_load_get").sort((a, b) => a.ts - b.ts);

  const panels = [
    {
      title: `Базовый тест: GET /get — 10 потоков, ramp-up 10 с, 5 итераций (n=${baseRows.length})`,
      subtitle: `Длительность: ${byName["01_base_httpbin_get"].jtl_exact.duration_sec.toFixed(2)} с | Avg: ${byName["01_base_httpbin_get"].summary_csv_row["Average (ms)"]} мс | Median: ${byName["01_base_httpbin_get"].summary_csv_row["Median (ms)"]} мс | Err: ${byName["01_base_httpbin_get"].summary_csv_row["Error %"]}%`,
      rows: baseRows,
      x0: 76,
      y0: 108,
      w: 585,
      h: 410,
      avg: Number(byName["01_base_httpbin_get"].summary_csv_row["Average (ms)"]),
      med: Number(byName["01_base_httpbin_get"].summary_csv_row["Median (ms)"]),
    },
    {
      title: `Вариант 4: GET /get — 25 потоков, ramp-up 2 с, 5 итераций (n=${var4Rows.length})`,
      subtitle: `Длительность: ${byName["05_var4_high_load_get"].jtl_exact.duration_sec.toFixed(2)} с | Avg: ${byName["05_var4_high_load_get"].summary_csv_row["Average (ms)"]} мс | Median: ${byName["05_var4_high_load_get"].summary_csv_row["Median (ms)"]} мс | Err: ${byName["05_var4_high_load_get"].summary_csv_row["Error %"]}%`,
      rows: var4Rows,
      x0: 755,
      y0: 108,
      w: 585,
      h: 410,
      avg: Number(byName["05_var4_high_load_get"].summary_csv_row["Average (ms)"]),
      med: Number(byName["05_var4_high_load_get"].summary_csv_row["Median (ms)"]),
    },
  ];

  // Shared Y scale so visual comparison is honest and direct!
  const globalMaxRt = Math.max(
    ...baseRows.map((r) => r.elapsed),
    ...var4Rows.map((r) => r.elapsed)
  );
  const yMax = Math.ceil((globalMaxRt * 1.1) / 200) * 200;

  let body = "";
  panels.forEach((p, idx) => {
    const t0 = Math.min(...p.rows.map((r) => r.ts));
    const tMaxSec = Math.max(...p.rows.map((r) => (r.ts - t0) / 1000.0));
    const xMax = Math.ceil(tMaxSec * 2) / 2 || 1;
    const xTickCount = idx === 0 ? 5 : 6;

    // Panel background
    body += `<rect x="${p.x0}" y="${p.y0}" width="${p.w}" height="${p.h}" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1"/>`;
    body += `<text x="${p.x0}" y="${p.y0 - 30}" font-size="13.5" font-weight="700" fill="#1F3864">${esc(p.title)}</text>`;
    body += `<text x="${p.x0}" y="${p.y0 - 11}" font-size="11.2" fill="#475569">${esc(p.subtitle)}</text>`;

    // Y grid
    for (let i = 0; i <= 5; i++) {
      const val = (yMax / 5) * i;
      const y = p.y0 + p.h - (val / yMax) * p.h;
      body += `<line x1="${p.x0}" y1="${y}" x2="${p.x0 + p.w}" y2="${y}" stroke="#E2E8F0" stroke-width="1"/>`;
      body += `<text x="${p.x0 - 8}" y="${y + 4}" text-anchor="end" font-size="11.5" fill="#475569">${Math.round(val)}</text>`;
    }

    // X grid
    for (let i = 0; i <= xTickCount; i++) {
      const sec = (xMax / xTickCount) * i;
      const x = p.x0 + (sec / xMax) * p.w;
      body += `<line x1="${x}" y1="${p.y0}" x2="${x}" y2="${p.y0 + p.h}" stroke="#F1F5F9" stroke-width="1"/>`;
      body += `<text x="${x}" y="${p.y0 + p.h + 19}" text-anchor="middle" font-size="11.5" fill="#475569">${sec.toFixed(1)} с</text>`;
    }

    // Reference Avg & Median lines
    const avgY = p.y0 + p.h - (p.avg / yMax) * p.h;
    const medY = p.y0 + p.h - (p.med / yMax) * p.h;
    body += `<line x1="${p.x0}" y1="${avgY.toFixed(1)}" x2="${p.x0 + p.w}" y2="${avgY.toFixed(1)}" stroke="#2F5496" stroke-width="1.4" stroke-dasharray="6 4" opacity="0.8"/>`;
    body += `<line x1="${p.x0}" y1="${medY.toFixed(1)}" x2="${p.x0 + p.w}" y2="${medY.toFixed(1)}" stroke="#059669" stroke-width="1.3" stroke-dasharray="3 3" opacity="0.8"/>`;

    // Line connecting all OK points in chronological order (shows baseline stability + cold TLS spikes)
    const okPts = p.rows
      .filter((r) => r.ok)
      .map((r) => {
        const x = p.x0 + (((r.ts - t0) / 1000.0) / xMax) * p.w;
        const y = p.y0 + p.h - (r.elapsed / yMax) * p.h;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
    if (okPts) {
      body += `<polyline points="${okPts}" fill="none" stroke="#2F5496" stroke-width="1.5" opacity="0.65"/>`;
    }

    // Plot dots: OK (blue), Error 429 (red diamond/circle)
    p.rows.forEach((r) => {
      const x = p.x0 + (((r.ts - t0) / 1000.0) / xMax) * p.w;
      const y = p.y0 + p.h - (r.elapsed / yMax) * p.h;
      if (r.ok) {
        body += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.0" fill="#2563EB" stroke="#FFFFFF" stroke-width="1"/>`;
      } else {
        body += `<rect x="${(x - 4.0).toFixed(1)}" y="${(y - 4.0).toFixed(1)}" width="8.0" height="8.0" transform="rotate(45 ${x.toFixed(1)} ${y.toFixed(1)})" fill="#DC2626" stroke="#FFFFFF" stroke-width="0.9"/>`;
      }
    });

    // Axes
    body += `<line x1="${p.x0}" y1="${p.y0}" x2="${p.x0}" y2="${p.y0 + p.h}" stroke="#64748B" stroke-width="1.3"/>`;
    body += `<line x1="${p.x0}" y1="${p.y0 + p.h}" x2="${p.x0 + p.w}" y2="${p.y0 + p.h}" stroke="#64748B" stroke-width="1.3"/>`;
    body += `<text x="${p.x0 + p.w / 2}" y="${p.y0 + p.h + 40}" text-anchor="middle" font-size="12" font-weight="600" fill="#334155">Время от старта теста (Elapsed Time), с</text>`;
    body += `<text x="${p.x0 - 50}" y="${p.y0 + p.h / 2}" text-anchor="middle" font-size="12" font-weight="600" fill="#334155" transform="rotate(-90 ${p.x0 - 50} ${p.y0 + p.h / 2})">Время отклика, мс</text>`;
  });

  // Shared legend at bottom (two clean lines, zero overlap)
  return `<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { width: 1400px; height: 650px; background: #FFFFFF; font-family: "Segoe UI", Calibri, Arial, sans-serif; overflow: hidden; }
  </style></head><body>
  <svg width="1400" height="650" viewBox="0 0 1400 650" xmlns="http://www.w3.org/2000/svg">
    <rect x="0" y="0" width="1400" height="650" fill="#FFFFFF"/>
    <rect x="16" y="14" width="1368" height="622" rx="10" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>
    <text x="40" y="42" font-size="18.5" font-weight="700" fill="#1F3864">Response Times Over Time: динамика отклика (Базовый 10/10 vs Вариант 4 25/2)</text>
    <text x="1360" y="42" text-anchor="end" font-size="11.5" fill="#64748B">Единая шкала Y • реальные таймстемпы .jtl</text>
    <line x1="40" y1="53" x2="1360" y2="53" stroke="#E2E8F0" stroke-width="1"/>
    ${body}
    <!-- Bottom legend (centered row 1 + explanatory note row 2) -->
    <g transform="translate(76, 588)">
      <circle cx="8" cy="-4" r="4.5" fill="#2563EB" stroke="#FFFFFF" stroke-width="1"/>
      <text x="20" y="0" font-size="12" fill="#334155">HTTP 200 OK (успешный сэмпл)</text>
      <rect x="275" y="-8.5" width="9" height="9" transform="rotate(45 279.5 -4)" fill="#DC2626" stroke="#FFFFFF" stroke-width="0.9"/>
      <text x="293" y="0" font-size="12" fill="#991B1B" font-weight="600">HTTP 429 Too Many Requests (rate-limit)</text>
      <line x1="600" y1="-4" x2="634" y2="-4" stroke="#2F5496" stroke-width="1.8" stroke-dasharray="6 4"/>
      <text x="642" y="0" font-size="12" fill="#334155">Среднее (Average)</text>
      <line x1="815" y1="-4" x2="849" y2="-4" stroke="#059669" stroke-width="1.8" stroke-dasharray="3 3"/>
      <text x="857" y="0" font-size="12" fill="#334155">Медиана (Median)</text>
    </g>
    <text x="76" y="616" font-size="11.2" fill="#64748B">Примечание: периодические пики 550–983 мс в обоих сценариях — «холодные» TCP+TLS рукопожатия при первом запросе каждого нового потока (10 пиков в Base, 25 — в Варианте 4).</text>
  </svg></body></html>`;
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
  const analysis = JSON.parse(fs.readFileSync(path.join(RESULTS_DIR, "all_runs_analysis.json"), "utf8"));
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "lab7-charts-"));
  const aggHtml = path.join(tmpDir, "agg.html");
  const otHtml = path.join(tmpDir, "ot.html");
  fs.writeFileSync(aggHtml, buildAggregateSvg(analysis), "utf8");
  fs.writeFileSync(otHtml, buildOverTimeSvg(analysis), "utf8");

  const proc = spawn(
    CHROME_PATH,
    [
      "--headless=new",
      `--remote-debugging-port=${DEBUG_PORT}`,
      `--user-data-dir=${path.join(tmpDir, "profile")}`,
      "--window-size=1400,640",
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

    const jobs = [
      { html: aggHtml, out: path.join(ASSETS_DIR, "lab7_aggregate_comparison.png"), w: 1400, h: 635 },
      { html: otHtml, out: path.join(ASSETS_DIR, "lab7_response_times_over_time.png"), w: 1400, h: 650 },
    ];

    for (const j of jobs) {
      await cdp.send("Emulation.setDeviceMetricsOverride", {
        width: j.w,
        height: j.h,
        deviceScaleFactor: 2,
        mobile: false,
      });
      const fileUrl = "file:///" + j.html.replace(/\\/g, "/");
      await cdp.send("Page.navigate", { url: fileUrl });
      await sleep(700);
      const shot = await cdp.send("Page.captureScreenshot", {
        format: "png",
        clip: { x: 0, y: 0, width: j.w, height: j.h, scale: 1 },
      });
      fs.writeFileSync(j.out, Buffer.from(shot.data, "base64"));
      console.log(`Saved: ${j.out} (${fs.statSync(j.out).size} bytes)`);
    }
    cdp.close();
  } finally {
    proc.kill();
    await sleep(400);
    try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
