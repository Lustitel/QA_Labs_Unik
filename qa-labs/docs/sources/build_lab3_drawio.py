"""Генерация 3 редактируемых диаграмм .drawio (S&T) и рендер через локальный viewer-static.min.js + Chrome."""

from __future__ import annotations

import html
import json
import subprocess
import time
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops

SOURCES_DIR = Path(__file__).resolve().parent
DOCS_DIR = SOURCES_DIR.parent
ASSETS_DIR = DOCS_DIR / "assets"
DRAWIO_DIR = ASSETS_DIR / "drawio"
CACHE_DIR = SOURCES_DIR / "_cache"
VIEWER_JS = CACHE_DIR / "viewer-static.min.js"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

STYLE_STATE = (
    "rounded=1;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;"
    "strokeWidth=1.2;fontColor=#000000;fontFamily=Calibri;fontSize=12;arcSize=18;"
)
STYLE_START = "ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#000000;strokeColor=#000000;"
STYLE_END = (
    "ellipse;shape=doubleEllipse;whiteSpace=wrap;html=1;aspect=fixed;"
    "fillColor=#000000;strokeColor=#000000;strokeWidth=1.2;margin=4;"
)
STYLE_EDGE = (
    "edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;"
    "strokeColor=#000000;strokeWidth=1.0;endArrow=classic;endFill=1;endSize=6;"
    "fontColor=#000000;fontFamily=Calibri;fontSize=11;labelBackgroundColor=#FFFFFF;"
)


def _build_mxfile(
    diagram_id: str,
    diagram_name: str,
    page_w: int,
    page_h: int,
    nodes: list[dict],
    edges: list[dict],
) -> str:
    mxfile = ET.Element("mxfile", host="app.diagrams.net", type="device")
    diagram = ET.SubElement(mxfile, "diagram", id=diagram_id, name=diagram_name)
    model = ET.SubElement(
        diagram,
        "mxGraphModel",
        dx=str(page_w),
        dy=str(page_h),
        grid="1",
        gridSize="10",
        guides="1",
        tooltips="1",
        connect="1",
        arrows="1",
        fold="1",
        page="1",
        pageScale="1",
        pageWidth=str(page_w),
        pageHeight=str(page_h),
        background="#FFFFFF",
    )
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")

    for n in nodes:
        if n["kind"] == "end":
            # Классическая мишень UML: внешнее белое кольцо + внутренний чёрный круг
            cx, cy, d = n["x"], n["y"], n["w"]
            outer = ET.SubElement(
                root,
                "mxCell",
                id=n["id"],
                value="",
                style=(
                    "ellipse;whiteSpace=wrap;html=1;aspect=fixed;"
                    "fillColor=#FFFFFF;strokeColor=#000000;strokeWidth=1.5;"
                ),
                vertex="1",
                parent="1",
            )
            ET.SubElement(
                outer,
                "mxGeometry",
                x=str(cx),
                y=str(cy),
                width=str(d),
                height=str(d),
                **{"as": "geometry"},
            )
            inner_d = round(d * 0.54, 1)
            offset = round((d - inner_d) / 2.0, 1)
            inner = ET.SubElement(
                root,
                "mxCell",
                id=f"{n['id']}_dot",
                value="",
                style="ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#000000;strokeColor=#000000;",
                vertex="1",
                parent=n["id"],
            )
            ET.SubElement(
                inner,
                "mxGeometry",
                x=str(offset),
                y=str(offset),
                width=str(inner_d),
                height=str(inner_d),
                **{"as": "geometry"},
            )
            continue

        style = STYLE_START if n["kind"] == "start" else STYLE_STATE
        cell = ET.SubElement(
            root,
            "mxCell",
            id=n["id"],
            value=n.get("label", ""),
            style=style,
            vertex="1",
            parent="1",
        )
        ET.SubElement(
            cell,
            "mxGeometry",
            x=str(n["x"]),
            y=str(n["y"]),
            width=str(n["w"]),
            height=str(n["h"]),
            **{"as": "geometry"},
        )

    for e in edges:
        est = STYLE_EDGE
        for k, v in e.get("ports", {}).items():
            est += f"{k}={v};"
        cell = ET.SubElement(
            root,
            "mxCell",
            id=e["id"],
            value=e.get("label", ""),
            style=est,
            edge="1",
            parent="1",
            source=e["src"],
            target=e["dst"],
        )
        geom = ET.SubElement(cell, "mxGeometry", relative="1", **{"as": "geometry"})
        if e.get("points"):
            arr = ET.SubElement(geom, "Array", **{"as": "points"})
            for px, py in e["points"]:
                ET.SubElement(arr, "mxPoint", x=str(px), y=str(py))
        if "label_offset" in e:
            lx, ly = e["label_offset"]
            geom.set("x", str(e.get("label_x", 0)))
            geom.set("y", str(e.get("label_y", 0)))
            ET.SubElement(geom, "mxPoint", x=str(lx), y=str(ly), **{"as": "offset"})
        elif "label_pos" in e:
            geom.set("x", str(e["label_pos"]))

    ET.indent(mxfile, space="  ")
    return ET.tostring(mxfile, encoding="unicode", xml_declaration=True)


def make_ticket_drawio() -> str:
    # 6 состояний + Start + End, 13 переходов; ширина ~1070, высота ~335 → ~3.2:1 (5.5 см при 17.8 см)
    nodes = [
        {"id": "st", "kind": "start", "x": 15, "y": 116, "w": 22, "h": 22},
        {"id": "avail", "kind": "state", "x": 135, "y": 104, "w": 135, "h": 46, "label": "Доступен к продаже"},
        {"id": "booked", "kind": "state", "x": 405, "y": 104, "w": 145, "h": 46, "label": "Забронирован<br>(таймер 30 мин)"},
        {"id": "paid", "kind": "state", "x": 675, "y": 104, "w": 120, "h": 46, "label": "Оплачен<br>(Выписан)"},
        {"id": "used", "kind": "state", "x": 900, "y": 104, "w": 110, "h": 46, "label": "Использован"},
        {"id": "unavail", "kind": "state", "x": 130, "y": 250, "w": 145, "h": 46, "label": "Недоступен<br>(продажи закрыты)"},
        {"id": "refund", "kind": "state", "x": 670, "y": 250, "w": 130, "h": 46, "label": "Возвращён /<br>Аннулирован"},
        {"id": "en", "kind": "end", "x": 1058, "y": 182, "w": 26, "h": 26},
    ]
    edges = [
        # 1. Start -> Доступен
        {
            "id": "e1", "src": "st", "dst": "avail", "label": "Открытие продаж",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
            "label_offset": (0, -10),
        },
        # 2. Start -> Недоступен
        {
            "id": "e2", "src": "st", "dst": "unavail", "label": "Мест нет /<br>рейс закрыт",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0, "entryY": 0.5},
            "points": [(26, 273)],
            "label_pos": 0.58, "label_offset": (0, 0),
        },
        # 3. Доступен -> Недоступен
        {
            "id": "e3", "src": "avail", "dst": "unavail", "label": "Закрытие продаж<br>на рейс",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0.5, "entryY": 0},
        },
        # 4. Доступен -> Забронирован
        {
            "id": "e4", "src": "avail", "dst": "booked", "label": "Бронирование<br>(таймер 30 мин)",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
            "label_offset": (0, -1),
        },
        # 5. Забронирован -> Доступен (отмена)
        {
            "id": "e5", "src": "booked", "dst": "avail", "label": "Отмена брони пользователем",
            "ports": {"exitX": 0.25, "exitY": 0, "entryX": 0.65, "entryY": 0},
            "points": [(441, 46), (223, 46)],
            "label_offset": (0, -9),
        },
        # 6. Забронирован -> Доступен (таймаут)
        {
            "id": "e6", "src": "booked", "dst": "avail", "label": "Истечение 30 мин (таймаут)",
            "ports": {"exitX": 0.15, "exitY": 1, "entryX": 0.85, "entryY": 1},
            "points": [(427, 200), (250, 200)],
            "label_offset": (0, 0),
        },
        # 7. Забронирован -> Забронирован (повтор оплаты)
        {
            "id": "e7", "src": "booked", "dst": "booked", "label": "Отказ оплаты<br>(повтор ≤ 30 мин)",
            "ports": {"exitX": 0.55, "exitY": 0, "entryX": 0.88, "entryY": 0},
            "points": [(485, 58), (533, 58)],
            "label_offset": (2, -18),
        },
        # 8. Забронирован -> Оплачен
        {
            "id": "e8", "src": "booked", "dst": "paid", "label": "Успешная оплата<br>(≤ 30 мин)",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 9. Оплачен -> Использован
        {
            "id": "e9", "src": "paid", "dst": "used", "label": "Посадка<br>на рейс",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 10. Оплачен -> Возвращён
        {
            "id": "e10", "src": "paid", "dst": "refund", "label": "Оформление<br>возврата",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0.5, "entryY": 0},
        },
        # 11. Использован -> End
        {
            "id": "e11", "src": "used", "dst": "en", "label": "Перелёт<br>завершён",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0.5, "entryY": 0},
            "points": [(1071, 127)],
            "label_pos": -0.35, "label_offset": (0, -2),
        },
        # 12. Возвращён -> End
        {
            "id": "e12", "src": "refund", "dst": "en", "label": "Возврат завершён",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
            "points": [(1030, 273), (1030, 195)],
            "label_pos": -0.45, "label_offset": (0, -1),
        },
        # 13. Недоступен -> End
        {
            "id": "e13", "src": "unavail", "dst": "en", "label": "Завершение (продажи закрыты)",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0.5, "entryY": 1},
            "points": [(203, 330), (1071, 330)],
            "label_pos": -0.05, "label_offset": (0, -1),
        },
    ]
    return _build_mxfile("st_ticket", "Авиабилет", 1120, 360, nodes, edges)


def make_avatar_drawio() -> str:
    # 4 состояния + Start + End, 10 переходов; ширина ~1010, высота ~300 → ~3.3:1
    nodes = [
        {"id": "st", "kind": "start", "x": 15, "y": 144, "w": 22, "h": 22},
        {"id": "stub", "kind": "state", "x": 145, "y": 132, "w": 135, "h": 46, "label": "Стандартная<br>заглушка"},
        {"id": "val", "kind": "state", "x": 420, "y": 132, "w": 150, "h": 46, "label": "На валидации<br>(файл загружен)"},
        {"id": "active", "kind": "state", "x": 735, "y": 132, "w": 140, "h": 46, "label": "Установлен<br>(активный аватар)"},
        {"id": "rej", "kind": "state", "x": 415, "y": 248, "w": 160, "h": 46, "label": "Отклонён<br>(невалидный файл)"},
        {"id": "en", "kind": "end", "x": 988, "y": 142, "w": 26, "h": 26},
    ]
    edges = [
        # 1. Start -> Заглушка
        {
            "id": "e1", "src": "st", "dst": "stub", "label": "Создание<br>профиля",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 2. Заглушка -> На валидации
        {
            "id": "e2", "src": "stub", "dst": "val", "label": "Загрузка<br>нового файла",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 3. На валидации -> Установлен
        {
            "id": "e3", "src": "val", "dst": "active", "label": "Успех: формат,<br>300×300 px, ≤ 2 МБ",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 4. Установлен -> На валидации (замена)
        {
            "id": "e4", "src": "active", "dst": "val", "label": "Загрузка файла на замену",
            "ports": {"exitX": 0.3, "exitY": 0, "entryX": 0.6, "entryY": 0},
            "points": [(777, 94), (510, 94)],
            "label_offset": (0, -8),
        },
        # 5. На валидации -> Отклонён
        {
            "id": "e5", "src": "val", "dst": "rej", "label": "Провал: формат /<br>≠300×300 / &gt;2 МБ, 0 Б",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0.5, "entryY": 0},
        },
        # 6. Отклонён -> Заглушка
        {
            "id": "e6", "src": "rej", "dst": "stub", "label": "Возврат [ранее: заглушка]",
            "ports": {"exitX": 0, "exitY": 0.5, "entryX": 0.5, "entryY": 1},
            "points": [(212, 271)],
            "label_pos": -0.35, "label_offset": (12, -1),
        },
        # 7. Отклонён -> Установлен
        {
            "id": "e7", "src": "rej", "dst": "active", "label": "Возврат [ранее: активный]",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0.5, "entryY": 1},
            "points": [(805, 271)],
            "label_pos": -0.35, "label_offset": (-8, -1),
        },
        # 8. Установлен -> Заглушка (удаление)
        {
            "id": "e8", "src": "active", "dst": "stub", "label": "Удаление активного аватара",
            "ports": {"exitX": 0.6, "exitY": 0, "entryX": 0.65, "entryY": 0},
            "points": [(819, 54), (233, 54)],
            "label_offset": (0, -8),
        },
        # 9. Заглушка -> End
        {
            "id": "e9", "src": "stub", "dst": "en", "label": "Завершение [оставлена заглушка]",
            "ports": {"exitX": 0.3, "exitY": 0, "entryX": 0.5, "entryY": 0},
            "points": [(185, 18), (1001, 18)],
            "label_pos": -0.05, "label_offset": (0, -1),
        },
        # 10. Установлен -> End
        {
            "id": "e10", "src": "active", "dst": "en", "label": "Завершение<br>[активен]",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
    ]
    return _build_mxfile("st_avatar", "Аватар профиля", 1045, 320, nodes, edges)


def make_listing_drawio() -> str:
    # 7 состояний + Start + End, 13 переходов; ширина ~1145, высота ~360 → ~3.2:1 (5.5 см при 17.8 см)
    nodes = [
        {"id": "st", "kind": "start", "x": 15, "y": 144, "w": 22, "h": 22},
        {"id": "draft", "kind": "state", "x": 115, "y": 132, "w": 105, "h": 46, "label": "Черновик"},
        {"id": "mod", "kind": "state", "x": 325, "y": 132, "w": 120, "h": 46, "label": "На модерации"},
        {"id": "pub", "kind": "state", "x": 545, "y": 132, "w": 130, "h": 46, "label": "Опубликовано<br>(Доступно)"},
        {"id": "rent", "kind": "state", "x": 775, "y": 132, "w": 125, "h": 46, "label": "В аренде<br>(Забронировано)"},
        {"id": "arch", "kind": "state", "x": 538, "y": 16, "w": 145, "h": 46, "label": "Снято с публикации<br>(Архив)"},
        {"id": "rej", "kind": "state", "x": 215, "y": 252, "w": 125, "h": 46, "label": "Отклонено<br>модерацией"},
        {"id": "del", "kind": "state", "x": 925, "y": 252, "w": 95, "h": 46, "label": "Удалено"},
        {"id": "en", "kind": "end", "x": 1105, "y": 262, "w": 26, "h": 26},
    ]
    edges = [
        # 1. Start -> Черновик
        {
            "id": "e1", "src": "st", "dst": "draft", "label": "Создание",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
            "label_offset": (0, -10),
        },
        # 2. Черновик -> На модерации
        {
            "id": "e2", "src": "draft", "dst": "mod", "label": "Отправка<br>на модерацию",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 3. На модерации -> Отклонено
        {
            "id": "e3", "src": "mod", "dst": "rej", "label": "Отклонение<br>модератором",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0.85, "entryY": 0},
            "points": [(385, 212), (321, 212)],
            "label_pos": -0.2, "label_offset": (26, 0),
        },
        # 4. Отклонено -> Черновик
        {
            "id": "e4", "src": "rej", "dst": "draft", "label": "Доработка<br>автором",
            "ports": {"exitX": 0.25, "exitY": 0, "entryX": 0.72, "entryY": 1},
            "points": [(246, 212), (191, 212)],
            "label_pos": -0.2, "label_offset": (-26, 0),
        },
        # 5. На модерации -> Опубликовано
        {
            "id": "e5", "src": "mod", "dst": "pub", "label": "Одобрение<br>модератором",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 6. Опубликовано -> В аренде
        {
            "id": "e6", "src": "pub", "dst": "rent", "label": "Сдача<br>в аренду",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
        },
        # 7. В аренде -> Опубликовано
        {
            "id": "e7", "src": "rent", "dst": "pub", "label": "Возврат вещи арендатором",
            "ports": {"exitX": 0.5, "exitY": 1, "entryX": 0.5, "entryY": 1},
            "points": [(837, 216), (610, 216)],
            "label_offset": (0, 0),
        },
        # 8. Опубликовано -> Архив
        {
            "id": "e8", "src": "pub", "dst": "arch", "label": "Снятие<br>с публикации",
            "ports": {"exitX": 0.28, "exitY": 0, "entryX": 0.30, "entryY": 1},
            "label_offset": (-42, 0),
        },
        # 9. Архив -> Опубликовано
        {
            "id": "e9", "src": "arch", "dst": "pub", "label": "Восстановление<br>из архива",
            "ports": {"exitX": 0.72, "exitY": 1, "entryX": 0.74, "entryY": 0},
            "label_offset": (48, 0),
        },
        # 10. Черновик -> Удалено (снизу)
        {
            "id": "e10", "src": "draft", "dst": "del", "label": "Удаление черновика",
            "ports": {"exitX": 0.35, "exitY": 1, "entryX": 0.5, "entryY": 1},
            "points": [(152, 340), (972, 340)],
            "label_pos": -0.02, "label_offset": (0, -1),
        },
        # 11. Отклонено -> Удалено
        {
            "id": "e11", "src": "rej", "dst": "del", "label": "Удаление отклонённого объявления",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
            "label_offset": (0, -1),
        },
        # 12. Архив -> Удалено (справа вокруг "В аренде")
        {
            "id": "e12", "src": "arch", "dst": "del", "label": "Удаление из архива",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0.5, "entryY": 0},
            "points": [(972, 39)],
            "label_pos": -0.45, "label_offset": (0, -10),
        },
        # 13. Удалено -> End
        {
            "id": "e13", "src": "del", "dst": "en", "label": "Завершение",
            "ports": {"exitX": 1, "exitY": 0.5, "entryX": 0, "entryY": 0.5},
            "label_offset": (0, -10),
        },
    ]
    return _build_mxfile("st_listing", "Объявление", 1160, 370, nodes, edges)


def _crop_white_margins(png_path: Path, pad_px: int = 16) -> tuple[int, int]:
    img = Image.open(png_path).convert("RGB")
    bg = Image.new("RGB", img.size, (255, 255, 255))
    diff = ImageChops.difference(img, bg)
    bbox = diff.getbbox()
    if bbox:
        x0 = max(0, bbox[0] - pad_px)
        y0 = max(0, bbox[1] - pad_px)
        x1 = min(img.width, bbox[2] + pad_px)
        y1 = min(img.height, bbox[3] + pad_px)
        img = img.crop((x0, y0, x1, y1))
    img.save(png_path, format="PNG", optimize=True)
    return img.size


def _render_drawio_to_png(drawio_path: Path, out_png: Path, win_w: int = 1400, win_h: int = 600) -> tuple[int, int]:
    xml_text = drawio_path.read_text(encoding="utf-8")
    payload = {
        "highlight": "#000000",
        "nav": False,
        "resize": True,
        "toolbar": None,
        "xml": xml_text,
    }
    data_attr = html.escape(json.dumps(payload, ensure_ascii=False), quote=True)
    viewer_uri = VIEWER_JS.resolve().as_uri()
    html_text = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<style>
  html, body {{
    margin: 0;
    padding: 16px;
    background: #FFFFFF;
    overflow: hidden;
  }}
  .mxgraph {{
    max-width: none !important;
  }}
</style>
</head>
<body>
<div class="mxgraph" style="max-width:100%;border:none;" data-mxgraph="{data_attr}"></div>
<script type="text/javascript" src="{viewer_uri}"></script>
</body>
</html>
"""
    tmp_html = CACHE_DIR / f"_tmp_{drawio_path.stem}.html"
    tmp_raw = CACHE_DIR / f"_raw_{drawio_path.stem}.png"
    tmp_html.write_text(html_text, encoding="utf-8")

    try:
        cmd = [
            str(CHROME_EXE),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            "--allow-file-access-from-files",
            "--force-device-scale-factor=2",
            "--virtual-time-budget=8000",
            f"--window-size={win_w},{win_h}",
            f"--screenshot={tmp_raw}",
            tmp_html.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not tmp_raw.exists():
            raise RuntimeError(f"Chrome render failed ({res.returncode}): {res.stderr}")
        out_png.write_bytes(tmp_raw.read_bytes())
        return _crop_white_margins(out_png, pad_px=16)
    finally:
        for tmp in (tmp_html, tmp_raw):
            if tmp.exists():
                tmp.unlink()


def main() -> None:
    if not VIEWER_JS.exists():
        raise FileNotFoundError(f"Не найден локальный кэш viewer-static.min.js: {VIEWER_JS}")
    if not CHROME_EXE.exists():
        raise FileNotFoundError(f"Chrome не найден: {CHROME_EXE}")

    DRAWIO_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    specs = [
        ("lab3_st_ticket", make_ticket_drawio(), "lab3_st_ticket_drawio.png"),
        ("lab3_st_avatar", make_avatar_drawio(), "lab3_st_avatar_drawio.png"),
        ("lab3_st_listing", make_listing_drawio(), "lab3_st_listing_drawio.png"),
    ]
    for stem, xml_content, png_name in specs:
        drawio_path = DRAWIO_DIR / f"{stem}.drawio"
        drawio_path.write_text(xml_content, encoding="utf-8")
        out_png = ASSETS_DIR / png_name
        w, h = _render_drawio_to_png(drawio_path, out_png)
        ratio = w / h if h else 0.0
        h_at_178 = 17.8 * h / w if w else 0.0
        print(
            f"{png_name}: {w}x{h} px | ratio={ratio:.2f}:1 | "
            f"H@17.8cm={h_at_178:.2f} cm | size={out_png.stat().st_size} B"
        )


if __name__ == "__main__":
    main()
