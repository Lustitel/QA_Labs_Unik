"""Пересборка отчёта Лабораторной работы №7 в строгом монохромном стиле."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from PIL import Image

from docx_mono_builder import (
    add_body_p,
    add_figure,
    add_heading,
    add_mono_table,
    audit_and_estimate_pages,
    create_mono_document,
)

SOURCES_DIR = Path(__file__).resolve().parent
DOCS_DIR = SOURCES_DIR.parent
ASSETS_DIR = DOCS_DIR / "assets"
ROOT_DIR = DOCS_DIR.parent
RESULTS_DIR = ROOT_DIR / "lab7-jmeter" / "results"
OUT_DOCX = DOCS_DIR / "Кабанов_АА_ММБ-304_Лаб7.docx"

JMETER_IMG_WIDTH_CM = 17.5


def _fmt_ru(val: float, digits: int = 2) -> str:
    return f"{val:.{digits}f}".replace(".", ",")


def _fmt_int_ru(val: int | float) -> str:
    return f"{int(round(val)):,}".replace(",", " ")


def _fmt_delta(base: float, cur: float) -> str:
    if base == 0:
        return "—"
    pct = (cur / base - 1.0) * 100.0
    sign = "+" if pct > 0 else ""
    return f"{sign}{pct:.1f}%".replace(".", ",")


def _load_plan(all_data: dict, name: str) -> dict:
    for p in all_data["plans"]:
        if p["name"] == name:
            return p
    raise KeyError(f"Не найден план {name}")


def _img_info(path: Path) -> str:
    with Image.open(path) as im:
        w, h = im.size
    h_cm = JMETER_IMG_WIDTH_CM * h / w
    return f"{path.name}: {w}×{h} px, H@{JMETER_IMG_WIDTH_CM:.1f} см = {h_cm:.2f} см"


def build() -> Path:
    all_data = json.loads((RESULTS_DIR / "all_runs_analysis.json").read_text(encoding="utf-8"))
    chrome_data = json.loads((RESULTS_DIR / "chrome_5tabs_metrics.json").read_text(encoding="utf-8"))

    base = _load_plan(all_data, "01_base_httpbin_get")
    v1 = _load_plan(all_data, "02_var1_delay_1")
    v2 = _load_plan(all_data, "03_var2_status_500")
    v3 = _load_plan(all_data, "04_var3_bytes_1024")
    v4 = _load_plan(all_data, "05_var4_high_load_get")

    b_s, b_j = base["statistics_json_row"], base["jtl_exact"]
    v1_s, v1_j = v1["statistics_json_row"], v1["jtl_exact"]
    v2_s, v2_j = v2["statistics_json_row"], v2["jtl_exact"]
    v3_s, v3_j = v3["statistics_json_row"], v3["jtl_exact"]
    v4_s, v4_j = v4["statistics_json_row"], v4["jtl_exact"]

    # Точное среднее по 48 ответам 200 OK в Варианте 1
    with (RESULTS_DIR / "02_var1_delay_1.jtl").open("r", encoding="utf-8") as f:
        v1_ok = [int(r["elapsed"]) for r in csv.DictReader(f) if r["responseCode"] == "200"]
    v1_ok_mean = sum(v1_ok) / len(v1_ok)

    # Goodput для Варианта 3 и Варианта 4
    v3_ok_cnt = v3_j["response_codes_short"]["200"]
    v3_429_cnt = v3_j["response_codes_short"]["429"]
    v3_goodput = v3_ok_cnt / v3_j["duration_sec"]
    v3_payload = v3_ok_cnt * 1024
    v3_hdr_200 = v3_ok_cnt * (1338 - 1024)
    v3_429_bytes = v3_429_cnt * 566
    v3_total_b = v3_payload + v3_hdr_200 + v3_429_bytes

    b_goodput = b_j["response_codes_short"]["200"] / b_j["duration_sec"]
    v4_ok_cnt = v4_j["response_codes_short"]["200"]
    v4_429_cnt = v4_j["response_codes_short"]["429"]
    v4_goodput = v4_ok_cnt / v4_j["duration_sec"]

    # Метрики Chrome (5 вкладок, одновременное обновление)
    tabs = chrome_data["simultaneous_reload_tabs"]
    ch_wall = chrome_data["simultaneous_reload_wall_ms"]
    ch_t1_load = tabs[0]["load_event_total_ms"]
    ch_t5_load = tabs[4]["load_event_total_ms"]
    ch_avg_ttfb = sum(t["ttfb_ms"] for t in tabs) / len(tabs)
    ch_avg_dom = sum(t["dom_render_ms"] for t in tabs) / len(tabs)
    ch_transfer = tabs[0]["transferSize"]
    ch_step = (tabs[4]["requestStart"] - tabs[0]["requestStart"]) / 4.0

    doc = create_mono_document(
        title="Лабораторная работа №7. Нагрузочное тестирование в Apache JMeter"
    )

    add_heading(doc, "Лабораторная работа №7. Нагрузочное тестирование в Apache JMeter", level=1)
    add_body_p(doc, "Кабанов А.А., группа ММБ-304", space_before_pt=0.0, space_after_pt=4.0)

    # ------------------------------------------------------------------
    # Часть 1
    # ------------------------------------------------------------------
    add_heading(doc, "Часть 1. Базовый нагрузочный тест (GET https://httpbin.org/get)", level=2)
    add_body_p(
        doc,
        "Настроен Test Plan в Apache JMeter 5.6.3 (`Threads = 10`, `Ramp-up = 10 с`, `Loop Count = 5`, "
        "итого 50 запросов; добавлены `HTTP Request`, `View Results Tree`, `Summary Report`, `Aggregate Graph`). "
        f"Все {b_s['sampleCount']} запросов вернули `HTTP 200 OK` (`0%` ошибок) за `{_fmt_ru(b_j['duration_sec'])} с`; "
        f"превышение среднего (`{_fmt_ru(b_s['meanResTime'])} мс`) над медианой (`{_fmt_ru(b_s['medianResTime'])} мс`) "
        f"вызвано {b_j['connect_nonzero_count']} первыми «холодными» TCP+TLS соединениями "
        f"(`Connect` ~`{_fmt_int_ru(b_j['avg_connect_ms_nonzero'])} мс`), тогда как 40 keep-alive запросов укладывались в `180–188 мс`.",
        size_pt=10.0,
        space_after_pt=2.5,
    )
    add_mono_table(
        doc,
        ["Samples", "Average, мс", "Median, мс", "P90, мс", "Min / Max, мс", "Error %", "Throughput, req/s", "Recv KB/s", "Avg. Bytes"],
        [[
            str(b_s["sampleCount"]),
            _fmt_ru(b_s["meanResTime"]),
            _fmt_ru(b_s["medianResTime"]),
            _fmt_ru(b_s["pct1ResTime"]),
            f"{int(b_s['minResTime'])} / {int(b_s['maxResTime'])}",
            f"{_fmt_ru(b_s['errorPct'])}%",
            _fmt_ru(b_s["throughput"]),
            _fmt_ru(b_s["receivedKBytesPerSec"]),
            f"{int(b_j['total_recv_bytes'] // b_s['sampleCount'])}",
        ]],
        [1.6, 2.0, 1.9, 1.7, 2.3, 1.6, 2.8, 2.0, 2.1],
        alignments=[WD_ALIGN_PARAGRAPH.CENTER] * 9,
        font_size_pt=8.5,
        space_after_pt=1.0,
    )
    add_body_p(
        doc,
        "Примечание: в GUI JMeter дробный `Average` усекается вниз до целого (`264 мс`).",
        size_pt=8.5,
        italic=True,
        space_after_pt=2.0,
    )
    img_sum = ASSETS_DIR / "lab7_jmeter_summary_base.png"
    add_figure(
        doc,
        img_sum,
        width_cm=JMETER_IMG_WIDTH_CM,
        caption="Рис. 1. Панель Summary Report в Apache JMeter 5.6.3 (базовый прогон, 50 запросов)",
        space_before_pt=1.0,
        space_after_pt=3.0,
    )

    # ------------------------------------------------------------------
    # Часть 2
    # ------------------------------------------------------------------
    add_heading(doc, "Часть 2. Сравнение 5 вкладок браузера с метриками JMeter", level=2)
    add_body_p(
        doc,
        f"При одновременном обновлении 5 вкладок Chrome с `https://httpbin.org/get` первая вкладка откликается "
        f"почти мгновенно (`{_fmt_ru(ch_t1_load, 1)} мс`), а пятая завершается за `{_fmt_ru(ch_t5_load, 1)} мс` "
        f"(общее время `{ch_wall} мс`), что ощущается как лёгкая задержка без зависаний. "
        f"Чистое сетевое время TTFB (`{_fmt_ru(ch_avg_ttfb, 1)} мс`) совпало с «тёплой» медианой JMeter "
        f"(`{_fmt_ru(b_s['medianResTime'], 1)} мс`), но в браузере добавились три фактора: последовательная очередь "
        f"запросов с шагом ~`{_fmt_int_ru(ch_step)} мс` из-за блокировки HTTP-кэша на один и тот же GET-URL, "
        f"~`{_fmt_int_ru(ch_avg_dom)} мс` на рендеринг DOM и больший объём ответа (`{ch_transfer} Б` против `514 Б`) "
        f"из-за браузерных заголовков.",
        size_pt=10.0,
        space_after_pt=2.5,
    )
    add_mono_table(
        doc,
        ["Параметр", "Chrome (5 вкладок)", "JMeter (10 / 10 / 5)"],
        [
            ["Сетевой TTFB / медиана", f"{_fmt_ru(ch_avg_ttfb, 1)} мс (HTTP/2, keep-alive)", f"{_fmt_ru(b_s['medianResTime'], 1)} мс (HTTP/1.1, keep-alive)"],
            ["Полное время загрузки", f"1-я: {_fmt_ru(ch_t1_load, 1)} мс; 5-я: {_fmt_ru(ch_t5_load, 1)} мс (всего {ch_wall} мс)", f"Average: {_fmt_ru(b_s['meanResTime'])} мс; всего {_fmt_ru(b_j['duration_sec'])} с"],
            ["Накладные расходы", f"Очередь кэша ~{_fmt_int_ru(ch_step)} мс/вкл.; DOM ~{_fmt_int_ru(ch_avg_dom)} мс", f"10 «холодных» TLS-сессий (~{_fmt_int_ru(b_j['avg_connect_ms_nonzero'])} мс); без DOM"],
            ["Объём ответа", f"{ch_transfer} Б (браузерные заголовки)", "514 Б (минимальные заголовки JMeter)"],
        ],
        [4.5, 6.9, 6.6],
        font_size_pt=8.5,
        space_after_pt=3.0,
    )

    # ------------------------------------------------------------------
    # Вариант 1
    # ------------------------------------------------------------------
    add_heading(doc, "Вариант 1. Искусственная задержка (GET /delay/1)", level=2)
    add_body_p(
        doc,
        f"По данным `.jtl`: `Average = {_fmt_ru(v1_s['meanResTime'])} мс`, `Median = {_fmt_ru(v1_s['medianResTime'])} мс` "
        f"(`{v1_j['response_codes_short']['200']}×200`, `{v1_j['response_codes_short']['429']}×429`, "
        f"`Error = {_fmt_ru(v1_s['errorPct'])}%`, `Throughput = {_fmt_ru(v1_s['throughput'])} req/s`). "
        f"Время не совпадает ровно с 1 с, а превышает её примерно на `183 мс` по медиане и `228 мс` по среднему — "
        f"к серверной паузе `1 000 мс` добавляются сетевой RTT (~`183 мс`) и «холодные» TLS-рукопожатия "
        f"(~`{_fmt_int_ru(v1_j['avg_connect_ms_nonzero'])} мс`; без двух мгновенных ответов `429` среднее по `200 OK` "
        f"составило `{_fmt_ru(v1_ok_mean)} мс`).",
        size_pt=10.0,
        space_after_pt=3.0,
    )

    # ------------------------------------------------------------------
    # Вариант 2
    # ------------------------------------------------------------------
    add_heading(doc, "Вариант 2. Серверная ошибка (GET /status/500)", level=2)
    add_body_p(
        doc,
        f"Тест показал **{_fmt_ru(v2_s['errorPct'])}% ошибок** (`{v2_j['errors']}` из `{v2_s['sampleCount']}` запросов "
        f"вернули `HTTP 500 Internal Server Error`; `Average = {_fmt_ru(v2_s['meanResTime'])} мс`, "
        f"`Median = {_fmt_ru(v2_s['medianResTime'])} мс`, `Throughput = {_fmt_ru(v2_s['throughput'])} req/s`, "
        f"`{_fmt_int_ru(v2_j['total_recv_bytes'])} Б` — только заголовки без тела). "
        "Результат соответствует ожиданиям, поскольку JMeter по умолчанию считает успешными только коды `2xx`/`3xx`, "
        "а все `4xx`/`5xx` относит к ошибкам.",
        size_pt=10.0,
        space_after_pt=3.0,
    )

    # ------------------------------------------------------------------
    # Вариант 3
    # ------------------------------------------------------------------
    add_heading(doc, "Вариант 3. Передача данных (GET /bytes/1024)", level=2)
    add_body_p(
        doc,
        f"Достигнут общий `Throughput = {_fmt_ru(v3_s['throughput'])} req/s` (`{_fmt_ru(v3_s['receivedKBytesPerSec'])} КиБ/с` "
        f"входящего трафика), однако из-за внешнего rate-limiting на публичном `httpbin.org` успешно прошли "
        f"`{v3_ok_cnt}` запросов (`200 OK`, полезный goodput `{_fmt_ru(v3_goodput)} req/s`), а `{v3_429_cnt}` получили "
        f"`HTTP 429` (`{_fmt_ru(v3_s['errorPct'])}%` ошибок). Теоретический чистый payload для 50 успешных запросов "
        f"составляет `50 × 1024 = 51 200 Б` (`50,00 КиБ`); фактически получено `{_fmt_int_ru(v3_total_b)} Б` "
        f"(`{_fmt_ru(v3_total_b / 1024)} КиБ`) полного HTTP-трафика: `{_fmt_int_ru(v3_payload)} Б` полезного бинарного тела "
        f"(`{v3_ok_cnt}×1024`) + `{_fmt_int_ru(v3_hdr_200)} Б` заголовков `200 OK` (`{v3_ok_cnt}×314`) + "
        f"`{_fmt_int_ru(v3_429_bytes)} Б` ответов `429` (`{v3_429_cnt}×566`).",
        size_pt=10.0,
        space_after_pt=3.0,
    )

    # ------------------------------------------------------------------
    # Вариант 4
    # ------------------------------------------------------------------
    add_heading(doc, "Вариант 4. Повышенная нагрузка (Threads = 25, Ramp-up = 2 с)", level=2)
    cmp_rows = [
        ["Samples", str(b_s["sampleCount"]), str(v4_s["sampleCount"]), _fmt_delta(b_s["sampleCount"], v4_s["sampleCount"])],
        ["Average, мс", _fmt_ru(b_s["meanResTime"]), _fmt_ru(v4_s["meanResTime"]), _fmt_delta(b_s["meanResTime"], v4_s["meanResTime"])],
        ["Median, мс", _fmt_ru(b_s["medianResTime"]), _fmt_ru(v4_s["medianResTime"]), _fmt_delta(b_s["medianResTime"], v4_s["medianResTime"])],
        ["P95, мс", _fmt_ru(b_s["pct2ResTime"]), _fmt_ru(v4_s["pct2ResTime"]), _fmt_delta(b_s["pct2ResTime"], v4_s["pct2ResTime"])],
        ["Max, мс", str(int(b_s["maxResTime"])), str(int(v4_s["maxResTime"])), _fmt_delta(b_s["maxResTime"], v4_s["maxResTime"])],
        ["Error %", f"{_fmt_ru(b_s['errorPct'])}%", f"{_fmt_ru(v4_s['errorPct'])}%", f"+{_fmt_ru(v4_s['errorPct'])} п.п."],
        ["Throughput общий, req/s", _fmt_ru(b_s["throughput"]), _fmt_ru(v4_s["throughput"]), _fmt_delta(b_s["throughput"], v4_s["throughput"])],
        ["Goodput 200 OK, req/s", _fmt_ru(b_goodput), _fmt_ru(v4_goodput), _fmt_delta(b_goodput, v4_goodput)],
        ["Total Bytes, Б", _fmt_int_ru(b_j["total_recv_bytes"]), _fmt_int_ru(v4_j["total_recv_bytes"]), _fmt_delta(b_j["total_recv_bytes"], v4_j["total_recv_bytes"])],
    ]
    add_mono_table(
        doc,
        ["Метрика", "Базовый (10/10/5)", "Вариант 4 (25/2/5)", "Дельта"],
        cmp_rows,
        [5.4, 4.3, 4.5, 3.8],
        alignments=[
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.CENTER,
        ],
        font_size_pt=8.5,
        space_after_pt=2.5,
    )

    img_cmp = ASSETS_DIR / "lab7_jmeter_aggregate_compare.png"
    add_figure(
        doc,
        img_cmp,
        width_cm=JMETER_IMG_WIDTH_CM,
        caption="Рис. 2. Панель Aggregate Graph в Apache JMeter 5.6.3 (сравнение базового прогона и Варианта 4)",
        space_before_pt=1.0,
        space_after_pt=3.0,
    )
    add_body_p(
        doc,
        f"При сжатии Ramp-up в 5 раз и росте потоков до 25 номинальный `Throughput` вырос в "
        f"`{_fmt_ru(v4_s['throughput'] / b_s['throughput'], 1)}` раза (`{_fmt_ru(b_s['throughput'])} → {_fmt_ru(v4_s['throughput'])} req/s`), "
        f"но полезный goodput составил `{_fmt_ru(v4_goodput)} req/s` (`{_fmt_delta(b_goodput, v4_goodput)}`), "
        f"так как `{v4_429_cnt}` из `{v4_s['sampleCount']}` запросов (`{_fmt_ru(v4_s['errorPct'])}%`) упёрлись в `HTTP 429` "
        f"rate-limit на внешнем сервисе. Медиана осталась на уровне `{int(v4_s['medianResTime'])} мс`, а хвосты `P95` "
        f"(`{_fmt_delta(b_s['pct2ResTime'], v4_s['pct2ResTime'])}`) и `Max` (`{_fmt_delta(b_s['maxResTime'], v4_s['maxResTime'])}`) "
        "выросли из-за одновременного старта 25 TLS-сессий — производительность нельзя оценивать по одному RPS или медиане "
        "без `Error %` и верхних перцентилей.",
        size_pt=10.0,
        space_after_pt=0.0,
    )

    doc.save(str(OUT_DOCX))

    print("=== СКРИНШОТЫ JMETER GUI ===")
    for p in (img_sum, img_cmp):
        print(f"  {_img_info(p)}")

    return OUT_DOCX


if __name__ == "__main__":
    out = build()
    audit_and_estimate_pages(out)
