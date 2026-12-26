#!/usr/bin/env python3
"""Validate JMeter JMX plans, check logs, and export Summary Report CSVs + analytics JSON."""

from __future__ import annotations

import csv
import json
import math
import statistics
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"

PLANS = [
    ("01_base_httpbin_get", "GET /get", 10, 10, 5),
    ("02_var1_delay_1", "GET /delay/1", 10, 10, 5),
    ("03_var2_status_500", "GET /status/500", 10, 10, 5),
    ("04_var3_bytes_1024", "GET /bytes/1024", 10, 10, 5),
    ("05_var4_high_load_get", "GET /get", 25, 2, 5),
]

CSV_COLUMNS = [
    "Label",
    "Samples",
    "Average (ms)",
    "Median (ms)",
    "90% Line (ms)",
    "Min (ms)",
    "Max (ms)",
    "Std. Dev.",
    "Error %",
    "Throughput (req/s)",
    "Received KB/sec",
    "Sent KB/sec",
    "Avg. Bytes",
    "Total Received Bytes",
]


def inspect_jmx(path: Path) -> dict:
    tree = ET.parse(path)
    root = tree.getroot()
    tg = root.find(".//ThreadGroup")
    hs = root.find(".//HTTPSamplerProxy")
    rcs = root.findall(".//ResultCollector")
    guis = [rc.attrib.get("guiclass", "") for rc in rcs]

    def sp(el, name):
        if el is None:
            return None
        node = el.find(f".//*[@name='{name}']")
        return node.text if node is not None else None

    return {
        "file": path.name,
        "jmeter_attr": root.attrib.get("jmeter"),
        "has_thread_group": tg is not None,
        "threads": sp(tg, "ThreadGroup.num_threads"),
        "ramp_time": sp(tg, "ThreadGroup.ramp_time"),
        "loops": sp(tg, "LoopController.loops"),
        "has_http_sampler": hs is not None,
        "protocol": sp(hs, "HTTPSampler.protocol"),
        "domain": sp(hs, "HTTPSampler.domain"),
        "port": sp(hs, "HTTPSampler.port"),
        "path": sp(hs, "HTTPSampler.path"),
        "method": sp(hs, "HTTPSampler.method"),
        "follow_redirects": sp(hs, "HTTPSampler.follow_redirects"),
        "use_keepalive": sp(hs, "HTTPSampler.use_keepalive"),
        "connect_timeout": sp(hs, "HTTPSampler.connect_timeout"),
        "response_timeout": sp(hs, "HTTPSampler.response_timeout"),
        "listeners": guis,
        "has_view_results_tree": "ViewResultsFullVisualizer" in guis,
        "has_summary_report": "SummaryReport" in guis,
        "has_aggregate_graph": "StatGraphVisualizer" in guis,
    }


def inspect_log(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    error_lines = [
        ln
        for ln in lines
        if any(tok in ln for tok in (" ERROR ", "FATAL", "Exception", "Could not open", "Error in NonGUIDriver"))
    ]
    parse_errors = [
        ln
        for ln in lines
        if any(
            tok in ln
            for tok in ("Error parsing", "ConversionException", "SAXParseException", "Problem loading XML", "CannotResolveClassException")
        )
    ]
    return {
        "log_file": path.name,
        "total_lines": len(lines),
        "parse_errors": parse_errors,
        "error_lines": error_lines[:20],
        "error_count": len(error_lines),
    }


def parse_jtl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def percentile_nearest_rank(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    rank = max(1, math.ceil((pct / 100.0) * len(sorted_vals)))
    return float(sorted_vals[min(rank - 1, len(sorted_vals) - 1)])


def main() -> None:
    report = {"plans": [], "summary": {}}

    for name, expected_label, threads, ramp, loops in PLANS:
        jmx_path = BASE_DIR / f"{name}.jmx"
        jtl_path = RESULTS_DIR / f"{name}.jtl"
        log_path = RESULTS_DIR / f"{name}.log"
        stats_path = RESULTS_DIR / f"{name}_dashboard" / "statistics.json"
        out_csv = RESULTS_DIR / f"{name}_summary.csv"

        jmx_info = inspect_jmx(jmx_path)
        log_info = inspect_log(log_path)
        rows = parse_jtl(jtl_path)
        stats_json = json.loads(stats_path.read_text(encoding="utf-8"))

        # Identify sampler label key from statistics.json
        label_key = expected_label if expected_label in stats_json else next(k for k in stats_json if k != "Total")
        st = stats_json[label_key]

        elapsed_list = [float(r["elapsed"]) for r in rows]
        elapsed_sorted = sorted(elapsed_list)
        bytes_list = [int(r["bytes"]) for r in rows]
        sent_bytes_list = [int(r["sentBytes"]) for r in rows]
        latency_list = [float(r["Latency"]) for r in rows]
        connect_list = [float(r["Connect"]) for r in rows]
        ts_start = min(int(r["timeStamp"]) for r in rows)
        ts_end = max(int(r["timeStamp"]) + int(r["elapsed"]) for r in rows)
        duration_sec = (ts_end - ts_start) / 1000.0 if ts_end > ts_start else 0.0

        total_recv_bytes = sum(bytes_list)
        total_sent_bytes = sum(sent_bytes_list)
        samples = len(rows)
        errors = sum(1 for r in rows if r["success"].strip().lower() != "true")
        codes = Counter(f"{r['responseCode']} {r['responseMessage']}" for r in rows)
        resp_codes_only = Counter(r["responseCode"] for r in rows)
        # Population std dev matches JMeter Summary Report's StatCalculator
        mean_val = statistics.fmean(elapsed_list)
        std_dev = statistics.pstdev(elapsed_list)
        median_val = statistics.median(elapsed_list)
        p90_jtl = percentile_nearest_rank(elapsed_sorted, 90)
        p95_jtl = percentile_nearest_rank(elapsed_sorted, 95)
        p99_jtl = percentile_nearest_rank(elapsed_sorted, 99)

        # JMeter Summary Report / Dashboard values (prefer statistics.json for exact Dashboard parity)
        avg_ms = round(float(st["meanResTime"]), 2)
        med_ms = round(float(st["medianResTime"]), 2)
        p90_ms = round(float(st["pct1ResTime"]), 2)
        min_ms = round(float(st["minResTime"]), 2)
        max_ms = round(float(st["maxResTime"]), 2)
        err_pct = round(float(st["errorPct"]), 2)
        throughput = round(float(st["throughput"]), 4)
        recv_kb_s = round(float(st["receivedKBytesPerSec"]), 4)
        sent_kb_s = round(float(st["sentKBytesPerSec"]), 4)
        avg_bytes = round(total_recv_bytes / samples, 2)

        # Verify consistency with JTL-derived throughput
        thr_jtl = samples / duration_sec if duration_sec > 0 else 0.0
        recv_kb_s_jtl = (total_recv_bytes / 1024.0) / duration_sec if duration_sec > 0 else 0.0
        sent_kb_s_jtl = (total_sent_bytes / 1024.0) / duration_sec if duration_sec > 0 else 0.0

        summary_row = {
            "Label": label_key,
            "Samples": int(st["sampleCount"]),
            "Average (ms)": f"{avg_ms:.2f}",
            "Median (ms)": f"{med_ms:.2f}",
            "90% Line (ms)": f"{p90_ms:.2f}",
            "Min (ms)": f"{min_ms:.0f}" if min_ms.is_integer() else f"{min_ms:.2f}",
            "Max (ms)": f"{max_ms:.0f}" if max_ms.is_integer() else f"{max_ms:.2f}",
            "Std. Dev.": f"{std_dev:.2f}",
            "Error %": f"{err_pct:.2f}",
            "Throughput (req/s)": f"{throughput:.2f}",
            "Received KB/sec": f"{recv_kb_s:.2f}",
            "Sent KB/sec": f"{sent_kb_s:.2f}",
            "Avg. Bytes": f"{avg_bytes:.2f}",
            "Total Received Bytes": str(total_recv_bytes),
        }

        with out_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerow(summary_row)

        # Thread concurrency check from JTL (Little's Law: L = lambda * W)
        w_sec = mean_val / 1000.0
        little_L = throughput * w_sec
        # Also compute time-averaged actual active concurrency across [ts_start, ts_end]
        intervals = [(int(r["timeStamp"]), int(r["timeStamp"]) + int(r["elapsed"])) for r in rows]
        total_busy_ms = sum(e - s for s, e in intervals)
        actual_avg_in_flight = total_busy_ms / (ts_end - ts_start) if ts_end > ts_start else 0.0
        max_threads_jtl = max(int(r["allThreads"]) for r in rows)

        # Compute body bytes heuristic for /bytes/1024 vs headers
        connect_nonzero = [c for c in connect_list if c > 0]
        body_bytes_info = {
            "unique_recv_bytes": sorted(Counter(bytes_list).items()),
            "total_sent_bytes": total_sent_bytes,
            "avg_sent_bytes": round(total_sent_bytes / samples, 2),
        }

        entry = {
            "name": name,
            "config": {"threads": threads, "ramp_up_s": ramp, "loops": loops, "expected_samples": threads * loops},
            "jmx": jmx_info,
            "log": log_info,
            "csv_path": str(out_csv),
            "statistics_json_row": st,
            "summary_csv_row": summary_row,
            "jtl_exact": {
                "samples": samples,
                "errors": errors,
                "error_pct": round(errors / samples * 100.0, 2),
                "ts_start_ms": ts_start,
                "ts_end_ms": ts_end,
                "duration_sec": round(duration_sec, 3),
                "mean_ms": round(mean_val, 2),
                "median_ms": round(median_val, 2),
                "p90_ms": round(p90_jtl, 2),
                "p95_ms": round(p95_jtl, 2),
                "p99_ms": round(p99_jtl, 2),
                "min_ms": int(min(elapsed_list)),
                "max_ms": int(max(elapsed_list)),
                "std_dev_pop_ms": round(std_dev, 2),
                "throughput_jtl_rps": round(thr_jtl, 4),
                "recv_kb_s_jtl": round(recv_kb_s_jtl, 4),
                "sent_kb_s_jtl": round(sent_kb_s_jtl, 4),
                "total_recv_bytes": total_recv_bytes,
                "total_sent_bytes": total_sent_bytes,
                "avg_latency_ms": round(statistics.fmean(latency_list), 2),
                "median_latency_ms": round(statistics.median(latency_list), 2),
                "avg_connect_ms_all": round(statistics.fmean(connect_list), 2),
                "connect_nonzero_count": len(connect_nonzero),
                "avg_connect_ms_nonzero": round(statistics.fmean(connect_nonzero), 2) if connect_nonzero else 0.0,
                "max_connect_ms": int(max(connect_list)),
                "response_codes": dict(codes),
                "response_codes_short": dict(resp_codes_only),
                "max_all_threads": max_threads_jtl,
                "little_law_W_sec": round(w_sec, 4),
                "little_law_L": round(little_L, 4),
                "actual_avg_in_flight": round(actual_avg_in_flight, 4),
                "body_bytes_info": body_bytes_info,
            },
        }
        report["plans"].append(entry)

    out_json = RESULTS_DIR / "all_runs_analysis.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {out_json}")
    print("\n=== SUMMARY ===")
    for p in report["plans"]:
        j = p["jtl_exact"]
        row = p["summary_csv_row"]
        print(
            f"{p['name']:22s} | n={row['Samples']:>3} | avg={row['Average (ms)']:>7} | "
            f"med={row['Median (ms)']:>7} | p90={row['90% Line (ms)']:>7} | min={row['Min (ms)']:>4} | "
            f"max={row['Max (ms)']:>5} | err={row['Error %']:>6}% | thr={row['Throughput (req/s)']:>5} rps | "
            f"dur={j['duration_sec']:>6}s | recv={j['total_recv_bytes']:>6} B | codes={j['response_codes_short']} | "
            f"parse_err={len(p['log']['parse_errors'])}, log_err={p['log']['error_count']}"
        )


if __name__ == "__main__":
    main()
