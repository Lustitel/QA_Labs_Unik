#!/usr/bin/env python3
"""Генератор и программный верификатор Pairwise-набора для 5 категориальных фильтров
раздела «Смарт-часы» на dns-shop.ru (Лабораторная работа №3, Часть 1.1).

Алгоритм: детерминированный жадный IPOG-подход с поиском минимального набора
тест-кейсов и полной программной проверкой покрытия 100% уникальных пар значений.
"""

from __future__ import annotations

import itertools
import math
import random
from typing import Dict, List, Sequence, Tuple

Parameter = Tuple[str, List[str]]
TestCase = Tuple[str, ...]
PairKey = Tuple[int, int, str, str]

PARAMETERS: List[Parameter] = [
    ("Производитель", ["Apple", "Samsung", "Huawei", "Xiaomi"]),
    ("Совместимость с ОС", ["Android", "iOS", "Android / iOS"]),
    ("Форма корпуса", ["Круглый", "Прямоугольный"]),
    ("Наличие NFC", ["Да", "Нет"]),
    ("Наличие в магазинах", ["В наличии сейчас", "Под заказ"]),
]


def all_unique_pairs(params: Sequence[Parameter]) -> set[PairKey]:
    """Возвращает множество всех уникальных пар значений между разными параметрами."""
    pairs: set[PairKey] = set()
    for (i, (_, vals_i)), (j, (_, vals_j)) in itertools.combinations(enumerate(params), 2):
        for vi in vals_i:
            for vj in vals_j:
                pairs.add((i, j, vi, vj))
    return pairs


def pairs_in_case(case: TestCase) -> set[PairKey]:
    """Возвращает множество всех пар значений, покрываемых одним тест-кейсом."""
    covered: set[PairKey] = set()
    n = len(case)
    for i in range(n):
        for j in range(i + 1, n):
            covered.add((i, j, case[i], case[j]))
    return covered


def build_pairwise_greedy(params: Sequence[Parameter], seed: int = 0) -> List[TestCase]:
    """Строит Pairwise-набор жадным алгоритмом выбора строки с макс. числом новых пар."""
    rng = random.Random(seed)
    value_lists = [vals for _, vals in params]
    universe = list(itertools.product(*value_lists))
    # Перемешивание с фиксированным seed позволяет найти минимальный размер покрытия.
    rng.shuffle(universe)

    uncovered = all_unique_pairs(params)
    selected: List[TestCase] = []

    while uncovered:
        best_case: TestCase | None = None
        best_gain = -1
        for candidate in universe:
            gain = len(pairs_in_case(candidate) & uncovered)
            if gain > best_gain:
                best_gain = gain
                best_case = candidate
        assert best_case is not None and best_gain > 0
        selected.append(best_case)
        uncovered -= pairs_in_case(best_case)

    return selected


def find_minimal_pairwise(params: Sequence[Parameter], max_trials: int = 200) -> List[TestCase]:
    """Выбирает наиболее компактный Pairwise-набор, достигающий теоретической нижней границы."""
    sizes = sorted((len(vals) for _, vals in params), reverse=True)
    lower_bound = sizes[0] * sizes[1]

    best_suite: List[TestCase] | None = None
    for seed in range(max_trials):
        candidate = build_pairwise_greedy(params, seed=seed)
        if best_suite is None or len(candidate) < len(best_suite):
            best_suite = candidate
        if len(best_suite) == lower_bound:
            break

    assert best_suite is not None
    # Упорядочим для наглядности по порядку значений первого и второго параметров.
    order_maps = [{v: idx for idx, v in enumerate(vals)} for _, vals in params]
    best_suite.sort(key=lambda row: tuple(order_maps[i][val] for i, val in enumerate(row)))
    return best_suite


def verify_coverage(params: Sequence[Parameter], suite: Sequence[TestCase]) -> Tuple[int, int, List[PairKey]]:
    """Программно проверяет покрытие всех уникальных пар и возвращает пропущенные пары."""
    required = all_unique_pairs(params)
    covered: set[PairKey] = set()
    for row in suite:
        covered |= pairs_in_case(row)
    missing = sorted(required - covered)
    return len(required & covered), len(required), missing


def main() -> None:
    sizes = [len(vals) for _, vals in PARAMETERS]
    full_cartesian = math.prod(sizes)
    minimal_checks = max(sizes)
    atomic_checks = sum(sizes) - len(sizes) + 1
    lower_bound = math.prod(sorted(sizes, reverse=True)[:2])

    # Подсчёт уникальных пар по каждой паре параметров.
    print("=== Параметры фильтров (Часть 1.1, dns-shop.ru «Смарт-часы») ===")
    for idx, (name, vals) in enumerate(PARAMETERS, start=1):
        print(f"  {idx}. {name} ({len(vals)}): {', '.join(vals)}")

    print("\n=== Расчёт комбинаторных метрик ===")
    print(f"  Полный перебор (максимальные проверки): {' × '.join(map(str, sizes))} = {full_cartesian}")
    print(f"  Метод минимальных проверок:             max({', '.join(map(str, sizes))}) = {minimal_checks}")
    print(f"  Метод атомарных проверок:               sum={sum(sizes)} - {len(sizes)} + 1 = {atomic_checks}")
    print(f"  Теоретический минимум Pairwise:         {sorted(sizes, reverse=True)[0]} × {sorted(sizes, reverse=True)[1]} = {lower_bound}")

    print("\n=== Число уникальных пар между параметрами ===")
    total_pairs_check = 0
    for (i, (ni, vi)), (j, (nj, vj)) in itertools.combinations(enumerate(PARAMETERS), 2):
        cnt = len(vi) * len(vj)
        total_pairs_check += cnt
        print(f"  {ni} × {nj}: {len(vi)} × {len(vj)} = {cnt}")
    print(f"  ИТОГО уникальных пар: {total_pairs_check}")

    suite = find_minimal_pairwise(PARAMETERS, max_trials=300)
    covered_cnt, total_cnt, missing = verify_coverage(PARAMETERS, suite)
    pct = (covered_cnt / total_cnt) * 100.0 if total_cnt else 0.0
    reduction_pct = (1 - len(suite) / full_cartesian) * 100.0

    # Проверка уникальности строк (отсутствие дубликатов).
    unique_rows = len(set(suite))

    # Проверка покрытия одиночных значений.
    single_covered = all(
        all(any(row[i] == val for row in suite) for val in vals)
        for i, (_, vals) in enumerate(PARAMETERS)
    )

    # Проверка, нет ли в наборе избыточных строк (удаление любой строки теряет покрытие).
    redundant_indices = []
    for idx in range(len(suite)):
        reduced = suite[:idx] + suite[idx + 1 :]
        c_red, t_red, _ = verify_coverage(PARAMETERS, reduced)
        if c_red == t_red:
            redundant_indices.append(idx + 1)

    print("\n=== Сгенерированный Pairwise-набор ===")
    headers = ["ID"] + [name for name, _ in PARAMETERS]
    print("| " + " | ".join(headers) + " |")
    print("| " + " | ".join([":---"] * len(headers)) + " |")
    for idx, row in enumerate(suite, start=1):
        print(f"| `PW-{idx:02d}` | " + " | ".join(row) + " |")

    print("\n=== Результат программной верификации покрытия ===")
    print(f"  Сгенерировано тест-кейсов: {len(suite)} (уникальных строк: {unique_rows})")
    print(f"  Покрыто уникальных пар:    {covered_cnt} / {total_cnt} ({pct:.2f}%)")
    print(f"  Пропущенных пар:           {len(missing)}")
    print(f"  Покрытие всех 13 значений: {'ДА' if single_covered else 'НЕТ'}")
    print(f"  Избыточных строк:          {len(redundant_indices)} ({redundant_indices})")
    print(f"  Сокращение vs перебор:     {full_cartesian} → {len(suite)} (-{reduction_pct:.1f}%)")

    # Проверка, сколько пар содержит комбинацию Apple + только Android (несовместимая пара).
    incompat = [
        f"PW-{idx:02d}"
        for idx, row in enumerate(suite, start=1)
        if row[0] == "Apple" and row[1] == "Android"
    ]
    print(f"  Кейсы с несовместимой парой Apple + только Android: {', '.join(incompat) if incompat else 'нет'}")

    if missing:
        raise SystemExit(f"ОШИБКА: не покрыты пары: {missing}")
    if len(suite) != unique_rows:
        raise SystemExit("ОШИБКА: обнаружены дублирующиеся тест-кейсы")
    if not single_covered:
        raise SystemExit("ОШИБКА: покрыты не все одиночные значения")

    print("\nСТАТУС: OK — 100% покрытие всех уникальных пар подтверждено программно.")


if __name__ == "__main__":
    main()
