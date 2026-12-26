# Лабораторная работа №6. Генерация и анализ отчётов (Allure Framework)

**Исполнитель:** Кабанов А.А.
**Группа:** ММБ-304
**Дата прогона:** 24.12.2026 (`19:22:21`–`19:23:13` UTC+6)
**Проект:** `qa-labs/lab4-6-java-autotests/` (единый Maven-проект Лаб. 4–6)
**Стенд:** `https://restful-booker.herokuapp.com/` (API) и `https://www.saucedemo.com/` (UI)
**Стек:** JDK `17.0.21.1+2` (Eclipse Adoptium), Apache Maven `3.9.16`, JUnit `5.11.4` (`junit-platform-suite` `1.11.4`), REST-Assured `5.5.7`, Jackson `2.18.13`, Selenium WebDriver `4.55.0`, Google Chrome `159.0.8154.113`, Allure Java (`allure-bom`) `2.29.1`, AspectJ Weaver `1.9.22.1`, Allure CLI `2.46.1`, `allure-maven` `2.18.0`
**Охват вариантов:** все 4 варианта (Варианты 1, 2, 3, 4)
**Теоретическая основа:** Лекция 5 («Автоматизация тестирования: UI и отчёты», слайды 45–70) и `Tasks/Lab1-7.txt`
**Статус:** чистовая версия (все цифры, теги, длительности, шаги и стектрейсы извлечены напрямую из реальных JSON-файлов `target/allure-report` и `target/allure-report-smoke`)

---

## 1. Настройка Allure Framework и AspectJ в проекте

### 1.1. Доработка `pom.xml`

В `qa-labs/lab4-6-java-autotests/pom.xml` подключены управление версиями через `allure-bom` (`2.29.1`), необходимые модули Allure, JUnit Platform Suite для запуска `@Suite` по тегам (Вариант 3), AspectJ Weaver для перехвата `@Step` во время выполнения (LTW), плагин `maven-resources-plugin` для копирования `environment.properties` и `categories.json`, а также плагин `allure-maven` (`2.18.0`) с `reportVersion=2.46.1`.

| Тип | GroupId : ArtifactId | Версия | Scope / Назначение |
| :--- | :--- | :--- | :--- |
| BOM | `io.qameta.allure:allure-bom` | `2.29.1` | `import` — единая версия артефактов Allure, совместимая с Allure CLI `2.46.1` |
| Зависимость | `io.qameta.allure:allure-junit5` | из BOM (`2.29.1`) | `test` — интеграция Allure с JUnit 5 |
| Зависимость | `io.qameta.allure:allure-java-commons` | из BOM (`2.29.1`) | `test` — аннотации `@Epic`, `@Feature`, `@Story`, `@Severity`, `@Description`, `@Step`, `@Issue`, `@TmsLink`, `@Link` и API вложений `Allure` |
| Зависимость | `io.qameta.allure:allure-rest-assured` | из BOM (`2.29.1`) | `test` — фильтр `AllureRestAssured` для HTML-вложений HTTP-запросов и ответов |
| Зависимость | `org.junit.platform:junit-platform-suite` | `1.11.4` | `test` — поддержка `@Suite`, `@SelectPackages`, `@IncludeTags` (Вариант 3) |
| Зависимость | `org.aspectj:aspectjweaver` | `1.9.22.1` | `test` — Java-агент LTW для записи шагов `@Step` в `target/allure-results/*.json` |
| Плагин | `org.apache.maven.plugins:maven-resources-plugin` | `3.4.0` | Копирование `src/test/resources/allure-meta/*` (`environment.properties`, `categories.json`) в `target/allure-results` на фазе `process-test-resources` |
| Плагин | `org.apache.maven.plugins:maven-surefire-plugin` | `3.5.6` | `<argLine>` с `-Dfile.encoding=UTF-8` и `-javaagent` для `aspectjweaver`; фильтрация по `<excludedGroups>` |
| Плагин | `io.qameta.allure:allure-maven` | `2.18.0` | Цели `mvn allure:report` и `mvn allure:serve` (`reportVersion=2.46.1`) |

Ключевой фрагмент настройки `maven-surefire-plugin`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>${maven-surefire-plugin.version}</version>
    <configuration>
        <argLine>-Dfile.encoding=UTF-8 -javaagent:"${settings.localRepository}/org/aspectj/aspectjweaver/${aspectj.version}/aspectjweaver-${aspectj.version}.jar"</argLine>
        <excludedGroups>${surefire.excludedGroups}</excludedGroups>
        <testFailureIgnore>${surefire.testFailureIgnore}</testFailureIgnore>
    </configuration>
</plugin>
```

> **Изоляция учебных дефектов:** по умолчанию `<surefire.excludedGroups>defect-demo</surefire.excludedGroups>`, поэтому стандартный регрессионный прогон `mvn clean test -B` запускает только 21 реальный тест из Лаб. 4 и Лаб. 5 и завершается `BUILD SUCCESS` (`21/21 PASS`). Для формирования полного демонстрационного отчёта Лаб. 6 (включая `failed` и `broken` тесты Варианта 4) используется профиль `-Pallure-demo` (`mvn clean test -Pallure-demo -B`).

### 1.2. Конфигурационные файлы ресурсов Allure

1. **`src/test/resources/allure.properties`** (по Лекции 5, слайды 52 и 70):
   ```properties
   allure.results.directory=target/allure-results
   allure.link.issue.pattern=https://example.org/issue/{}
   allure.link.tms.pattern=https://example.org/tms/{}
   allure.link.mylink.pattern=https://example.org/mylink/{}
   ```
   *(Шаблоны URL для `@Issue`, `@TmsLink` и `@Link` заданы учебным форматом из Лекции 5; ссылки на документацию Restful-Booker и стенд SauceDemo указаны прямыми рабочими URL через `@Link`.)*
2. **`src/test/resources/allure-meta/environment.properties`** — 13 параметров реального окружения (ОС, JDK, Maven, Chrome, Selenium, REST-Assured, Jackson, JUnit 5, Allure Java, AspectJ Weaver, Allure CLI, API BaseURL, UI BaseURL).
3. **`src/test/resources/allure-meta/categories.json`** — категории дефектов по стандарту Allure (Лекция 5, слайд 48): `Product defects` (`matchedStatuses: ["failed"]`) и `Test defects` (`matchedStatuses: ["broken"]`).

---

## 2. Интеграция аннотаций, шагов, вложений и слушателей

| Компонент | Файл | Что реализовано |
| :--- | :--- | :--- |
| API-спецификации | `ApiSpecs.java` | Добавлен фильтр `.addFilter(new AllureRestAssured())` в `BASE_REQUEST_SPEC`. Все наследующие спецификации автоматически прикрепляют HTML-вложения `Request` и `Response` к каждому HTTP-вызову. Явный заголовок `Accept: application/json` сохранён (защита от `418 I'm a teapot`). |
| API-клиенты | `AuthApiClient.java`, `BookingApiClient.java` | Аннотации `@Step` на всех 8 методах запросов (`/auth`, `/ping`, `GET/POST/PUT/PATCH/DELETE /booking`). Проверки (`Assertions`) внутри клиентов по-прежнему отсутствуют. |
| Page Objects | `LoginPage.java`, `InventoryPage.java`, `CartPage.java`, `CheckoutStepOnePage.java` | Аннотации `@Step` на ключевых действиях пользователя (ввод логина/пароля, клики, добавление/удаление товаров, сортировка, переход в корзину, `Logout`, ожидание формы `Checkout`). В `@Step("Ввод пароля в поле password")` шаблон `{password}` не подставляется в заголовок шага. |
| Ручные скриншоты | `ScreenshotUtils.java` | Статический метод `attachScreenshot(WebDriver driver, String name)` (Лекция 5, слайд 54) с явным MIME-типом `"image/png"` и расширением `"png"`, чтобы Allure отображал PNG прямо внутри карточки теста. Вызывается в 2 тестах `SauceDemoUiTest` (`shouldAddFirstProductToCartAndChangeButtonToRemove` и `shouldSortProductsByPriceHighToLow`). |
| Авто-скриншоты и логи | `TestListener.java` | JUnit 5 расширение на `BaseUiTest` (`@ExtendWith(TestListener.class)`). Реализует `TestWatcher` **и** `AfterTestExecutionCallback` (Лекция 5, слайды 58–59): дополнительный интерфейс `AfterTestExecutionCallback` гарантирует снятие скриншота и логов браузера (`LogType.BROWSER`) *до* вызова `driver.quit()` в `@AfterEach` `BaseUiTest`, а `ExtensionContext.Store` исключает дублирование вложений. |
| Разметка API-тестов | `RestfulBookerApiTest.java` | Классовые `@Epic("Restful-Booker API")`, `@Link`, `@Tag("api")`, `@Tag("regression")`; на каждом методе `@Feature`, `@Story`, `@Severity`, `@TmsLink("RB-001"…"RB-011")`, `@Description`, `@Tag("var1"…"var4")`, а также `@Tag("smoke")` (4 теста) и `@Tag("negative")` (1 тест). `@Step` также размечены вспомогательные методы `requestValidToken()` и `createBookingAndTrack(...)`. |
| Разметка UI-тестов | `SauceDemoUiTest.java` | Классовые `@Epic("SauceDemo UI")`, `@Link`, `@Tag("ui")`, `@Tag("regression")`; на каждом методе `@Feature`, `@Story`, `@Severity`, `@TmsLink("SD-001"…"SD-008")`, `@Description`, `@Tag("var1"…"var4")`, `@Tag("smoke")` (3 теста) и `@Tag("negative")` (1 тест). `@Step` размечен `loginAsStandardUser()`. |
| Учебные дефекты (Вариант 4) | `AllureDefectDemoTest.java` | Помечен `@Tag("ui")`, `@Tag("defect-demo")`: 1 тест `failed` (`@Issue("BUG-UI-101")`, несовпадение заголовка `'Catalog'` vs `'Products'`) и 1 тест `broken` (`@Issue("BUG-TEST-202")`, `TimeoutException` на отсутствующем `[data-test='promo-code-banner']`). |
| Suite по тегам (Вариант 3) | `SmokeTagSuite.java` | `@Suite`, `@SelectPackages({"ru.omsu.qa.tests.api", "ru.omsu.qa.tests.ui"})`, `@IncludeTags("smoke")`, `@ExcludeTags("defect-demo")`. Исключает саморекурсию пакета `ru.omsu.qa.tests.suites`. |

> **Замечание по гигиене секретов:** AspectJ LTW по умолчанию записывает значения *всех* параметров метода в секцию `parameters` шага (поэтому на скриншотах Allure в параметрах `loginAs`/`enterPassword` отображается открытый демо-пароль песочницы SauceDemo `secret_sauce`). В реальных проектах параметры с паролями и токенами необходимо помечать `@Param(mode = Parameter.Mode.MASKED)` либо `@Param(excluded = true)`.

---

## 3. Сводка фактических прогонов и обзор отчёта

| Прогон | Команда | Итог | Время |
| :--- | :--- | :--- | :--- |
| Регрессия (Лаб. 4 + Лаб. 5) | `mvn clean test -B` | **`Tests run: 21, Failures: 0, Errors: 0, Skipped: 0`** (`BUILD SUCCESS`) | `01:02 min` (с первичной загрузкой артефактов Allure) |
| Полный отчёт (Лаб. 6) | `mvn clean test -Pallure-demo -B` → `allure generate target/allure-results --clean -o target/allure-report` | **`23` теста:** `21 passed`, `1 failed`, `1 broken`, `0 skipped` (`91,3%`) | Окно `52s 286ms` (`sumDuration`: `52s 043ms`, `min`: `608ms`, `max`: `4s 840ms`) |
| Smoke Suite по тегу (Вариант 3) | `mvn test -Dtest=SmokeTagSuite -Dallure.results.directory=target/allure-results-smoke -B` → `allure generate` | **`7` тестов:** `7 passed`, `0 failed`, `0 broken`, `0 skipped` (`100%`) | Окно `15s 206ms` (`sumDuration`: `15s 056ms`, `min`: `637ms`, `max`: `4s 300ms`) |

Подтверждённая работа механизмов Allure в полном отчёте (`target/allure-report`):
- **Запись шагов `@Step` через AspectJ:** `23 / 23` тестов имеют непустые шаги, всего записано **`97`** вложенных шагов.
- **Файлы вложений в `target/allure-results`:** `56` `.html` (HTTP-запросы/ответы `AllureRestAssured`, включая 2 вложения из `@BeforeAll`), `12` `.png` (`10` автоматических от `TestListener` + `2` ручных от `ScreenshotUtils`), `10` `.txt` (логи консоли браузера от `TestListener`).
- **Файлы вложений в `target/allure-report/data/attachments`:** `76` файлов (`54` `.html`, `12` `.png`, `10` `.txt`).

![Обзорная страница Allure-отчёта (Overview): 23 теста, 91.3%, Suites, Categories и все 13 параметров Environment](../assets/lab6_overview.png)

![Пример работы AspectJ @Step и AllureRestAssured HTTP Request/Response в API-тесте PUT /booking/{id}](../assets/lab6_api_steps_http.png)

---

## 4. Анализ отчёта и ответы на вопросы по ВСЕМ 4 ВАРИАНТАМ

### Вариант 1. Вкладка «Graphs», статистика статусов и самый частый тег

> *Задание:* «Сделайте скриншот вкладки "Graphs". Сколько тестов прошло, упало, сломалось? Какой самый частый признак (tag) у тестов?»

![Вкладка Graphs в Allure-отчёте: Status (91.3%), Severity и Duration](../assets/lab6_var1_graphs.png)

**1. Статистика статусов (из `target/allure-report/widgets/summary.json`):**

| Статус | Количество | Доля | Пояснение |
| :--- | :---: | :---: | :--- |
| **Passed** (прошло) | **21** | **91,3%** | Все 13 выполнений API-тестов Лаб. 4 (`RestfulBookerApiTest`) и все 8 UI-тестов Лаб. 5 (`SauceDemoUiTest`) |
| **Failed** (упало) | **1** | **4,35%** | `[Demo Failed]` в `AllureDefectDemoTest` — нарушение `AssertionFailedError` (категория `Product defects`) |
| **Broken** (сломалось) | **1** | **4,35%** | `[Demo Broken]` в `AllureDefectDemoTest` — исключение Selenium `TimeoutException` (категория `Test defects`) |
| **Skipped** (пропущено) | **0** | **0%** | Пропущенных тестов нет |
| **Unknown** | **0** | **0%** | Неопределённых статусов нет |
| **Итого** | **23** | **100%** | — |

*(Примечание: в чистом регрессионном прогоне `mvn clean test -B` без профиля `-Pallure-demo` результат составляет **`21 passed`, `0 failed`, `0 broken`, `0 skipped`**.)*

**2. Распределение по Severity (график «Severity» на вкладке Graphs):**

| Уровень | Passed | Failed | Broken | Итого |
| :--- | :---: | :---: | :---: | :---: |
| `blocker` | 3 | 0 | 0 | **3** |
| `critical` | 7 | 1 | 0 | **8** |
| `normal` | 7 | 0 | 1 | **8** |
| `minor` | 4 | 0 | 0 | **4** |
| `trivial` | 0 | 0 | 0 | **0** |

**3. Самый частый признак (tag) у тестов (из `labels[name="tag"]` всех 23 `test-cases/*.json`):**

| Тег (`@Tag`) | Количество тестов | Состав |
| :--- | :---: | :--- |
| **`regression`** | **21** | **Самый частый тег** (все 13 API-тестов + все 8 UI-тестов Лаб. 4–5) |
| `api` | 13 | Все выполнения `RestfulBookerApiTest` |
| `ui` | 10 | 8 тестов `SauceDemoUiTest` + 2 теста `AllureDefectDemoTest` |
| `smoke` | 7 | 4 ключевых API-теста + 3 ключевых UI-теста |
| `var4` | 6 | `DELETE` + 3 параметризованных `POST` + 2 UI-теста |
| `var1` | 5 | 3 API-теста + 2 UI-теста |
| `var2` | 5 | 3 API-теста + 2 UI-теста |
| `var3` | 5 | 3 API-теста + 2 UI-теста |
| `defect-demo` | 2 | Учебные тесты `AllureDefectDemoTest` |
| `negative` | 2 | 1 негативный API-тест (`404`) + 1 негативный UI-тест (неверный пароль) |

*(Вспомогательный факт: вкладки трендов «Trend», «Duration trend», «Retries trend», «Categories trend» пусты, так как выполнен одиночный локальный прогон без накопленной истории `history/` из CI/CD.)*

---

### Вариант 2. Самый долгий тест, его длительность и прикреплённые шаги

> *Задание:* «Найдите самый долгий тест. Укажите его название и длительность. Есть ли к нему прикрепленные шаги (steps)?»

**1. Самый долгий тест во всём отчёте `target/allure-report` (23 теста):**
- **Название:** `[Demo Broken] Поиск несуществующего промо-баннера — TimeoutException`
- **Полное имя:** `ru.omsu.qa.tests.ui.AllureDefectDemoTest.shouldBreakWhenPromoBannerNotFound`
- **Длительность:** **`4 840 ms` (`4s 840ms`)**
- **Статус:** `broken` (категория `Test defects`, `Severity: normal`, теги: `ui`, `defect-demo`)
- **Наличие шагов (steps):** **ДА** — прикреплены **2 шага верхнего уровня** (**6 шагов** всего с учётом вложенных `@Step` в Page Object):
  1. `[passed]` `Авторизация под standard_user` (`351 ms`)
     - `[passed]` `Вход в систему под пользователем 'standard_user'` (`238 ms`)
       - `[passed]` `Ввод имени пользователя 'standard_user'` (`96 ms`)
       - `[passed]` `Ввод пароля в поле password` (`78 ms`)
       - `[passed]` `Нажатие кнопки Login` (`64 ms`)
  2. `[broken]` `Ожидание промо-баннера [data-test='promo-code-banner'] (таймаут 2 сек)` (`2 073 ms`) — именно ожидание отсутствующего элемента добавило ~2 секунды и сделало этот тест самым долгим.

![Карточка самого долгого теста в общем отчёте: Demo Broken (4s 840ms), стектрейс TimeoutException и теги](../assets/lab6_var2_longest_broken.png)

**2. Для полноты — самый долгий среди 21 успешного теста Лаб. 4–5:**
- **Название:** `[Var 4] Начало оформления заказа — отображается форма ввода информации`
- **Полное имя:** `ru.omsu.qa.tests.ui.SauceDemoUiTest.shouldOpenCheckoutInformationFormFromCart`
- **Длительность:** **`3 667 ms` (`3s 667ms`)**
- **Статус:** `passed` (`Severity: critical`, теги: `var4`, `smoke`, `ui`, `regression`)
- **Наличие шагов (steps):** **ДА** — **4 шага верхнего уровня** (**9 шагов** всего):
  1. `Авторизация под стандартным пользователем standard_user` (`285 ms`) → `Вход в систему...` (`188 ms`) → ввод логина (`75 ms`), пароля (`57 ms`), клик `Login` (`56 ms`)
  2. `Добавление товара 'Sauce Labs Backpack' в корзину` (`122 ms`)
  3. `Переход в корзину` (`599 ms`)
  4. `Нажатие кнопки Checkout в корзине` (`103 ms`) → `Ожидание загрузки формы Checkout: Your Information` (`56 ms`)
  - Также прикреплены `Скриншот после успешного прохождения теста` (31,8 КиБ в UI Allure) и логи браузера.

![Карточка самого долгого успешного теста из Лаб. 4–5: Начало оформления заказа (3s 667ms), все шаги и скриншот](../assets/lab6_var2_longest_passed.png)

*(Справочно: самый быстрый тест в отчёте — `[Var 3] GET /booking/{nonExistentId} — негативный сценарий (404 Not Found)`, длительность **`608 ms`**.)*

---

### Вариант 3. Сценарий (Suites) на основе тегов и информация об окружении

> *Задание:* «Создайте сценарий (suites) на основе тегов. Сделайте скриншот. Есть ли в отчете информация об окружении (environment)?»

**1. Реализация Suite на основе тегов (`SmokeTagSuite.java`):**

```java
@Suite
@SuiteDisplayName("Smoke Suite — запуск тестов по тегу @Tag(\"smoke\")")
@SelectPackages({"ru.omsu.qa.tests.api", "ru.omsu.qa.tests.ui"})
@IncludeTags("smoke")
@ExcludeTags("defect-demo")
public class SmokeTagSuite {
}
```

Команда запуска (в отдельную папку результатов, чтобы не перезаписать основной 23-тестовый отчёт):
```powershell
mvn test "-Dtest=SmokeTagSuite" "-Dallure.results.directory=target/allure-results-smoke" -B
Copy-Item "src\test\resources\allure-meta\*" "target\allure-results-smoke\" -Force
allure generate target/allure-results-smoke --clean -o target/allure-report-smoke
```

**Фактический состав `SmokeTagSuite` (из `target/allure-report-smoke/data/test-cases/*.json`):**

| Набор | Название теста | Статус | Длительность | Теги |
| :--- | :--- | :---: | :---: | :--- |
| API (Лаб. 4) | `[Var 1] GET /booking — получение непустого списка ID бронирований` | `passed` | `834 ms` | `var1`, `smoke`, `api`, `regression` |
| API (Лаб. 4) | `[Var 1] POST /auth — создание токена аутентификации` | `passed` | `734 ms` | `var1`, `smoke`, `api`, `regression` |
| API (Лаб. 4) | `[Var 3] GET /ping — проверка работоспособности API (201 Created)` | `passed` | `637 ms` | `var3`, `smoke`, `api`, `regression` |
| API (Лаб. 4) | `[Var 3] POST /booking → GET /booking/{id} — создание и получение бронирования в одном тесте` | `passed` | `1 969 ms` | `var3`, `smoke`, `api`, `regression` |
| UI (Лаб. 5) | `[Var 1] Успешный логин — отображается заголовок 'Products'` | `passed` | `2 830 ms` | `var1`, `smoke`, `ui`, `regression` |
| UI (Лаб. 5) | `[Var 1] Добавление первого товара в корзину — бейдж '1' и кнопка 'Remove'` | `passed` | `3 752 ms` | `var1`, `smoke`, `ui`, `regression` |
| UI (Лаб. 5) | `[Var 4] Начало оформления заказа — отображается форма ввода информации` | `passed` | `4 300 ms` | `var4`, `smoke`, `ui`, `regression` |

Итог: **`7 / 7 passed` (`100%`)**, окно выполнения `15s 206ms` (`sumDuration`: `15s 056ms`, `min`: `637ms`, `max`: `4s 300ms`).

![Вкладка Suites отчёта SmokeTagSuite: 7 smoke-тестов (4 API + 3 UI), 100% Passed](../assets/lab6_var3_smoke_suites.png)

![Обзорная страница отчёта SmokeTagSuite: 7 test cases, 100% Passed и виджет Environment](../assets/lab6_var3_smoke_overview.png)

**2. Есть ли в отчёте информация об окружении (Environment)?**
- **По умолчанию** (без ручной настройки) Allure **не** выводит блок `Environment` — виджет пуст.
- **В нашем сгенерированном отчёте — ДА, информация об окружении есть:** файл `src/test/resources/allure-meta/environment.properties` автоматически копируется в `target/allure-results` (через `maven-resources-plugin`), а при генерации отчёта `SmokeTagSuite` также копируется в `target/allure-results-smoke`. Виджет `Environment` содержит **13 параметров** (полностью раскрыты на рисунке обзорной страницы полного отчёта выше):

| Параметр | Значение (из `widgets/environment.json`) |
| :--- | :--- |
| `OS` | `Windows 11 (amd64)` |
| `JDK` | `Eclipse Adoptium Temurin 17.0.21.1+2` |
| `Maven` | `3.9.16` |
| `Browser` | `Google Chrome 159.0.8154.113` |
| `Selenium` | `4.55.0` |
| `REST-Assured` | `5.5.7` |
| `Jackson` | `2.18.13` |
| `JUnit5` | `5.11.4 (Platform 1.11.4)` |
| `Allure.Java` | `2.29.1` |
| `AspectJ.Weaver` | `1.9.22.1` |
| `Allure.CLI` | `2.46.1` |
| `API.BaseURL` | `https://restful-booker.herokuapp.com` |
| `UI.BaseURL` | `https://www.saucedemo.com/` |

---

### Вариант 4. Разбор упавшего теста по стектрейсу и возможная причина падения

> *Задание:* «Опишите проблему в упавшем тесте на основе стектрейса (stacktrace) в отчете. Предложите возможную причину падения.»

В отчёте `target/allure-report` присутствуют оба типа проблемных завершений по классификации Allure: **1 `Failed` (`Product defects`)** и **1 `Broken` (`Test defects`)**.

#### 4.1. Упавший тест (`Failed` / `Product defects`)

- **Название:** `[Demo Failed] Проверка заголовка каталога — ожидается 'Catalog' вместо 'Products'`
- **Полное имя:** `ru.omsu.qa.tests.ui.AllureDefectDemoTest.shouldFailWhenProductsTitleMismatch`
- **Связанный дефект:** `@Issue("BUG-UI-101")` → `https://example.org/issue/BUG-UI-101`
- **Severity / Длительность:** `critical` / `3s 536ms`
- **Вложения:** `Скриншот на месте падения теста` (`c1a946d7650c0c4e.png`, `287 984` Б) и `Логи после падения теста` (`7325dff4f1f41645.txt`, `352` Б).

**Реальный стектрейс (из `target/allure-report/data/test-cases/b61f772f42ce891d.json`):**

```text
org.opentest4j.AssertionFailedError: Заголовок страницы каталога не соответствует ожидаемому значению 'Catalog' ==> expected: <Catalog> but was: <Products>
	at org.junit.jupiter.api.AssertionFailureBuilder.build(AssertionFailureBuilder.java:151)
	at org.junit.jupiter.api.AssertionFailureBuilder.buildAndThrow(AssertionFailureBuilder.java:132)
	at org.junit.jupiter.api.AssertEquals.failNotEqual(AssertEquals.java:197)
	at org.junit.jupiter.api.AssertEquals.assertEquals(AssertEquals.java:182)
	at org.junit.jupiter.api.Assertions.assertEquals(Assertions.java:1156)
	at ru.omsu.qa.tests.ui.AllureDefectDemoTest.shouldFailWhenProductsTitleMismatch(AllureDefectDemoTest.java:53)
	at java.base/java.lang.reflect.Method.invoke(Method.java:569)
	at java.base/java.util.ArrayList.forEach(ArrayList.java:1511)
	at java.base/java.util.ArrayList.forEach(ArrayList.java:1511)
```

![Карточка упавшего теста Demo Failed: полный стектрейс AssertionFailedError, шаги и скриншот страницы Products](../assets/lab6_var4_failed_stacktrace.png)

**Разбор проблемы:**
- **Тип сбоя:** `org.opentest4j.AssertionFailedError` — проверка `Assertions.assertEquals(...)` в строке `AllureDefectDemoTest.java:53` не прошла. Allure автоматически отнёс тест к статусу **`Failed`** и категории **`Product defects`**.
- **Что именно пошло не так:** шаг авторизации прошёл успешно (все 5 вложенных шагов зелёные), браузер открыл страницу каталога — на прикреплённом скриншоте отчётливо виден заголовок **`Products`** и карточки товаров (`Sauce Labs Backpack`, `Sauce Labs Bike Light`). Однако ожидаемое значение в ассерте было `'Catalog'`, а фактическое — `'Products'`.
- **Анализ логов браузера:** в `7325dff4f1f41645.txt` зафиксированы только стандартные сообщения Chrome/SauceDemo (`Permissions policy violation: unload is not allowed in this document` и `[DOM] Input elements should have autocomplete attributes`), которые не влияют на текст заголовка страницы и **не являются** причиной падения.
- **Возможная причина падения:** расхождение между ожидаемым поведением в тесте (тест-оракулом) и фактическим текстом интерфейса:
  1. в данном учебном тесте ожидание `'Catalog'` задано намеренно для демонстрации `AssertionFailedError`;
  2. в реальном проекте аналогичный стектрейс означает либо **продуктовый дефект** (UI показывает неверный заголовок после редизайна/локализации вместо согласованного по ТЗ `'Catalog'`), либо **устаревший автотест** (требования изменились на `'Products'`, а ассерт не обновили).
- **Действие инженера:** сверить текст заголовка с актуальными требованиями/макетом: если верно `'Products'` (как в задании Лаб. 5, Вариант 1) — исправить ожидаемое значение в тесте; если должно быть `'Catalog'` — завести баг-репорт на команду фронтенда с прикреплённым скриншотом и стектрейсом.

#### 4.2. Дополнительно: отличие сломанного теста (`Broken` / `Test defects`)

В отчёте также наглядно показано отличие `Failed` от `Broken` на тесте **`[Demo Broken] Поиск несуществующего промо-баннера — TimeoutException`** (`AllureDefectDemoTest.java:70 → 83`, `@Issue("BUG-TEST-202")`, `4s 840ms`):
- **Исключение:** `org.openqa.selenium.TimeoutException` (причина: `NoSuchElementException: Unable to locate element: {"method":"css selector","selector":"[data-test='promo-code-banner']"}`, таймаут `2 seconds`, интервал опроса `500 ms`).
- **Категория Allure:** **`Test defects`** (`broken`) — тест упал **не на проверке (`Assertion`)**, а из-за невозможности выполнить действие/поиск элемента в UI.
- **Логи браузера (`d851028edca27f4d.txt`, `760` Б):** дополнительно содержат два фоновых ответа `401 (Unauthorized)` от сторонней телеметрии `https://events.backtrace.io/api/...`, не связанных с отсутствием локатора.
- **Возможные причины в реальном проекте:** устаревший или опечатанный CSS-локатор, изменение атрибута `data-test` фронтендом, недостаточный таймаут ожидания либо непопадание на нужную страницу/отсутствие фича-флага промо-баннера.

---

## 5. Полный реестр всех 23 тестов (из `target/allure-report`)

| № | Набор | Название теста | Статус | Severity | Длит., мс | Шаги (топ/всего) | Вложения |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | Demo | `[Demo Broken] Поиск несуществующего промо-баннера — TimeoutException` | `broken` | `normal` | `4 840` | `2/6` | `2` |
| 2 | UI | `[Var 4] Начало оформления заказа — отображается форма ввода информации` | `passed` | `critical` | `3 667` | `4/9` | `2` |
| 3 | Demo | `[Demo Failed] Проверка заголовка каталога — ожидается 'Catalog' вместо 'Products'` | `failed` | `critical` | `3 536` | `1/5` | `2` |
| 4 | UI | `[Var 4] Проверка содержимого корзины — название соответствует добавленному товару` | `passed` | `normal` | `3 476` | `3/7` | `2` |
| 5 | UI | `[Var 3] Удаление товара из корзины — товар исчезает из корзины` | `passed` | `normal` | `3 466` | `4/8` | `2` |
| 6 | UI | `[Var 2] Выход из системы — после Logout отображается поле ввода логина` | `passed` | `normal` | `3 368` | `2/6` | `2` |
| 7 | UI | `[Var 3] Фильтрация 'Price (high to low)' — первый товар стоит $49.99` | `passed` | `minor` | `3 351` | `2/6` | `3` |
| 8 | UI | `[Var 1] Добавление первого товара в корзину — бейдж '1' и кнопка 'Remove'` | `passed` | `critical` | `3 332` | `2/6` | `3` |
| 9 | UI | `[Var 1] Успешный логин — отображается заголовок 'Products'` | `passed` | `blocker` | `3 137` | `1/5` | `2` |
| 10 | UI | `[Var 2] Логин с неверным паролем — отображается сообщение об ошибке` | `passed` | `normal` | `2 685` | `1/4` | `2` |
| 11 | API | `[Var 2] PUT /booking/{id} — полное обновление бронирования с авторизацией` | `passed` | `critical` | `2 441` | `4/5` | `8` |
| 12 | API | `[Var 2] PATCH /booking/{id} — частичное обновление имени без изменения остальных полей` | `passed` | `normal` | `1 940` | `3/4` | `6` |
| 13 | API | `[Var 4] DELETE /booking/{id} — удаление бронирования и проверка 404 после удаления` | `passed` | `critical` | `1 857` | `3/4` | `6` |
| 14 | API | `[Var 3] POST /booking → GET /booking/{id} — создание и получение бронирования в одном тесте` | `passed` | `critical` | `1 855` | `3/4` | `6` |
| 15 | API | `[Var 1] GET /booking/{id} — получение бронирования по ID из списка` | `passed` | `critical` | `1 563` | `2/2` | `4` |
| 16 | API | `[Var 4] POST /booking — набор #2: Maria Sokolova, цена=1200, депозит=false, доп.=Late Checkout` | `passed` | `minor` | `1 263` | `2/3` | `4` |
| 17 | API | `[Var 4] POST /booking — набор #1: Ivan Kabanov, цена=250, депозит=true, доп.=Breakfast` | `passed` | `minor` | `1 252` | `2/3` | `4` |
| 18 | API | `[Var 4] POST /booking — набор #3: Dmitry Volkov, цена=1, депозит=true, доп.=null` | `passed` | `minor` | `1 245` | `2/3` | `4` |
| 19 | API | `[Var 2] POST /booking — создание нового бронирования с динамическим именем` | `passed` | `critical` | `1 239` | `2/3` | `4` |
| 20 | API | `[Var 1] POST /auth — создание токена аутентификации` | `passed` | `blocker` | `656` | `1/1` | `2` |
| 21 | API | `[Var 1] GET /booking — получение непустого списка ID бронирований` | `passed` | `normal` | `648` | `1/1` | `2` |
| 22 | API | `[Var 3] GET /ping — проверка работоспособности API (201 Created)` | `passed` | `blocker` | `618` | `1/1` | `2` |
| 23 | API | `[Var 3] GET /booking/{nonExistentId} — негативный сценарий (404 Not Found)` | `passed` | `normal` | `608` | `1/1` | `2` |

---

## 6. Выводы

1. В единый проект `qa-labs/lab4-6-java-autotests` корректно интегрированы Allure Framework (`2.29.1`), `allure-rest-assured`, `junit-platform-suite` (`1.11.4`), `aspectjweaver` (`1.9.22.1`) с `-javaagent` и `allure-maven` (`2.18.0`).
2. Все 23 теста в полном отчёте имеют записанные шаги `@Step` (97 шагов суммарно), HTTP-вложения `Request`/`Response` (для API-тестов), а также автоматические и ручные скриншоты + логи консоли браузера (для UI-тестов).
3. Подтверждён чистый регрессионный прогон Лаб. 4 и Лаб. 5 (`21/21 PASS`, `BUILD SUCCESS`), сгенерированы реальные HTML-отчёты `target/allure-report` (`21 passed`, `1 failed`, `1 broken`) и `target/allure-report-smoke` (`7/7 passed`), сняты реальные скриншоты всех требуемых вкладок и даны точные ответы по **всем 4 вариантам**.
