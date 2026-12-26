"""Пересборка отчёта Лабораторной работы №6 из существующих JSON-отчётов Allure."""

from __future__ import annotations

import collections
import json
from pathlib import Path

from docx_mono_builder import (
    add_body_p,
    add_dash_item,
    add_figure,
    add_heading,
    add_numbered_item,
    add_trace_box,
    audit_and_estimate_pages,
    create_mono_document,
)

DOCS_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = DOCS_DIR / "assets"
ROOT_DIR = DOCS_DIR.parent
ALLURE_DIR = ROOT_DIR / "lab4-6-java-autotests" / "target" / "allure-report"
ALLURE_SMOKE_DIR = ROOT_DIR / "lab4-6-java-autotests" / "target" / "allure-report-smoke"
OUT_DOCX = DOCS_DIR / "Кабанов_АА_ММБ-304_Лаб6.docx"


def _load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _fmt_ms(ms: int) -> str:
    return f"{ms:,}".replace(",", " ") + " мс"


def _fmt_sec_ms(ms: int) -> str:
    return f"{ms // 1000}s {ms % 1000}ms"


def _count_steps(steps: list[dict]) -> int:
    total = 0
    for s in steps:
        total += 1 + _count_steps(s.get("steps", []))
    return total


def _load_report_metrics() -> dict:
    summary = _load_json(ALLURE_DIR / "widgets" / "summary.json")
    smoke_summary = _load_json(ALLURE_SMOKE_DIR / "widgets" / "summary.json")
    environment = _load_json(ALLURE_DIR / "widgets" / "environment.json")

    tc_files = sorted((ALLURE_DIR / "data" / "test-cases").glob("*.json"))
    tcs = [_load_json(p) for p in tc_files]

    tag_counter: collections.Counter[str] = collections.Counter()
    for tc in tcs:
        for lbl in tc.get("labels", []):
            if lbl.get("name") == "tag":
                tag_counter[lbl["value"]] += 1

    longest_all = max(tcs, key=lambda x: x.get("time", {}).get("duration", 0))
    longest_passed = max(
        (x for x in tcs if x.get("status") == "passed"),
        key=lambda x: x.get("time", {}).get("duration", 0),
    )

    smoke_tcs = [
        _load_json(p) for p in sorted((ALLURE_SMOKE_DIR / "data" / "test-cases").glob("*.json"))
    ]
    smoke_api = sum(
        1 for tc in smoke_tcs if any(l.get("name") == "tag" and l.get("value") == "api" for l in tc.get("labels", []))
    )
    smoke_ui = sum(
        1 for tc in smoke_tcs if any(l.get("name") == "tag" and l.get("value") == "ui" for l in tc.get("labels", []))
    )

    failed_tc = _load_json(ALLURE_DIR / "data" / "test-cases" / "b61f772f42ce891d.json")
    raw_trace_lines = failed_tc.get("statusTrace", "").splitlines()
    # 6 ключевых строк: AssertionFailedError, buildAndThrow, AssertEquals×2, Assertions.assertEquals, строка теста
    trace_6_lines = [
        raw_trace_lines[0],
        raw_trace_lines[2],
        raw_trace_lines[3],
        raw_trace_lines[4],
        raw_trace_lines[5],
        raw_trace_lines[6],
    ]

    return {
        "stat": summary["statistic"],
        "smoke_stat": smoke_summary["statistic"],
        "smoke_time": smoke_summary["time"],
        "smoke_api": smoke_api,
        "smoke_ui": smoke_ui,
        "env": environment,
        "tags": tag_counter,
        "longest_all": longest_all,
        "longest_passed": longest_passed,
        "failed_tc": failed_tc,
        "trace_6_lines": trace_6_lines,
    }


def _env_value(env_list: list[dict], key: str) -> str:
    for item in env_list:
        if item.get("name") == key and item.get("values"):
            return item["values"][0]
    return ""


def build() -> Path:
    m = _load_report_metrics()
    stat = m["stat"]
    total = stat["total"]
    passed = stat["passed"]
    failed = stat["failed"]
    broken = stat["broken"]
    skipped = stat["skipped"]
    passed_pct = f"{100.0 * passed / total:.1f}".replace(".", ",")
    fail_pct = f"{100.0 * failed / total:.2f}".replace(".", ",")
    broken_pct = f"{100.0 * broken / total:.2f}".replace(".", ",")

    tags = m["tags"]
    la = m["longest_all"]
    la_dur = la["time"]["duration"]
    la_steps = la["testStage"]["steps"]
    la_top_cnt = len(la_steps)
    la_total_cnt = _count_steps(la_steps)

    s0 = la_steps[0]
    s0_inner = s0["steps"][0]
    s0_leaves = s0_inner["steps"]
    s1 = la_steps[1]

    lp = m["longest_passed"]
    lp_dur = lp["time"]["duration"]
    lp_steps = lp["testStage"]["steps"]
    lp_top_cnt = len(lp_steps)
    lp_total_cnt = _count_steps(lp_steps)

    env = m["env"]
    env_count = len(env)
    chrome_major = _env_value(env, "Browser").split(".")[0].replace("Google Chrome ", "Chrome ")
    os_short = _env_value(env, "OS").split(" (")[0]
    jdk_short = "JDK 17" if "17." in _env_value(env, "JDK") else _env_value(env, "JDK")
    junit_short = _env_value(env, "JUnit5").split(" (")[0]

    smoke_stat = m["smoke_stat"]
    smoke_dur = m["smoke_time"]["duration"]

    doc = create_mono_document(
        title="Лабораторная работа №6. Генерация и анализ отчётов (Allure Framework)"
    )

    add_heading(
        doc,
        "Лабораторная работа №6. Генерация и анализ отчётов (Allure Framework)",
        level=1,
    )
    add_body_p(doc, "Кабанов А.А., группа ММБ-304", space_before_pt=0.0, space_after_pt=4.0)

    # Вариант 1
    add_heading(doc, "Вариант 1. Вкладка «Graphs», статистика прогона и теги", level=2)
    add_figure(
        doc,
        ASSETS_DIR / "lab6_var1_graphs.png",
        width_cm=15.5,
        caption="Рис. 1. Вкладка «Graphs» полного отчёта Allure (23 теста)",
        space_before_pt=1.0,
        space_after_pt=3.0,
    )
    add_numbered_item(
        doc,
        1,
        f"Всего в отчёте {total} теста: прошло — {passed} ({passed_pct}%), упало — {failed} "
        f"({fail_pct}%, `AssertionFailedError`), сломалось — {broken} ({broken_pct}%, "
        f"`TimeoutException`), пропущено — {skipped}.",
    )
    add_numbered_item(
        doc,
        2,
        f"В основном прогоне без двух демонстрационных тестов с дефектами проходят все "
        f"{passed} из {passed} теста Лаб. 4 и Лаб. 5.",
    )
    add_numbered_item(
        doc,
        3,
        f"Самый частый тег — `regression` ({tags['regression']} тест); далее идут "
        f"`api` ({tags['api']}), `ui` ({tags['ui']}), `smoke` ({tags['smoke']}), "
        f"`var4` ({tags['var4']}), `var1`, `var2`, `var3` (по {tags['var1']}), "
        f"`defect-demo` ({tags['defect-demo']}), `negative` ({tags['negative']}).",
        space_after_pt=4.0,
    )

    # Вариант 2
    add_heading(doc, "Вариант 2. Самый долгий тест", level=2)
    add_body_p(
        doc,
        f"Самый долгий тест полного отчёта ({total} теста): **{la['name']}**, "
        f"длительность `{_fmt_sec_ms(la_dur)}` ({_fmt_ms(la_dur)}), статус `{la['status']}`. "
        f"Шаги `@Step` прикреплены: {la_top_cnt} верхнего уровня ({la_total_cnt} с вложенными):",
        space_after_pt=2.5,
    )
    add_dash_item(
        doc,
        f"{s0['name']} ({_fmt_ms(s0['time']['duration'])}): "
        f"вход в систему под пользователем `standard_user` ({_fmt_ms(s0_inner['time']['duration'])}).",
    )
    add_dash_item(
        doc,
        f"Вложенные действия авторизации: ввод логина `standard_user` ({_fmt_ms(s0_leaves[0]['time']['duration'])}), "
        f"ввод пароля ({_fmt_ms(s0_leaves[1]['time']['duration'])}), "
        f"клик `Login` ({_fmt_ms(s0_leaves[2]['time']['duration'])}).",
    )
    add_dash_item(
        doc,
        f"{s1['name']} ({_fmt_ms(s1['time']['duration'])}) — завершён со статусом `{s1['status']}`.",
        space_after_pt=3.0,
    )
    add_body_p(
        doc,
        f"Среди {passed} успешного теста самый долгий — **{lp['name']}** "
        f"(`{_fmt_sec_ms(lp_dur)}`, {lp_top_cnt} шага верхнего уровня / {lp_total_cnt} всего: "
        f"авторизация {_fmt_ms(lp_steps[0]['time']['duration'])}, "
        f"добавление `Sauce Labs Backpack` {_fmt_ms(lp_steps[1]['time']['duration'])}, "
        f"переход в корзину {_fmt_ms(lp_steps[2]['time']['duration'])}, "
        f"нажатие `Checkout` {_fmt_ms(lp_steps[3]['time']['duration'])}).",
        space_after_pt=4.0,
    )

    # Вариант 3
    add_heading(doc, "Вариант 3. Сценарий (Suites) по тегам и окружение (Environment)", level=2)
    add_figure(
        doc,
        ASSETS_DIR / "lab6_var3_smoke_suites.png",
        width_cm=15.5,
        caption="Рис. 2. Вкладка «Suites» отчёта по тегу @Tag(\"smoke\") (7 тестов)",
        space_before_pt=1.0,
        space_after_pt=3.0,
    )
    add_body_p(
        doc,
        f"По тегу `@Tag(\"smoke\")` собран `SmokeTagSuite` из {smoke_stat['total']} тестов "
        f"({m['smoke_api']} API и {m['smoke_ui']} UI), все {smoke_stat['passed']} прошли за "
        f"`{_fmt_sec_ms(smoke_dur)}`.",
        space_after_pt=2.5,
    )
    add_body_p(
        doc,
        "По умолчанию раздел `Environment` в Allure пустой, пока в каталог результатов не добавлен "
        "файл параметров стенда.",
        space_after_pt=2.0,
    )
    add_body_p(
        doc,
        f"В данном отчёте он заполнен через `environment.properties` и отображает {env_count} параметров: "
        f"ОС {os_short}, {jdk_short}, Maven {_env_value(env, 'Maven')}, {chrome_major}, "
        f"Selenium {_env_value(env, 'Selenium')}, REST-Assured {_env_value(env, 'REST-Assured')}, "
        f"Jackson {_env_value(env, 'Jackson')}, JUnit {junit_short}, "
        f"Allure Java {_env_value(env, 'Allure.Java')}, AspectJ {_env_value(env, 'AspectJ.Weaver')}, "
        f"Allure CLI {_env_value(env, 'Allure.CLI')}, URL API и UI стендов.",
        space_after_pt=4.0,
    )

    # Вариант 4
    add_heading(doc, "Вариант 4. Анализ упавшего теста по стектрейсу", level=2)
    add_trace_box(doc, m["trace_6_lines"], font_size_pt=9.0, space_after_pt=3.0)
    add_body_p(
        doc,
        "Описание проблемы: в тесте `shouldFailWhenProductsTitleMismatch` шаги авторизации "
        "и открытия страницы каталога завершились без ошибок; на строке 53 проверка "
        "`Assertions.assertEquals` ожидала заголовок `'Catalog'`, однако фактически на странице "
        "отображается `'Products'`.",
        space_after_pt=2.5,
    )
    add_body_p(
        doc,
        "Возможная причина: в данном демонстрационном тесте неверное ожидание `'Catalog'` задано "
        "намеренно для получения статуса `Failed` (категория `Product defects`); в рабочем проекте "
        "подобный сбой возникает при изменении текста заголовка на фронтенде либо при "
        "рассинхронизации проверки с обновлёнными требованиями.",
        space_after_pt=0.0,
    )

    doc.save(str(OUT_DOCX))
    return OUT_DOCX


if __name__ == "__main__":
    out_path = build()
    audit_and_estimate_pages(out_path)
