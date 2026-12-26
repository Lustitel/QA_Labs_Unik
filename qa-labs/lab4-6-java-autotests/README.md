# Лабораторные работы №4–6 — Java Autotests (Maven + Allure)

Единый Maven-проект для автоматизации тестирования (Java 17). Реализованы все 3 лабораторные работы:
- **Лабораторная работа №4** — перенос сценариев Лаб. 3 для `https://restful-booker.herokuapp.com/` в автотесты на REST-Assured + JUnit 5 (**все 4 варианта = 13 выполнений**).
- **Лабораторная работа №5** — UI-автотесты для `https://www.saucedemo.com/` на Selenium WebDriver 4 + Page Object Model (**все 4 варианта = 8 тестов**).
- **Лабораторная работа №6** — подключение Allure Framework (`allure-bom` `2.29.1`, `allure-junit5`, `allure-java-commons`, `allure-rest-assured`, `aspectjweaver` `1.9.22.1`, `junit-platform-suite` `1.11.4`), разметка аннотациями, автоматические и ручные скриншоты + логи браузера, запуск `@Suite` по тегам (`SmokeTagSuite`), демонстрация `failed`/`broken` (`AllureDefectDemoTest`) и генерация реального отчёта (**все 4 варианта**).

## Структура проекта

```text
lab4-6-java-autotests/
├── pom.xml                                  # allure-bom 2.29.1, AspectJ -javaagent, allure-maven, профиль allure-demo
├── README.md
└── src/test/
    ├── resources/
    │   ├── config.properties                # base.url, demo credentials, SLA по времени ответа
    │   ├── allure.properties                # allure.results.directory и шаблоны ссылок issue/tms/mylink
    │   └── allure-meta/
    │       ├── environment.properties       # Информация об окружении (13 параметров)
    │       └── categories.json              # Категории дефектов: Product defects, Test defects
    └── java/ru/omsu/qa/
        ├── config/
        │   └── ApiSpecs.java                # Константы, Request/Response Specs + фильтр AllureRestAssured
        ├── model/
        │   ├── AuthRequest.java
        │   ├── Booking.java
        │   ├── BookingDates.java
        │   └── BookingResponse.java
        ├── api/
        │   ├── AuthApiClient.java           # POST /auth с @Step (raw Response без assertions)
        │   └── BookingApiClient.java        # CRUD /ping, /booking с @Step (raw Response без assertions)
        ├── ui/
        │   ├── BaseUiTest.java              # ThreadLocal<WebDriver>, @ExtendWith(TestListener.class)
        │   ├── ScreenshotUtils.java         # Ручные PNG-скриншоты в Allure (Лекция 5, слайд 54)
        │   ├── TestListener.java            # TestWatcher + AfterTestExecutionCallback (авто-скриншоты и логи)
        │   └── pages/
        │       ├── LoginPage.java           # Page Object входа с @Step
        │       ├── InventoryPage.java       # Page Object каталога с @Step
        │       ├── CartPage.java            # Page Object корзины с @Step
        │       └── CheckoutStepOnePage.java # Page Object формы оформления с @Step
        └── tests/
            ├── api/
            │   └── RestfulBookerApiTest.java     # 13 выполнений (аннотации Allure + @Tag)
            ├── ui/
            │   ├── SauceDemoUiTest.java          # 8 UI-тестов (аннотации Allure + @Tag + ручные скриншоты)
            │   └── AllureDefectDemoTest.java     # 2 учебных теста (failed + broken, @Tag("defect-demo"))
            └── suites/
                └── SmokeTagSuite.java            # JUnit 5 @Suite по @Tag("smoke") (Вариант 3)
```

## Запуск тестов и генерация Allure-отчётов

Требуются JDK 17, Maven 3.9+ и Allure CLI (`2.46.1` или через `allure-maven`):

```powershell
cd qa-labs/lab4-6-java-autotests

# 1. Регрессионный прогон Лаб. 4 и Лаб. 5 (исключает @Tag("defect-demo")) → 21/21 PASS
mvn clean test -B

# 2. Полный демонстрационный прогон Лаб. 6 (включая failed и broken для Варианта 4) → 23 теста (21/1/1)
mvn clean test -Pallure-demo -B

# 3. Генерация HTML-отчёта и просмотр в браузере
allure generate target/allure-results --clean -o target/allure-report
allure open target/allure-report
# либо одной командой:
allure serve target/allure-results
# либо через Maven-плагин allure-maven:
mvn allure:serve

# 4. Запуск JUnit 5 @Suite на основе тега smoke (Вариант 3) в отдельную папку отчёта → 7/7 PASS
mvn test "-Dtest=SmokeTagSuite" "-Dallure.results.directory=target/allure-results-smoke" -B
Copy-Item "src\test\resources\allure-meta\*" "target\allure-results-smoke\" -Force
allure generate target/allure-results-smoke --clean -o target/allure-report-smoke
```

## Особенности реализации

- **AspectJ Weaver (`-javaagent`)** настроен в `<argLine>` плагина `maven-surefire-plugin`, благодаря чему все 23/23 теста записывают вложенные шаги `@Step` (97 шагов в полном отчёте).
- **`AllureRestAssured`** добавлен в базовую спецификацию `BASE_REQUEST_SPEC` в `ApiSpecs`, поэтому каждый HTTP-вызов автоматически прикрепляет HTML-вложения `Request` и `Response` (56 файлов `.html` в `target/allure-results`, 54 в `target/allure-report/data/attachments`). Заголовок `Accept: application/json` сохранён явным (защита от `418 I'm a teapot`).
- **`TestListener`** реализует одновременно `TestWatcher` и `AfterTestExecutionCallback`, чтобы снимать скриншот и логи браузера *до* вызова `driver.quit()` в `@AfterEach` `BaseUiTest`.
- **Профиль `allure-demo`** изолирует учебные дефекты (`AllureDefectDemoTest`, `@Tag("defect-demo")`) от стандартного `mvn clean test`: обычный прогон остаётся зелёным (`21/21 BUILD SUCCESS`), а `-Pallure-demo` формирует полный отчёт `21 passed / 1 failed / 1 broken` для анализа категорий дефектов и стектрейсов.
- **Гигиена секретов:** в публичных учебных тестах используется общедоступный пароль демо-сайта `secret_sauce`; в продакшн-проектах параметры с паролями в `@Step`-методах следует скрывать с помощью `@Param(mode = Parameter.Mode.MASKED)`.

## Фактические результаты прогонов

| Прогон | Команда | Результат | Длительность |
| :--- | :--- | :--- | :--- |
| Регрессия (Лаб. 4 + 5) | `mvn clean test -B` | `Tests run: 21, Failures: 0, Errors: 0, Skipped: 0` (`BUILD SUCCESS`) | `01:02 min` (с загрузкой зависимостей Allure) |
| Полный демо-отчёт (Лаб. 6) | `mvn clean test -Pallure-demo -B` | `23` теста: `21 passed`, `1 failed`, `1 broken`, `0 skipped` | `52s 286ms` (по Allure `summary.json`) |
| Smoke Suite (`@Tag("smoke")`) | `mvn test -Dtest=SmokeTagSuite ...` | `Tests run: 7, Failures: 0, Errors: 0, Skipped: 0` (`4 API + 3 UI`, `100%`) | `15s 206ms` (по Allure `summary.json`) |
