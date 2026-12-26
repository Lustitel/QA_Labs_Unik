#!/usr/bin/env python3
"""Генератор 3 диаграмм State & Transition (S&T) для Лабораторной работы №3 (Часть 1.2).

Строит чистые векторные SVG с планарной раскладкой (0 пересечений стрелок),
подложками под подписями переходов и рендерит их в PNG 2x через headless Chrome.
"""

from __future__ import annotations

import html
import math
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
ASSETS_DIR = REPO_ROOT / "qa-labs" / "docs" / "assets"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

# Палитра состояний (мягкие академические оттенки, высокий контраст текста).
THEMES = {
    "neutral": ("#EEF4FB", "#3B6EA5", "#162A40"),   # Доступен / Черновик / Заглушка
    "pending": ("#FFF7E6", "#C98A18", "#4A3206"),   # Забронирован / На валидации / На модерации
    "success": ("#EAF7EF", "#2F855A", "#123824"),   # Оплачен / Установлен / Опубликовано
    "active":  ("#E6F4FA", "#1E7898", "#0E3442"),   # В аренде / Использован
    "danger":  ("#FDEEEE", "#C53030", "#4A1212"),   # Отклонён / Возвращён / Удалено
    "archive": ("#F1F3F5", "#64748B", "#1E293B"),   # Недоступен / Архив
}

ARROW_COLORS = {
    "main": "#2B4C7E",
    "pos":  "#276749",
    "neg":  "#B83232",
    "warn": "#B7791F",
    "mute": "#4A5568",
}


def svg_header(width: int, height: int, title: str, subtitle: str) -> str:
    marker_defs = []
    for key, color in ARROW_COLORS.items():
        marker_defs.append(
            f'<marker id="arr-{key}" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="{color}"/></marker>'
        )
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8"/>
<style>
  html, body {{
    margin: 0;
    padding: 0;
    width: {width}px;
    height: {height}px;
    background: #FFFFFF;
    overflow: hidden;
    font-family: "Segoe UI", Arial, sans-serif;
  }}
  svg {{
    display: block;
    width: {width}px;
    height: {height}px;
  }}
</style>
</head>
<body>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <filter id="shadow" x="-12%" y="-18%" width="124%" height="145%">
      <feDropShadow dx="0" dy="2" stdDeviation="3.5" flood-color="#0F172A" flood-opacity="0.09"/>
    </filter>
    {"".join(marker_defs)}
  </defs>
  <rect x="0" y="0" width="{width}" height="{height}" fill="#FFFFFF"/>
  <rect x="14" y="14" width="{width - 28}" height="{height - 28}" rx="14" fill="#FAFBFD" stroke="#E2E8F0" stroke-width="1.5"/>
  <text x="40" y="49" font-size="22" font-weight="700" fill="#0F172A">{html.escape(title)}</text>
  <text x="40" y="72" font-size="13.5" font-weight="400" fill="#475569">{html.escape(subtitle)}</text>
  <line x1="40" y1="84" x2="{width - 40}" y2="84" stroke="#E2E8F0" stroke-width="1.2"/>
"""


def entry_node(cx: float, cy: float, label: str = "Точка входа", label_pos: str = "bottom") -> str:
    ly = cy + 36 if label_pos == "bottom" else cy - 26
    return f"""
  <g>
    <circle cx="{cx}" cy="{cy}" r="18" fill="#FFFFFF" stroke="#1E293B" stroke-width="2.6" filter="url(#shadow)"/>
    <circle cx="{cx}" cy="{cy}" r="9.5" fill="#1E293B"/>
    <text x="{cx}" y="{ly}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#1E293B">{html.escape(label)}</text>
  </g>"""


def exit_node(cx: float, cy: float, label: str = "Точка выхода", label_pos: str = "bottom") -> str:
    if label_pos == "top":
        tx, ty, anchor = cx, cy - 26, "middle"
    elif label_pos == "right":
        tx, ty, anchor = cx + 26, cy + 4.5, "start"
    else:
        tx, ty, anchor = cx, cy + 36, "middle"
    return f"""
  <g>
    <circle cx="{cx}" cy="{cy}" r="18" fill="#FFFFFF" stroke="#B83232" stroke-width="2.6" filter="url(#shadow)"/>
    <circle cx="{cx}" cy="{cy}" r="11.5" fill="#FDEEEE" stroke="#B83232" stroke-width="2"/>
    <line x1="{cx - 8}" y1="{cy - 8}" x2="{cx + 8}" y2="{cy + 8}" stroke="#B83232" stroke-width="2.4" stroke-linecap="round"/>
    <text x="{tx}" y="{ty}" text-anchor="{anchor}" font-size="12.5" font-weight="600" fill="#7F1D1D">{html.escape(label)}</text>
  </g>"""


def state_box(
    cx: float,
    cy: float,
    w: float,
    h: float,
    lines: Tuple[str, ...],
    theme: str = "neutral",
    subtext: str | None = None,
) -> str:
    fill, stroke, text_color = THEMES[theme]
    x = cx - w / 2
    y = cy - h / 2
    parts = [
        f'<g filter="url(#shadow)">',
        f'  <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="12" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2.2"/>',
    ]
    all_lines = list(lines)
    line_h = 18.5
    total_text_h = len(all_lines) * line_h + (16 if subtext else 0)
    start_y = cy - total_text_h / 2 + 13.5
    for idx, line in enumerate(all_lines):
        ly = start_y + idx * line_h
        parts.append(
            f'  <text x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" '
            f'font-size="14.5" font-weight="700" fill="{text_color}">{html.escape(line)}</text>'
        )
    if subtext:
        sy = start_y + len(all_lines) * line_h + 1
        parts.append(
            f'  <text x="{cx:.1f}" y="{sy:.1f}" text-anchor="middle" '
            f'font-size="11.5" font-weight="500" fill="#475569">{html.escape(subtext)}</text>'
        )
    parts.append("</g>")
    return "\n".join(parts)


def edge_label(cx: float, cy: float, lines: Tuple[str, ...], kind: str = "main", font_size: float = 11.8) -> str:
    color = ARROW_COLORS[kind]
    # Оценка ширины кириллического шрифта Segoe UI с запасом.
    max_len = max(len(s) for s in lines)
    box_w = max_len * font_size * 0.59 + 16
    line_h = font_size + 3.8
    box_h = len(lines) * line_h + 7
    x = cx - box_w / 2
    y = cy - box_h / 2
    parts = [
        f'<g>',
        f'  <rect x="{x:.1f}" y="{y:.1f}" width="{box_w:.1f}" height="{box_h:.1f}" rx="6" '
        f'fill="#FFFFFF" fill-opacity="0.96" stroke="{color}" stroke-opacity="0.38" stroke-width="1"/>',
    ]
    start_y = y + 5 + font_size * 0.92
    for idx, s in enumerate(lines):
        ly = start_y + idx * line_h
        parts.append(
            f'  <text x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle" '
            f'font-size="{font_size}" font-weight="600" fill="{color}">{html.escape(s)}</text>'
        )
    parts.append("</g>")
    return "\n".join(parts)


def arrow_path(
    d: str,
    kind: str = "main",
    width: float = 2.0,
    dashed: bool = False,
) -> str:
    color = ARROW_COLORS[kind]
    dash_attr = ' stroke-dasharray="6,4"' if dashed else ""
    return (
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
        f'stroke-linecap="round" stroke-linejoin="round"{dash_attr} '
        f'marker-end="url(#arr-{kind})"/>'
    )


def legend_bar(width: int, height: int, note: str) -> str:
    y = height - 48
    items = [
        ("main", "Основной переход"),
        ("pos", "Успешное условие"),
        ("warn", "Таймаут / отмена / возврат"),
        ("neg", "Ошибка / отклонение / удаление"),
        ("mute", "Служебный / завершение"),
    ]
    parts = [
        f'<line x1="40" y1="{y - 12}" x2="{width - 40}" y2="{y - 12}" stroke="#E2E8F0" stroke-width="1"/>'
    ]
    x = 44
    for kind, text in items:
        c = ARROW_COLORS[kind]
        parts.append(f'<line x1="{x}" y1="{y + 6}" x2="{x + 24}" y2="{y + 6}" stroke="{c}" stroke-width="2.4"/>')
        parts.append(f'<circle cx="{x + 24}" cy="{y + 6}" r="2.6" fill="{c}"/>')
        parts.append(f'<text x="{x + 32}" y="{y + 10}" font-size="11.5" fill="#334155">{html.escape(text)}</text>')
        x += 32 + int(len(text) * 6.5) + 22
    parts.append(
        f'<text x="{width - 44}" y="{y + 10}" text-anchor="end" font-size="11.2" font-style="italic" fill="#64748B">{html.escape(note)}</text>'
    )
    return "\n".join(parts)


def build_ticket_svg() -> Tuple[str, int, int]:
    w, h = 1540, 770
    edges = []
    labels = []

    # Точка входа -> Доступен к продаже
    edges.append(arrow_path("M 103 295 L 185 295", "main", 2.2))
    labels.append(edge_label(146, 332, ("Открытие", "продаж"), "main", 10.6))

    # Точка входа -> Недоступен (продажи закрыты)
    edges.append(arrow_path("M 85 313 C 85 490, 120 580, 175 580", "mute", 1.9, dashed=True))
    labels.append(edge_label(125, 470, ("Мест нет /", "рейс закрыт"), "mute", 10.6))

    # Доступен -> Недоступен
    edges.append(arrow_path("M 300 335 L 300 540", "mute", 2.0))
    labels.append(edge_label(300, 445, ("Закрытие продаж", "на рейс"), "mute", 11.2))

    # Доступен -> Забронирован (прямая основная стрелка)
    edges.append(arrow_path("M 415 295 L 548 295", "main", 2.3))
    labels.append(edge_label(481, 265, ("Бронирование", "(таймер 30 мин)"), "main", 10.6))

    # Забронирован -> Доступен (верхняя дуга: отмена пользователем)
    edges.append(arrow_path("M 630 255 C 575 150, 415 150, 345 255", "warn", 2.0))
    labels.append(edge_label(488, 162, ("Отмена брони пользователем",), "warn", 11.2))

    # Забронирован -> Доступен (нижняя дуга: истечение 30 минут)
    edges.append(arrow_path("M 595 335 C 550 415, 430 415, 385 335", "warn", 2.0))
    labels.append(edge_label(488, 403, ("Истечение 30 минут", "(таймаут брони)"), "warn", 11.0))

    # Забронирован -> Забронирован (self-loop: отказ оплаты, бронь сохранена)
    edges.append(arrow_path("M 695 335 C 735 432, 625 446, 640 335", "neg", 2.0))
    labels.append(edge_label(685, 442, ("Отказ оплаты", "(повтор ≤ 30 мин, бронь сохранена)"), "neg", 10.6))

    # Забронирован -> Оплачен (Выписан)
    edges.append(arrow_path("M 790 295 L 958 295", "pos", 2.4))
    labels.append(edge_label(874, 262, ("Успешная оплата", "(в пределах 30 мин)"), "pos", 10.6))

    # Оплачен -> Использован
    edges.append(arrow_path("M 1070 255 L 1070 182", "pos", 2.2))
    labels.append(edge_label(1155, 217, ("Посадка на рейс",), "pos", 11.2))

    # Оплачен -> Возвращён / Аннулирован
    edges.append(arrow_path("M 1070 335 L 1070 462", "neg", 2.1))
    labels.append(edge_label(1168, 398, ("Оформление", "возврата билета"), "neg", 11.2))

    # Использован -> Точка выхода
    edges.append(arrow_path("M 1172 145 C 1295 145, 1365 225, 1372 331", "mute", 2.0))
    labels.append(edge_label(1310, 200, ("Перелёт", "завершён"), "mute", 11.0))

    # Возвращён / Аннулирован -> Точка выхода
    edges.append(arrow_path("M 1188 502 C 1290 502, 1365 445, 1372 369", "mute", 2.0))
    labels.append(edge_label(1312, 468, ("Возврат", "завершён"), "mute", 11.0))

    # Недоступен -> Точка выхода (вдоль низа)
    edges.append(arrow_path("M 424 590 C 920 660, 1372 650, 1375 370", "mute", 2.0))
    labels.append(edge_label(930, 622, ("Завершение (продажи закрыты)",), "mute", 11.2))

    nodes = [
        entry_node(85, 295, label_pos="top"),
        state_box(300, 295, 228, 78, ("Доступен", "к продаже"), "neutral"),
        state_box(300, 580, 246, 78, ("Недоступен", "(продажи закрыты)"), "archive"),
        state_box(670, 295, 240, 78, ("Забронирован", "(таймер 30 мин)"), "pending"),
        state_box(1070, 295, 220, 78, ("Оплачен", "(Выписан)"), "success"),
        state_box(1070, 145, 202, 70, ("Использован",), "active"),
        state_box(1070, 502, 234, 78, ("Возвращён /", "Аннулирован"), "danger"),
        exit_node(1375, 350, "Точка выхода", "right"),
    ]

    content = (
        svg_header(
            w,
            h,
            "S&T диаграмма №1. Объект «Авиабилет»",
            "Жизненный цикл одного авиабилета с бронью на 30 минут (все состояния непересекающиеся, без экранов GUI)",
        )
        + "\n  "
        + "\n  ".join(edges)
        + "\n  "
        + "\n  ".join(nodes)
        + "\n  "
        + "\n  ".join(labels)
        + "\n  "
        + legend_bar(w, h, "1 объект = 1 авиабилет; 0 пересечений переходов")
        + "\n</svg>\n</body>\n</html>\n"
    )
    return content, w, h


def build_avatar_svg() -> Tuple[str, int, int]:
    w, h = 1440, 790
    edges = []
    labels = []

    # Точка входа -> Стандартная заглушка
    edges.append(arrow_path("M 103 365 L 185 365", "main", 2.2))
    labels.append(edge_label(144, 330, ("Создание", "профиля"), "main", 10.6))

    # Заглушка -> Точка выхода (верхний левый обход)
    edges.append(arrow_path("M 285 325 C 285 130, 500 120, 700 125", "mute", 1.9, dashed=True))
    labels.append(edge_label(455, 132, ("Завершение [оставлена заглушка]",), "mute", 11.0))

    # Активный -> Точка выхода (верхний правый обход)
    edges.append(arrow_path("M 1155 325 C 1155 130, 940 120, 740 125", "mute", 1.9, dashed=True))
    labels.append(edge_label(985, 132, ("Завершение [аватар активен]",), "mute", 11.0))

    # Активный -> Заглушка (удаление активного аватара, дуга под выходом)
    edges.append(arrow_path("M 1110 325 C 1020 198, 420 198, 330 325", "warn", 2.1))
    labels.append(edge_label(720, 224, ("Удаление активного аватара",), "warn", 11.6))

    # Заглушка -> На валидации
    edges.append(arrow_path("M 426 365 L 579 365", "main", 2.2))
    labels.append(edge_label(502, 333, ("Загрузка", "нового файла"), "main", 10.8))

    # На валидации -> Установлен (верхняя дуга)
    edges.append(arrow_path("M 860 347 C 915 312, 975 312, 1028 345", "pos", 2.3))
    labels.append(
        edge_label(
            945,
            280,
            ("Успешная валидация:", "формат, 300×300 px, ≤ 2 МБ"),
            "pos",
            10.2,
        )
    )

    # Установлен -> На валидации (нижняя дуга)
    edges.append(arrow_path("M 1028 386 C 975 418, 915 418, 860 385", "main", 2.1))
    labels.append(edge_label(945, 434, ("Загрузка файла", "на замену"), "main", 10.8))

    # На валидации -> Отклонён (вертикаль вниз)
    edges.append(arrow_path("M 720 407 L 720 558", "neg", 2.2))
    labels.append(
        edge_label(
            720,
            492,
            ("Провал валидации:", "формат / ≠300×300 / >2 МБ или 0 Б"),
            "neg",
            10.8,
        )
    )

    # Отклонён -> Заглушка (возврат [ранее: заглушка])
    edges.append(arrow_path("M 588 602 C 420 602, 300 520, 300 407", "warn", 2.0))
    labels.append(edge_label(408, 560, ("Возврат к прежнему", "[ранее: заглушка]"), "warn", 10.8))

    # Отклонён -> Установлен (возврат [ранее: активный])
    edges.append(arrow_path("M 852 602 C 1025 602, 1140 520, 1140 407", "warn", 2.0))
    labels.append(edge_label(1038, 560, ("Возврат к прежнему", "[ранее: активный]"), "warn", 10.8))

    nodes = [
        entry_node(85, 365),
        exit_node(720, 128, "Точка выхода", "top"),
        state_box(306, 365, 236, 82, ("Стандартная", "заглушка"), "neutral"),
        state_box(
            720,
            365,
            278,
            82,
            ("На валидации", "(файл загружен)"),
            "pending",
            subtext="png/jpg/jpeg/gif/svg · 300×300 px · 1 Б–2 МБ",
        ),
        state_box(1140, 365, 236, 82, ("Установлен", "(активный аватар)"), "success"),
        state_box(720, 602, 260, 82, ("Отклонён", "(невалидный файл)"), "danger"),
    ]

    # Компактная информационная плашка ограничений внизу.
    spec_box = """
  <rect x="44" y="668" width="1352" height="44" rx="8" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1"/>
  <text x="720" y="694" text-anchor="middle" font-size="12.2" fill="#334155">
    <tspan font-weight="700" fill="#0F172A">Правила валидации:</tspan>
    разрешённые форматы — png, jpg, jpeg, gif, svg · разрешение — ровно 300×300 px · вес файла — от 1 Б до 2 МБ (2048 КБ = 2 097 152 Б)
  </text>"""

    content = (
        svg_header(
            w,
            h,
            "S&T диаграмма №2. Объект «Аватар профиля»",
            "Жизненный цикл одного аватара с проверкой формата, разрешения 300×300 px и размера файла",
        )
        + "\n  "
        + "\n  ".join(edges)
        + "\n  "
        + "\n  ".join(nodes)
        + "\n  "
        + "\n  ".join(labels)
        + spec_box
        + "\n  "
        + legend_bar(w, h, "1 объект = 1 аватар профиля; 0 пересечений переходов")
        + "\n</svg>\n</body>\n</html>\n"
    )
    return content, w, h


def build_listing_svg() -> Tuple[str, int, int]:
    w, h = 1520, 870
    edges = []
    labels = []

    # Точка входа -> Черновик
    edges.append(arrow_path("M 98 250 L 178 250", "main", 2.2))
    labels.append(edge_label(138, 214, ("Создание", "объявления"), "main", 10.6))

    # Черновик -> На модерации
    edges.append(arrow_path("M 362 250 L 498 250", "main", 2.3))
    labels.append(edge_label(430, 219, ("Отправка на", "модерацию"), "main", 10.8))

    # На модерации -> Опубликовано
    edges.append(arrow_path("M 702 250 L 838 250", "pos", 2.3))
    labels.append(edge_label(770, 219, ("Одобрение", "модератором"), "pos", 10.8))

    # Опубликовано -> В аренде (верхняя дуга)
    edges.append(arrow_path("M 1072 232 C 1125 190, 1185 190, 1228 232", "active" if False else "main", 2.2))
    labels.append(edge_label(1150, 178, ("Сдача в аренду /", "бронирование"), "main", 10.8))

    # В аренде -> Опубликовано (нижняя дуга)
    edges.append(arrow_path("M 1228 268 C 1185 312, 1125 312, 1072 268", "warn", 2.1))
    labels.append(edge_label(1150, 315, ("Возврат вещи", "арендатором"), "warn", 10.8))

    # На модерации -> Отклонено модерацией (вниз-влево)
    edges.append(arrow_path("M 580 288 C 570 355, 535 405, 508 424", "neg", 2.2))
    labels.append(edge_label(592, 362, ("Отклонение", "модератором"), "neg", 10.8))

    # Отклонено модерацией -> Черновик (вверх-влево)
    edges.append(arrow_path("M 365 424 C 325 390, 290 345, 282 288", "warn", 2.1))
    labels.append(edge_label(308, 366, ("Доработка", "автором"), "warn", 10.8))

    # Опубликовано -> Снято с публикации (Архив) (левая вертикаль вниз)
    edges.append(arrow_path("M 922 288 L 922 465", "warn", 2.1))
    labels.append(edge_label(848, 376, ("Снятие с", "публикации"), "warn", 10.8))

    # Снято с публикации (Архив) -> Опубликовано (правая вертикаль вверх)
    edges.append(arrow_path("M 992 465 L 992 288", "pos", 2.1))
    labels.append(edge_label(1068, 376, ("Восстановление", "из архива"), "pos", 10.8))

    # Черновик -> Удалено (левый плавный обход)
    edges.append(arrow_path("M 225 288 C 165 440, 215 620, 344 654", "neg", 2.0))
    labels.append(edge_label(205, 515, ("Удаление", "черновика"), "neg", 10.8))

    # Отклонено модерацией -> Удалено (вертикаль вниз)
    edges.append(arrow_path("M 435 504 L 435 612", "neg", 2.0))
    labels.append(edge_label(435, 558, ("Удаление", "отклонённого"), "neg", 10.6))

    # Снято с публикации (Архив) -> Удалено (плавная диагональ влево-вниз)
    edges.append(arrow_path("M 832 528 C 725 570, 625 630, 526 652", "neg", 2.1))
    labels.append(edge_label(695, 594, ("Удаление", "из архива"), "neg", 10.8))

    # Удалено -> Точка выхода
    edges.append(arrow_path("M 526 668 L 934 668", "mute", 2.1))
    labels.append(edge_label(730, 668, ("Завершение жизненного цикла",), "mute", 11.2))

    nodes = [
        entry_node(80, 250),
        state_box(270, 250, 180, 74, ("Черновик",), "neutral"),
        state_box(600, 250, 200, 74, ("На модерации",), "pending"),
        state_box(957, 250, 228, 74, ("Опубликовано", "(Доступно)"), "success"),
        state_box(1348, 250, 236, 74, ("В аренде", "(Забронировано)"), "active"),
        state_box(435, 464, 218, 78, ("Отклонено", "модерацией"), "danger"),
        state_box(957, 504, 248, 78, ("Снято с публикации", "(Архив)"), "archive"),
        state_box(435, 654, 178, 74, ("Удалено",), "danger"),
        exit_node(957, 668, "Точка выхода", "bottom"),
    ]

    note_box = """
  <rect x="44" y="742" width="1432" height="44" rx="8" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1"/>
  <text x="760" y="768" text-anchor="middle" font-size="12.2" fill="#334155">
    <tspan font-weight="700" fill="#0F172A">Инварианты жизненного цикла:</tspan>
    объявление в состоянии «В аренде» нельзя удалить или архивировать до возврата вещи · после «Удалено» обратные переходы запрещены
  </text>"""

    content = (
        svg_header(
            w,
            h,
            "S&T диаграмма №3. Объект «Объявление» (сервис аренды вещей)",
            "Жизненный цикл одного объявления: от создания черновика до публикации, аренды, архива и удаления",
        )
        + "\n  "
        + "\n  ".join(edges)
        + "\n  "
        + "\n  ".join(nodes)
        + "\n  "
        + "\n  ".join(labels)
        + note_box
        + "\n  "
        + legend_bar(w, h, "1 объект = 1 объявление; 0 пересечений переходов")
        + "\n</svg>\n</body>\n</html>\n"
    )
    return content, w, h


def find_browser() -> str:
    if os.path.exists(CHROME_PATH):
        return CHROME_PATH
    if os.path.exists(EDGE_PATH):
        return EDGE_PATH
    raise FileNotFoundError("Не найден Chrome или Edge для рендеринга SVG → PNG")


def render_html_to_png(html_text: str, width: int, height: int, out_png: Path) -> None:
    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        html_file = Path(tmp) / "diagram.html"
        html_file.write_text(html_text, encoding="utf-8")
        # Небольшой запас высоты окна на случай особенностей headless viewport.
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            f"--screenshot={out_png}",
            html_file.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Ошибка рендеринга {out_png.name}: {res.stderr}")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("lab3_st_ticket.png", build_ticket_svg),
        ("lab3_st_avatar.png", build_avatar_svg),
        ("lab3_st_listing.png", build_listing_svg),
    ]
    for filename, builder in jobs:
        html_text, w, h = builder()
        out_path = ASSETS_DIR / filename
        render_html_to_png(html_text, w, h, out_path)
        size_kb = out_path.stat().st_size / 1024
        print(f"OK: {out_path} ({w}x{h} @2x, {size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
