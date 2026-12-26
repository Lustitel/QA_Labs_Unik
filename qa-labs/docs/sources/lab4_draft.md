# Лабораторная работа №4. Автоматизация API: Java, REST-Assured и JUnit 5

**Исполнитель:** Кабанов А.А.
**Группа:** ММБ-304
**Стенд:** `https://restful-booker.herokuapp.com/`
**Стек:** JDK 17 (`Eclipse Adoptium 17.0.21.1+2`), Maven `3.9.16`, JUnit 5 (`5.11.4`), REST-Assured (`5.5.7`), Jackson (`2.18.13`)
**Охват вариантов:** все 4 варианта (Варианты 1, 2, 3, 4)
**Теоретическая основа:** Лекция 4 («Автоматизация тестирования: стратегия и API»), Лекция 5 («Автоматизация тестирования: UI и отчёты»)
**Статус:** чистовая версия (код-аудит пройден, прогон `mvn clean test -B` подтверждён: `13/13 PASS`)

---

## 1. Структура Maven-проекта и зависимости

Единый Maven-проект размещён в каталоге `qa-labs/lab4-6-java-autotests/` и рассчитан на последовательное расширение в рамках Лабораторных работ №4, №5 и №6. На этапе Лаб. 4 в `pom.xml` подключены исключительно библиотеки для автоматизации REST API (Selenium WebDriver и Allure Framework добавляются в Лаб. 5 и Лаб. 6 соответственно).

```text
qa-labs/lab4-6-java-autotests/
├── pom.xml
├── README.md
└── src/test/
    ├── resources/
    │   └── config.properties          # base.url, demo credentials, SLA (10000 мс)
    └── java/ru/omsu/qa/
        ├── config/
        │   └── ApiSpecs.java          # Константы путей/заголовков, Request/Response Specifications
        ├── model/
        │   ├── AuthRequest.java       # POJO для POST /auth
        │   ├── Booking.java           # POJO бронирования (@JsonInclude(NON_NULL) для PATCH)
        │   ├── BookingDates.java      # POJO checkin / checkout
        │   └── BookingResponse.java   # POJO ответа POST /booking (bookingid + booking)
        ├── api/
        │   ├── AuthApiClient.java     # POST /auth → raw Response (без assertions)
        │   └── BookingApiClient.java  # ping, getAllBookings, getBookingById, create, put, patch, delete
        └── tests/api/
            └── RestfulBookerApiTest.java
```

### Зависимости и плагины (`pom.xml`)

| Тип | GroupId : ArtifactId | Версия | Scope / Назначение |
| :--- | :--- | :--- | :--- |
| Зависимость | `org.junit.jupiter:junit-jupiter` | `5.11.4` | `test` — JUnit 5 (включает `junit-jupiter-api`, `junit-jupiter-engine`, `junit-jupiter-params` для `@ParameterizedTest`) |
| Зависимость | `io.rest-assured:rest-assured` | `5.5.7` | `test` — DSL `given-when-then`, спецификации запросов/ответов, JSON Path и Hamcrest-матчеры |
| Зависимость | `com.fasterxml.jackson.core:jackson-databind` | `2.18.13` | `test` — автоматическая сериализация и десериализация POJO (`@JsonInclude(NON_NULL)`, `@JsonIgnoreProperties`) |
| Плагин | `org.apache.maven.plugins:maven-compiler-plugin` | `3.13.0` | Компиляция с `source=17`, `target=17`, `encoding=UTF-8` |
| Плагин | `org.apache.maven.plugins:maven-surefire-plugin` | `3.5.6` | Запуск JUnit 5 тестов с `<argLine>-Dfile.encoding=UTF-8</argLine>` |

> *Настройки проекта:* `<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>`, `<maven.compiler.source>17</maven.compiler.source>`, `<maven.compiler.target>17</maven.compiler.target>`.

---

## 2. Матрица покрытия всех 4 вариантов

Все сценарии Postman-коллекции из Лабораторной работы №3 перенесены в независимые, идемпотентные JUnit 5 автотесты класса `ru.omsu.qa.tests.api.RestfulBookerApiTest`.

| Вариант | Требование из задания | Метод в RestfulBookerApiTest | HTTP-метод и эндпоинт | Проверяемый контракт |
| :--- | :--- | :--- | :--- | :--- |
| **Вариант 1** | Получение списка бронирований | `shouldReturnBookingsList` | `GET /booking` | `jsonOkResponseSpec()` (`200 OK`, `Content-Type: application/json`, время `< 10000 мс`), непустой массив, каждый `bookingid > 0` |
| **Вариант 1** | Получение бронирования по ID (из ответа списка) | `shouldReturnBookingByIdFromList` | `GET /booking` → `GET /booking/{id}` | `jsonOkResponseSpec()`, `bookingid > 0`, присутствуют поля `firstname`, `lastname`, `bookingdates.checkin`, `bookingdates.checkout`, успешная десериализация в `Booking` |
| **Вариант 1** | Создание токена аутентификации | `shouldCreateAuthToken` | `POST /auth` | `jsonOkResponseSpec()`, тело содержит поле `token`, значение не `null` и не пустое (`!token.isBlank()`) |
| **Вариант 2** | Создание нового бронирования | `shouldCreateBooking` | `POST /booking` | Динамическое имя `User_<random>` (аналог Pre-request Script из Лаб. 3), `jsonOkResponseSpec()`, `bookingid > 0`, полное равенство `expectedBooking` и `created.getBooking()` |
| **Вариант 2** | Полное обновление бронирования (PUT) | `shouldFullyUpdateBookingWithPut` | `POST /booking` → `PUT /booking/{id}` → `GET /booking/{id}` | Авторизация через `Cookie: token=<token>`, `jsonOkResponseSpec()`, все поля в ответе `PUT` и последующем `GET` совпадают с `updatedBooking` |
| **Вариант 2** | Частичное обновление бронирования (PATCH) | `shouldPartiallyUpdateBookingWithPatch` | `POST /booking` → `PATCH /booking/{id}` | Сериализуется только `firstname` благодаря `@JsonInclude(NON_NULL)`, `jsonOkResponseSpec()`, `firstname == "UpdatedName"`, остальные поля (`lastname`, `totalprice`, `depositpaid`, `bookingdates`, `additionalneeds`) не изменились |
| **Вариант 3** | Проверка здоровья API (ping) | `shouldConfirmApiIsAliveViaPing` | `GET /ping` | `createdResponseSpec()` (`201 Created`, время `< 10000 мс`), тело ответа равно `"Created"` |
| **Вариант 3** | Негативный сценарий (несуществующее бронирование) | `shouldReturn404ForNonExistentBooking` | `GET /booking/99999999` | `notFoundResponseSpec()` (`404 Not Found`, время `< 10000 мс`), тело ответа равно `"Not Found"` |
| **Вариант 3** | Создание и получение бронирования в одном тесте | `shouldCreateAndRetrieveBookingInSingleTest` | `POST /booking` → `GET /booking/{id}` | `jsonOkResponseSpec()`, `bookingid > 0`, объект `Booking`, возвращённый `GET`, полностью совпадает с созданным |
| **Вариант 4** | Удаление бронирования | `shouldDeleteBookingAndReturn404Afterwards` | `POST /booking` → `DELETE /booking/{id}` → `GET /booking/{id}` | `DELETE` с `Cookie: token=<token>` возвращает `201 Created` и `"Created"`, повторный `GET` возвращает `404 Not Found` и `"Not Found"` |
| **Вариант 4** | Использование спецификаций Request и Response | Все тесты (`ApiSpecs`) | Все эндпоинты | Переиспользование `baseRequestSpec`, `acceptJsonRequestSpec`, `jsonRequestSpec`, `authorizedRequestSpec`, `authorizedJsonRequestSpec`, `jsonOkResponseSpec`, `createdResponseSpec`, `notFoundResponseSpec` |
| **Вариант 4** | Параметризация данных для создания бронирования | `shouldCreateBookingsWithParameterizedData` | `POST /booking` (×3 набора) | `@ParameterizedTest` + `@MethodSource("bookingCreationData")`: стандартный кейс (`Ivan Kabanov`, `250`, `true`, `Breakfast`), без депозита (`Maria Sokolova`, `1200`, `false`, `Late Checkout`), граничный кейс (`Dmitry Volkov`, `1`, `true`, `additionalneeds = null`) |

---

## 3. Архитектурные решения и ключевые листинги кода

### 3.1. Применённые практики (по Лекциям 4 и 5)

1. **Page Object-like паттерн для API:** HTTP-запросы инкапсулированы в `AuthApiClient` и `BookingApiClient`, каждый метод возвращает raw `Response`. **Код-аудит** подтвердил `0` вхождений `Assertions`, `assert*`, `.then(`, `Matchers`, `hamcrest` и `statusCode(` в обоих API-клиентах — все проверки сосредоточены строго в `RestfulBookerApiTest`.
2. **Внешняя конфигурация:** параметры `base.url`, `auth.username`, `auth.password` и `response.max-time-ms` вынесены в `src/test/resources/config.properties` с приоритетом разрешения `-D<key>` → переменная окружения → `config.properties` → значение по умолчанию.
3. **POJO-контракт и безопасный `PATCH`:** поля `totalprice` (`Integer`) и `depositpaid` (`Boolean`) объявлены ссылочными типами, класс `Booking` помечен `@JsonInclude(JsonInclude.Include.NON_NULL)` и `@JsonIgnoreProperties(ignoreUnknown = true)`. Статический метод `Booking.withFirstName(...)` формирует минимальный payload `{"firstname": "UpdatedName"}` без затирания остальных полей.
4. **Независимость, идемпотентность и очистка данных:** каждый мутирующий тест создаёт собственную запись (не зависит от порядка запуска), добавляет её `bookingid` в список `createdBookingIds` и удаляет в `@AfterEach`. В `shouldDeleteBookingAndReturn404Afterwards` ID удаляется из списка после успешного `DELETE`, чтобы не отправлять избыточный повторный запрос в `@AfterEach`.
5. **Логирование при сбоях:** в `@BeforeAll` включён `RestAssured.enableLoggingOfRequestAndResponseIfValidationFails()`, поэтому успешные прогоны не засоряют лог, а при падении проверки выводятся полный запрос и ответ.

### 3.2. Листинг `ApiSpecs.java` (спецификации Request и Response)

```java
    public static final String HEADER_ACCEPT = "Accept";
    public static final String HEADER_COOKIE = "Cookie";
    public static final String MEDIA_TYPE_JSON = "application/json";
    public static final String TOKEN_COOKIE_PREFIX = "token=";

    private static final RequestSpecification BASE_REQUEST_SPEC = new RequestSpecBuilder()
            .setBaseUri(BASE_URL)
            .build();

    private static final RequestSpecification ACCEPT_JSON_REQUEST_SPEC = new RequestSpecBuilder()
            .addRequestSpecification(BASE_REQUEST_SPEC)
            .addHeader(HEADER_ACCEPT, MEDIA_TYPE_JSON)
            .build();

    // Используем явный заголовок Accept: application/json вместо setAccept(ContentType.JSON),
    // т.к. REST-Assured иначе добавляет несколько типов (javascript/text/json),
    // на что Restful-Booker отвечает 418 I'm a teapot.
    private static final RequestSpecification JSON_REQUEST_SPEC = new RequestSpecBuilder()
            .addRequestSpecification(ACCEPT_JSON_REQUEST_SPEC)
            .setContentType(ContentType.JSON)
            .build();

    private static final ResponseSpecification JSON_OK_RESPONSE_SPEC = new ResponseSpecBuilder()
            .expectStatusCode(200)
            .expectContentType(ContentType.JSON)
            .expectResponseTime(lessThan(MAX_RESPONSE_TIME_MS))
            .build();

    private static final ResponseSpecification CREATED_RESPONSE_SPEC = new ResponseSpecBuilder()
            .expectStatusCode(201)
            .expectResponseTime(lessThan(MAX_RESPONSE_TIME_MS))
            .build();

    private static final ResponseSpecification NOT_FOUND_RESPONSE_SPEC = new ResponseSpecBuilder()
            .expectStatusCode(404)
            .expectResponseTime(lessThan(MAX_RESPONSE_TIME_MS))
            .build();

    public static RequestSpecification authorizedRequestSpec(String token) {
        return new RequestSpecBuilder()
                .addRequestSpecification(BASE_REQUEST_SPEC)
                .addHeader(HEADER_COOKIE, TOKEN_COOKIE_PREFIX + token)
                .build();
    }

    public static RequestSpecification authorizedJsonRequestSpec(String token) {
        return new RequestSpecBuilder()
                .addRequestSpecification(JSON_REQUEST_SPEC)
                .addHeader(HEADER_COOKIE, TOKEN_COOKIE_PREFIX + token)
                .build();
    }
```

### 3.3. Листинг `BookingApiClient.java` (Page Object-like клиент без assertions)

```java
public class BookingApiClient {

    public Response ping() {
        return given()
                .spec(ApiSpecs.baseRequestSpec())
                .when()
                .get(ApiSpecs.PING_PATH);
    }

    public Response getAllBookings() {
        return given()
                .spec(ApiSpecs.acceptJsonRequestSpec())
                .when()
                .get(ApiSpecs.BOOKING_PATH);
    }

    public Response getBookingById(int bookingId) {
        return given()
                .spec(ApiSpecs.acceptJsonRequestSpec())
                .pathParam("id", bookingId)
                .when()
                .get(ApiSpecs.BOOKING_BY_ID_PATH);
    }

    public Response createBooking(Booking booking) {
        return given()
                .spec(ApiSpecs.jsonRequestSpec())
                .body(booking)
                .when()
                .post(ApiSpecs.BOOKING_PATH);
    }

    public Response updateBooking(int bookingId, Booking booking, String token) {
        return given()
                .spec(ApiSpecs.authorizedJsonRequestSpec(token))
                .pathParam("id", bookingId)
                .body(booking)
                .when()
                .put(ApiSpecs.BOOKING_BY_ID_PATH);
    }

    public Response partialUpdateBooking(int bookingId, Booking partialBooking, String token) {
        return given()
                .spec(ApiSpecs.authorizedJsonRequestSpec(token))
                .pathParam("id", bookingId)
                .body(partialBooking)
                .when()
                .patch(ApiSpecs.BOOKING_BY_ID_PATH);
    }

    public Response deleteBooking(int bookingId, String token) {
        return given()
                .spec(ApiSpecs.authorizedRequestSpec(token))
                .pathParam("id", bookingId)
                .when()
                .delete(ApiSpecs.BOOKING_BY_ID_PATH);
    }
}
```

### 3.4. Фрагменты `RestfulBookerApiTest.java` (`@AfterEach`, `@ParameterizedTest`, `@MethodSource`)

```java
    @AfterEach
    void tearDown() {
        for (Integer bookingId : createdBookingIds) {
            Response deleteResponse = bookingApiClient.deleteBooking(bookingId, authToken);
            int status = deleteResponse.statusCode();
            if (status != 201 && status != 404 && status != 405) {
                throw new AssertionError(
                        "Не удалось очистить тестовое бронирование id=" + bookingId + ", HTTP статус: " + status
                );
            }
        }
        createdBookingIds.clear();
    }

    @ParameterizedTest(name = "[Var 4] POST /booking — набор #{index}: {0} {1}, цена={2}, депозит={3}, доп.={6}")
    @MethodSource("bookingCreationData")
    @DisplayName("[Var 4] POST /booking — параметризованное создание бронирований")
    void shouldCreateBookingsWithParameterizedData(
            String firstname,
            String lastname,
            int totalprice,
            boolean depositpaid,
            String checkin,
            String checkout,
            String additionalneeds
    ) {
        Booking expectedBooking = new Booking(
                firstname,
                lastname,
                totalprice,
                depositpaid,
                new BookingDates(checkin, checkout),
                additionalneeds
        );

        BookingResponse created = createBookingAndTrack(expectedBooking);

        assertTrue(created.getBookingid() > 0, "bookingid должен быть положительным числом");
        assertEquals(expectedBooking, created.getBooking(), "Тело созданного бронирования должно совпадать с параметрами");
    }

    private static Stream<Arguments> bookingCreationData() {
        return Stream.of(
                Arguments.of("Ivan", "Kabanov", 250, true, "2026-05-01", "2026-05-10", "Breakfast"),
                Arguments.of("Maria", "Sokolova", 1200, false, "2026-07-15", "2026-07-22", "Late Checkout"),
                Arguments.of("Dmitry", "Volkov", 1, true, "2026-09-01", "2026-09-02", null)
        );
    }
```

---

## 4. Особенность стенда, выявленная при реальном прогоне

При первом запуске `mvn clean test -B` **9 из 13 тестов** упали с одинаковой ошибкой контракта:

```text
2 expectations failed.
Expected status code <200> but was <418>.
Expected content-type "JSON" doesn't match actual content-type "text/plain; charset=utf-8".
```

Диагностический вывод REST-Assured (`enableLoggingOfRequestAndResponseIfValidationFails()`) показал точную причину:

```text
Headers:    Accept=application/json, application/javascript, text/javascript, text/json
HTTP/1.1 418 I'm a teapot
I'm a Teapot
```

**Причина:** вызов `.setAccept(ContentType.JSON)` (и `.accept(ContentType.JSON)`) в REST-Assured подставляет список из четырёх MIME-типов (`application/json, application/javascript, text/javascript, text/json`), тогда как сервер `restful-booker.herokuapp.com` строго проверяет заголовок `Accept` и на составное значение отвечает `418 I'm a teapot` (при этом `GET /ping`, `POST /auth` и `GET /booking/99999999` прошли, а запросы с обработкой `Accept` на `/booking` были отклонены).

**Исправление:** в `ApiSpecs.java` введены константы `HEADER_ACCEPT = "Accept"` и `MEDIA_TYPE_JSON = "application/json"`, выделена спецификация `ACCEPT_JSON_REQUEST_SPEC` с явным `.addHeader(HEADER_ACCEPT, MEDIA_TYPE_JSON)`, от которой наследуется `JSON_REQUEST_SPEC`. В `BookingApiClient.java` методы `getAllBookings()` и `getBookingById(int)` переведены на `ApiSpecs.acceptJsonRequestSpec()`. После правки все **13 из 13** тестовых запусков прошли без единой ошибки.

---

## 5. Результаты реального прогона и выводы

### 5.1. Полный вывод `mvn clean test -B` (сохранён в `qa-labs/docs/sources/lab4_mvn_output.txt`)

```text
[INFO] Scanning for projects...
[INFO]
[INFO] ------------------< ru.omsu.qa:lab4-6-java-autotests >------------------
[INFO] Building QA Autotests - Labs 4-6 1.0-SNAPSHOT
[INFO]   from pom.xml
[INFO] --------------------------------[ jar ]---------------------------------
[INFO]
[INFO] --- clean:3.2.0:clean (default-clean) @ lab4-6-java-autotests ---
[INFO] Deleting E:\Уник\TestingUniver\qa-labs\lab4-6-java-autotests\target
[INFO]
[INFO] --- resources:3.4.0:resources (default-resources) @ lab4-6-java-autotests ---
[INFO] skip non existing resourceDirectory E:\Уник\TestingUniver\qa-labs\lab4-6-java-autotests\src\main\resources
[INFO]
[INFO] --- compiler:3.13.0:compile (default-compile) @ lab4-6-java-autotests ---
[INFO] No sources to compile
[INFO]
[INFO] --- resources:3.4.0:testResources (default-testResources) @ lab4-6-java-autotests ---
[INFO] Copying 1 resource from src\test\resources to target\test-classes
[INFO]
[INFO] --- compiler:3.13.0:testCompile (default-testCompile) @ lab4-6-java-autotests ---
[INFO] Recompiling the module because of changed source code.
[INFO] Compiling 8 source files with javac [debug target 17] to target\test-classes
[INFO]
[INFO] --- surefire:3.5.6:test (default-test) @ lab4-6-java-autotests ---
[INFO] Using auto detected provider org.apache.maven.surefire.junitplatform.JUnitPlatformProvider
[INFO]
[INFO] -------------------------------------------------------
[INFO]  T E S T S
[INFO] -------------------------------------------------------
[INFO] Running Restful-Booker API — Лабораторная работа №4 (Все 4 варианта)
[INFO] Tests run: 13, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 20.06 s -- in Restful-Booker API — Лабораторная работа №4 (Все 4 варианта)
[INFO]
[INFO] Results:
[INFO]
[INFO] Tests run: 13, Failures: 0, Errors: 0, Skipped: 0
[INFO]
[INFO] ------------------------------------------------------------------------
[INFO] BUILD SUCCESS
[INFO] ------------------------------------------------------------------------
[INFO] Total time:  22.949 s
[INFO] Finished at: 2026-12-24T19:04:20+06:00
[INFO] ------------------------------------------------------------------------
```

### 5.2. Детализация по каждому тесту (из Surefire XML-отчёта)

| Тестовый метод | Время, с | Статус |
| :--- | :--- | :--- |
| `shouldReturnBookingsList` | `0.753` | PASS |
| `shouldReturnBookingByIdFromList` | `1.631` | PASS |
| `shouldCreateAuthToken` | `0.631` | PASS |
| `shouldCreateBooking` | `1.229` | PASS |
| `shouldFullyUpdateBookingWithPut` | `2.438` | PASS |
| `shouldPartiallyUpdateBookingWithPatch` | `1.945` | PASS |
| `shouldConfirmApiIsAliveViaPing` | `0.614` | PASS |
| `shouldReturn404ForNonExistentBooking` | `0.607` | PASS |
| `shouldCreateAndRetrieveBookingInSingleTest` | `1.846` | PASS |
| `shouldDeleteBookingAndReturn404Afterwards` | `1.832` | PASS |
| `shouldCreateBookingsWithParameterizedData[1]` (`Ivan Kabanov`, `250`, `Breakfast`) | `1.238` | PASS |
| `shouldCreateBookingsWithParameterizedData[2]` (`Maria Sokolova`, `1200`, `Late Checkout`) | `1.240` | PASS |
| `shouldCreateBookingsWithParameterizedData[3]` (`Dmitry Volkov`, `1`, `null`) | `1.234` | PASS |

> *Примечание к локальному окружению:* на рабочей станции в системном `PATH` указана JRE 1.8, тогда как JDK 17 (`Eclipse Adoptium jdk-17.0.21.1+2`) и Apache Maven `3.9.16` установлены в `C:\Users\Artemiy\AppData\Local\Programs\`. Прогон выполнен с явным заданием `JAVA_HOME`, `PATH` и `MAVEN_OPTS=-Dfile.encoding=UTF-8` (`chcp 65001`).

### 5.3. Краткие выводы

1. Создан расширяемый Maven-проект (`Java 17`, `JUnit 5`, `REST-Assured`, `Jackson`) с разделением конфигурации (`ApiSpecs`), моделей (`model`), клиентов (`api`) и тестов (`tests.api`).
2. Все сценарии Postman-коллекции из Лаб. 3 и все 4 варианта Лаб. 4 перенесены в автотесты; программный аудит подтвердил отсутствие проверок (`Assertions` / `.then()`) внутри `AuthApiClient` и `BookingApiClient`.
3. В ходе реального запуска выявлено и устранено поведение `418 I'm a teapot` стенда Restful-Booker при составном заголовке `Accept` от REST-Assured.
4. Контрольный прогон `mvn clean test -B` завершился со статусом **`BUILD SUCCESS`**: **`13 / 13 PASS`**, `0` Failures, `0` Errors, `0` Skipped (`EXIT_CODE=0`, время выполнения тестов `20.06 s`, сборка целиком `22.949 s`).
5. Проект готов к расширению в Лабораторной работе №5 (добавление Selenium WebDriver и Page Object для `saucedemo.com`) и Лабораторной работе №6 (подключение Allure Framework).
