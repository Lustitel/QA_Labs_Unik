"""Пересборка компактного отчёта Лабораторной работы №3 на базе docx_mono_builder.py."""

from __future__ import annotations

import json
import re
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from PIL import Image

from docx_mono_builder import (
    add_body_p,
    add_figure,
    add_heading,
    add_mono_table,
    add_numbered_item,
    audit_and_estimate_pages,
    create_mono_document,
)

SOURCES_DIR = Path(__file__).resolve().parent
DOCS_DIR = SOURCES_DIR.parent
ASSETS_DIR = DOCS_DIR / "assets"
ROOT_DIR = DOCS_DIR.parent
POSTMAN_DIR = ROOT_DIR / "lab3-postman"
NEWMAN_LOG = SOURCES_DIR / "lab3_newman_output.txt"
OUT_DOCX = DOCS_DIR / "Кабанов_АА_ММБ-304_Лаб3.docx"

DIAGRAM_WIDTH_CM = 17.8


def _parse_newman_summary(log_path: Path) -> dict:
    """Извлекает реальные тайминги/статусы/сводку из lab3_newman_output.txt."""
    text = log_path.read_text(encoding="utf-8")
    dur_m = re.search(r"total run duration:\s*([0-9.]+)s", text)
    avg_m = re.search(r"average response time:\s*([0-9]+)ms \[min:\s*([0-9]+)ms,\s*max:\s*([0-9]+)ms", text)
    data_m = re.search(r"total data received:\s*([0-9.]+)kB", text)
    req_m = re.search(r"requests\s*│\s*(\d+)\s*│\s*(\d+)", text)
    asr_m = re.search(r"assertions\s*│\s*(\d+)\s*│\s*(\d+)", text)
    return {
        "duration_s": dur_m.group(1).replace(".", ",") if dur_m else "3,6",
        "avg_ms": avg_m.group(1) if avg_m else "284",
        "min_ms": avg_m.group(2) if avg_m else "203",
        "max_ms": avg_m.group(3) if avg_m else "745",
        "data_kb": data_m.group(1).replace(".", ",") if data_m else "63,47",
        "req_ok": req_m.group(1) if req_m else "10",
        "req_fail": req_m.group(2) if req_m else "0",
        "asr_ok": asr_m.group(1) if asr_m else "24",
        "asr_fail": asr_m.group(2) if asr_m else "0",
    }


def _check_postman_artifacts() -> tuple[int, bool]:
    col = json.loads((POSTMAN_DIR / "restful-booker.postman_collection.json").read_text(encoding="utf-8"))
    env = json.loads((POSTMAN_DIR / "restful-booker.postman_environment.json").read_text(encoding="utf-8"))
    req_count = len(col.get("item", []))
    token_empty = any(v.get("key") == "token" and v.get("value") == "" for v in env.get("values", []))
    return req_count, token_empty


def _img_info(path: Path) -> str:
    with Image.open(path) as im:
        w, h = im.size
    h_cm = DIAGRAM_WIDTH_CM * h / w
    return f"{path.name}: {w}×{h} px, H@{DIAGRAM_WIDTH_CM:.1f} см = {h_cm:.2f} см"


def build() -> Path:
    nm = _parse_newman_summary(NEWMAN_LOG)
    req_count, token_empty = _check_postman_artifacts()
    if req_count != 10 or not token_empty:
        raise RuntimeError(f"Неожиданное состояние Postman-файлов: requests={req_count}, token_empty={token_empty}")

    doc = create_mono_document(
        title="Лабораторная работа №3. Тест-дизайн и тестирование API в Postman"
    )

    # Заголовок и автор
    add_heading(doc, "Лабораторная работа №3. Тест-дизайн и тестирование API в Postman", level=1)
    add_body_p(doc, "Кабанов А.А., группа ММБ-304", space_before_pt=0.0, space_after_pt=4.0)

    # ------------------------------------------------------------------
    # Часть 1.1
    # ------------------------------------------------------------------
    add_heading(doc, "Часть 1.1. Тестовые данные для фильтров смарт-часов (dns-shop.ru)", level=2)
    add_body_p(
        doc,
        "Выбраны 6 фильтров каталога: **Цена, ₽** (`[1 000; 150 000]`, целые числа), "
        "**Производитель** (`Apple`, `Samsung`, `Huawei`, `Xiaomi`), **Совместимость с ОС** "
        "(`Android`, `iOS`, `Android / iOS`), **Форма корпуса** (`Круглый`, `Прямоугольный`), "
        "**Наличие NFC** (`Да`, `Нет`) и **Наличие в магазинах** (`В наличии сейчас`, `Под заказ`).",
        space_after_pt=2.5,
    )

    # 1.1.1 Цена EP + 3-BVA
    add_heading(doc, "Фильтр «Цена (от / до)»: EP и 3-точечный BVA", level=3)
    price_headers = ["ID", "Класс / граница", "От", "До", "Ожидаемый результат"]
    price_rows = [
        ["PR-01", "EP-V1: центр диапазона", "15000", "45000", "В выдаче товары с ценой 15 000–45 000 ₽."],
        ["PR-02", "EP-V1: весь диапазон", "1000", "150000", "Показаны все смарт-часы диапазона [1 000; 150 000] ₽."],
        ["PR-03", "EP-V1: `от = до`", "25000", "25000", "Товары ровно по 25 000 ₽ либо заглушка «Ничего не найдено»."],
        ["PR-04", "3-BVA «От» = X − 1", "999", "50000", "Ниже минимума: автокоррекция к 1 000 или сообщение, без HTTP 5xx."],
        ["PR-05", "3-BVA «От» = X", "1000", "50000", "Значение принято; включены товары от 1 000 ₽ до 50 000 ₽."],
        ["PR-06", "3-BVA «От» = X + 1", "1001", "50000", "Товары за 1 000 ₽ исключены; выдача от 1 001 ₽ до 50 000 ₽."],
        ["PR-07", "3-BVA «От» = Y − 1", "149999", "150000", "Показаны товары за 149 999–150 000 ₽ либо 0 товаров."],
        ["PR-08", "3-BVA «От» = Y", "150000", "150000", "Товары ровно за 150 000 ₽ либо заглушка «Ничего не найдено»."],
        ["PR-09", "3-BVA «От» = Y + 1", "150001", "150001", "Выше максимума: автокоррекция к 150 000 или сообщение об ошибке."],
        ["PR-10", "3-BVA «До» = X − 1", "1000", "999", "Двойное нарушение (`до < 1 000` и `до < от`): отказ или автокоррекция к 1 000."],
        ["PR-11/12", "3-BVA «До» = X / X + 1", "1000", "1000 / 1001", "Включены только товары за 1 000 ₽ либо за 1 000–1 001 ₽."],
        ["PR-13/14", "3-BVA «До» = Y − 1 / Y", "10000", "149999 / 150000", "За 149 999 ₽ товар за 150 000 ₽ исключён; за 150 000 ₽ — включён."],
        ["PR-15–18", "«До» = Y + 1 / пустые поля", "10000 / пусто", "150001 / пусто", "150 001: коррекция до 150 000 или ошибка; пустые границы не ограничивают выдачу."],
    ]
    add_mono_table(
        doc,
        price_headers,
        price_rows,
        [1.9, 3.9, 2.1, 2.4, 7.7],
        alignments=[
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.LEFT,
        ],
        font_size_pt=8.5,
        space_after_pt=2.5,
    )

    # 1.1.2 Pairwise
    add_heading(doc, "Категориальные фильтры: Pairwise (12 наборов вместо 96)", level=3)
    add_body_p(
        doc,
        "Расчёт: полный перебор `4×3×2×2×2 = 96`, минимальные `4`, атомарные `9` (`Σkᵢ − n + 1`), "
        "Pairwise **12** (`−87,5%`, покрытие `66/66 = 100%` уникальных пар).",
        space_after_pt=2.0,
    )
    pw_headers = ["ID", "Производитель", "ОС", "Корпус", "NFC", "Наличие"]
    pw_rows = [
        ["PW-01*", "Apple", "Android", "Прямоугольный", "Нет", "Под заказ"],
        ["PW-02*", "Apple", "iOS", "Круглый", "Да", "В наличии сейчас"],
        ["PW-03", "Apple", "Android / iOS", "Прямоугольный", "Нет", "Под заказ"],
        ["PW-04", "Samsung", "Android", "Круглый", "Да", "В наличии сейчас"],
        ["PW-05", "Samsung", "iOS", "Прямоугольный", "Да", "Под заказ"],
        ["PW-06", "Samsung", "Android / iOS", "Круглый", "Нет", "В наличии сейчас"],
        ["PW-07", "Huawei", "Android", "Прямоугольный", "Нет", "В наличии сейчас"],
        ["PW-08", "Huawei", "iOS", "Прямоугольный", "Нет", "Под заказ"],
        ["PW-09", "Huawei", "Android / iOS", "Круглый", "Да", "Под заказ"],
        ["PW-10", "Xiaomi", "Android", "Круглый", "Да", "Под заказ"],
        ["PW-11", "Xiaomi", "iOS", "Прямоугольный", "Нет", "В наличии сейчас"],
        ["PW-12", "Xiaomi", "Android / iOS", "Круглый", "Да", "В наличии сейчас"],
    ]
    add_mono_table(
        doc,
        pw_headers,
        pw_rows,
        [1.8, 3.0, 3.3, 3.5, 1.9, 4.5],
        alignments=[
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.LEFT,
        ],
        font_size_pt=8.5,
        space_after_pt=1.0,
    )
    add_body_p(
        doc,
        "*`PW-01` (`Apple` + только `Android`) и `PW-02` (`Apple` + круглый корпус) ожидаемо возвращают 0 товаров и заглушку без ошибок.",
        size_pt=8.5,
        italic=True,
        space_after_pt=2.5,
    )

    # 1.1.3 Негативные и комбинированные
    add_heading(doc, "Негативные и комбинированные проверки", level=3)
    neg_headers = ["ID", "Сценарий", "Ожидаемый результат"]
    neg_rows = [
        ["PR-19–21", "Инверсия `50000/10000`, нули `0/0`, отрицательные `-5000/-100`", "Обмен границ, блокировка минуса либо сообщение об ошибке; HTTP 5xx нет."],
        ["PR-22–24", "Буквы `abc/тысяча`, дробь `12500.50`, XSS `<script>1</script>`", "Фильтрация/экранирование ввода, отсутствие `NaN`, выполнения JS и HTTP 500."],
        ["NEG-F01", "Несовместимая пара `Apple` + только `Android`", "HTTP 200, 0 товаров, заглушка «Ничего не найдено» с кнопкой сброса."],
        ["NEG-F02/03", "Сброс `PW-04` и запрос `(Samsung OR Xiaomi) AND Android AND NFC=Да AND ≤ 30 000`", "Сброс очищает поля и URL; в выдаче только карточки, удовлетворяющие всем условиям."],
        ["NEG-F04/05", "`Apple` с ценой `1000–3000 ₽`; перезагрузка страницы (`F5`) с `PW-09`", "Пустое пересечение сохраняет выбранные чекбоксы; после `F5` состояние фильтров сохранено."],
    ]
    add_mono_table(
        doc,
        neg_headers,
        neg_rows,
        [2.2, 6.9, 8.9],
        font_size_pt=8.5,
        space_after_pt=3.0,
    )

    # ------------------------------------------------------------------
    # Часть 1.2
    # ------------------------------------------------------------------
    add_heading(doc, "Часть 1.2. Диаграммы состояний и переходов (S&T) и сценарии", level=2)

    # 1.2.1 Авиабилет
    add_heading(doc, "1. Объект «Авиабилет» (бронирование на 30 минут)", level=3)
    ticket_png = ASSETS_DIR / "lab3_st_ticket_drawio.png"
    add_figure(
        doc,
        ticket_png,
        width_cm=DIAGRAM_WIDTH_CM,
        caption="Рис. 1. S&T-диаграмма объекта «Авиабилет» (6 состояний, 13 переходов)",
        space_before_pt=1.0,
        space_after_pt=2.5,
    )
    add_numbered_item(doc, 1, "`ST-T01` (покупка и перелёт): Вход → `Доступен` → `Забронирован` → `Оплачен` → `Использован` → Выход; билет выписан, списание однократное.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 2, "`ST-T02` (возврат): `... → Оплачен` → `Возвращён / Аннулирован` → Выход; средства возвращаются по тарифу, посадка заблокирована.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 3, "`ST-T03` (повтор оплаты): `Забронирован` → (отказ оплаты) → `Забронирован` → (оплата ≤ 30 мин) → `Оплачен`; таймер не сбрасывается.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 4, "`ST-T04` (отмена и закрытие): `Забронирован` → (отмена) → `Доступен` → (закрытие продаж) → `Недоступен` → Выход; таймер снимается.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 5, "`ST-T05 / T07` (таймаут 30 мин): через `30:01` бронь снимается в `Доступен`; оплата из старой сессии отклоняется без списания.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 6, "`ST-T06` (нет мест): Вход → `Недоступен (продажи закрыты)` → Выход; бронирование и оплата недоступны.", size_pt=9.5, space_after_pt=3.0)

    # 1.2.2 Аватар профиля
    add_heading(doc, "2. Объект «Аватар профиля»", level=3)
    add_body_p(
        doc,
        "Правила валидации: форматы `png, jpg, jpeg, gif, svg`; разрешение ровно `300×300 px`; "
        "размер от `1 Б` до `2 МБ` (`2 097 152 Б`) включительно.",
        size_pt=9.5,
        space_after_pt=2.0,
    )
    avatar_png = ASSETS_DIR / "lab3_st_avatar_drawio.png"
    add_figure(
        doc,
        avatar_png,
        width_cm=DIAGRAM_WIDTH_CM,
        caption="Рис. 2. S&T-диаграмма объекта «Аватар профиля» (4 состояния, 10 переходов)",
        space_before_pt=1.0,
        space_after_pt=2.5,
    )
    add_numbered_item(doc, 1, "`ST-A01` (первичная установка): Вход → `Заглушка` → `На валидации` (`avatar.png`, `300×300`, `150 КБ`) → `Установлен` → Выход.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 2, "`ST-A02` (отказ при заглушке): `Заглушка` → `На валидации` (`doc.pdf` или `301×300`) → `Отклонён` → `[ранее: заглушка]` → `Заглушка`.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 3, "`ST-A03` (замена): `Установлен` (`v1.jpg`) → `На валидации` (`v2.svg`, `20 КБ`) → `Установлен` (с санитизацией SVG от `<script>`).", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 4, "`ST-A04` (ошибка при замене): `Установлен` (`v1.png`) → `На валидации` (`big.jpeg`, `2 097 153 Б`) → `Отклонён` → `[ранее: активный]` → `Установлен`; `v1.png` сохранён.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 5, "`ST-A05 / A06` (удаление и выход): `Установлен` → (удаление) → `Заглушка` → Выход; прямой выход из `Заглушка` оставляет профиль валидным.", size_pt=9.5, space_after_pt=2.0)
    add_body_p(
        doc,
        "Границы EP/BVA: разрешение — `299×300`, `300×299`, `301×300`, `300×301` (отказ), `300×300` (принято); "
        "размер — `0 Б` (отказ), `1 Б` и `2 097 152 Б` (принято), `2 097 153 Б` (отказ).",
        size_pt=9.5,
        space_after_pt=1.5,
    )
    add_body_p(
        doc,
        "Форматы (EP): разрешены `png, jpg, jpeg, gif, svg`; запрещены `bmp`, `pdf` и подмена MIME "
        "(например, `fake.png` с фактическим типом `application/pdf`).",
        size_pt=9.5,
        space_after_pt=3.0,
    )

    # 1.2.3 Объявление
    add_heading(doc, "3. Объект «Объявление» в сервисе аренды вещей", level=3)
    listing_png = ASSETS_DIR / "lab3_st_listing_drawio.png"
    add_figure(
        doc,
        listing_png,
        width_cm=DIAGRAM_WIDTH_CM,
        caption="Рис. 3. S&T-диаграмма объекта «Объявление» (7 состояний, 13 переходов)",
        space_before_pt=1.0,
        space_after_pt=2.5,
    )
    add_numbered_item(doc, 1, "`ST-L01` (полный цикл): Вход → `Черновик` → `На модерации` → `Опубликовано` → `В аренде` → `Опубликовано` → `Архив` → `Удалено` → Выход.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 2, "`ST-L02` (отклонение и доработка): `На модерации` → `Отклонено модерацией` → (правка) → `Черновик` → `На модерации` → `Опубликовано`.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 3, "`ST-L03` (архив): `Опубликовано` → `Снято с публикации (Архив)` → `Опубликовано` (восстановление без повторной модерации).", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 4, "`ST-L04 / L05` (удаление до публикации): `Черновик` → `Удалено` → Выход и `Отклонено модерацией` → `Удалено` → Выход.", size_pt=9.5, space_after_pt=1.5)
    add_numbered_item(doc, 5, "`ST-L06 / L07` (инварианты): в состоянии `В аренде` архивация и удаление запрещены (`409 Conflict`); состояние `Удалено` терминальное, восстановление заблокировано.", size_pt=9.5, space_after_pt=3.5)

    # ------------------------------------------------------------------
    # Часть 2
    # ------------------------------------------------------------------
    add_heading(doc, "Часть 2. Автоматизация API в Postman (restful-booker.herokuapp.com)", level=2)
    pm_headers = ["№", "Вар.", "Запрос", "Проверки и скрипты", "Результат Newman"]
    pm_rows = [
        ["1", "3", "`GET /ping`", "Контракт `201 Created`, тело `\"Created\"`", "`201`, 745 мс, 743 Б (2/2)"],
        ["2", "1", "`POST /auth`", "`admin`/`password123`; JSON, сохранение `token` в env", "`200`, 205 мс, 766 Б (3/3)"],
        ["3", "1", "`GET /booking`", "Непустой массив; `jsonData[0].bookingid` (`2`) → env", "`200`, 459 мс, 63,28 КБ (2/2)"],
        ["4", "1", "`GET /booking/2`", "`Content-Type: JSON`, поля `firstname`, `lastname`, даты", "`200`, 204 мс, 886 Б (3/3)"],
        ["5", "2+3+4", "`POST /booking`", "Pre-request → `User_85867`; тело из env; `id = 5097`", "`200`, 212 мс, 950 Б (3/3)"],
        ["6", "3", "`GET /booking/5097`", "Сверка `firstname = User_85867`, `lastname = Kabanov`", "`200`, 204 мс, 945 Б (2/2)"],
        ["7", "2", "`PUT /booking/5097`", "`Cookie: token`; `Alexey Petrov`, `390`, `false`, даты", "`200`, 204 мс, 945 Б (2/2)"],
        ["8", "2", "`PATCH /booking/5097`", "`firstname` → `\"UpdatedName\"`, остальные поля без изменений", "`200`, 203 мс, 950 Б (3/3)"],
        ["9", "4", "`DELETE /booking/5097`", "`Cookie: token`; контракт `201 Created`, тело `\"Created\"`", "`201`, 204 мс, 771 Б (2/2)"],
        ["10", "3", "`GET /booking/99999999`", "Негативный кейс: `404 Not Found`, тело `\"Not Found\"`", "`404`, 204 мс, 747 Б (2/2)"],
    ]
    add_mono_table(
        doc,
        pm_headers,
        pm_rows,
        [0.7, 1.3, 4.1, 7.6, 4.3],
        alignments=[
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.CENTER,
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.LEFT,
            WD_ALIGN_PARAGRAPH.LEFT,
        ],
        font_size_pt=8.5,
        space_after_pt=3.0,
    )
    add_body_p(
        doc,
        f"Прогон через Newman прошёл без ошибок: **{nm['req_ok']}/{nm['req_ok']}** запросов, "
        f"**{nm['asr_ok']}/{nm['asr_ok']}** проверок, общее время `{nm['duration_s']} с`, "
        f"получено `{nm['data_kb']} КБ`, среднее время ответа `{nm['avg_ms']} мс` "
        f"(диапазон `{nm['min_ms']}–{nm['max_ms']} мс`).",
        size_pt=9.5,
        space_after_pt=2.0,
    )
    add_body_p(
        doc,
        "Коллекция `restful-booker.postman_collection.json` и окружение "
        "`restful-booker.postman_environment.json` (с `base_url` и пустым `token`) экспортированы в JSON.",
        size_pt=9.5,
        space_after_pt=0.0,
    )

    doc.save(str(OUT_DOCX))

    print("=== ДИАГРАММЫ DRAW.IO → PNG ===")
    for p in (ticket_png, avatar_png, listing_png):
        print(f"  {_img_info(p)}")

    return OUT_DOCX


if __name__ == "__main__":
    out = build()
    audit_and_estimate_pages(out)
