package ru.omsu.qa.tests.suites;

import org.junit.platform.suite.api.ExcludeTags;
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;
import org.junit.platform.suite.api.SuiteDisplayName;

/**
 * Тестовый набор (Suite) на основе JUnit 5 тега {@code smoke}
 * (Лабораторная работа №6, Вариант 3: «Создайте сценарий (suites) на основе тегов»).
 */
@Suite
@SuiteDisplayName("Smoke Suite — запуск тестов по тегу @Tag(\"smoke\")")
@SelectPackages({"ru.omsu.qa.tests.api", "ru.omsu.qa.tests.ui"})
@IncludeTags("smoke")
@ExcludeTags("defect-demo")
public class SmokeTagSuite {
}
