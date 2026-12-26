package ru.omsu.qa.tests.api;

import io.qameta.allure.Description;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Link;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import io.qameta.allure.Step;
import io.qameta.allure.Story;
import io.qameta.allure.TmsLink;
import io.restassured.RestAssured;
import io.restassured.response.Response;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import ru.omsu.qa.api.AuthApiClient;
import ru.omsu.qa.api.BookingApiClient;
import ru.omsu.qa.config.ApiSpecs;
import ru.omsu.qa.model.AuthRequest;
import ru.omsu.qa.model.Booking;
import ru.omsu.qa.model.BookingDates;
import ru.omsu.qa.model.BookingResponse;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.stream.Stream;

import static org.hamcrest.Matchers.empty;
import static org.hamcrest.Matchers.equalTo;
import static org.hamcrest.Matchers.everyItem;
import static org.hamcrest.Matchers.greaterThan;
import static org.hamcrest.Matchers.is;
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.notNullValue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Автотесты REST API Restful-Booker (перенос сценариев Лабораторной работы №3 в код).
 * Покрывает все 4 варианта Лабораторной работы №4 с соблюдением принципов
 * независимости, идемпотентности и очистки тестовых данных.
 */
@Epic("Restful-Booker API")
@Link(name = "Restful-Booker API Docs", url = "https://restful-booker.herokuapp.com/apidoc/index.html")
@Tag("api")
@Tag("regression")
@DisplayName("Restful-Booker API — Лабораторная работа №4 (Все 4 варианта)")
class RestfulBookerApiTest {

    private static final int NON_EXISTENT_BOOKING_ID = 99_999_999;

    private static AuthApiClient authApiClient;
    private static BookingApiClient bookingApiClient;
    private static String authToken;

    private final List<Integer> createdBookingIds = new ArrayList<>();

    @BeforeAll
    static void setUp() {
        RestAssured.enableLoggingOfRequestAndResponseIfValidationFails();
        authApiClient = new AuthApiClient();
        bookingApiClient = new BookingApiClient();
        authToken = requestValidToken();
    }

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

    // ======================== ВАРИАНТ 1 ========================

    @Test
    @Feature("Получение бронирований")
    @Story("Список всех бронирований")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("RB-001")
    @Tag("var1")
    @Tag("smoke")
    @DisplayName("[Var 1] GET /booking — получение непустого списка ID бронирований")
    @Description("Проверяет, что GET /booking возвращает HTTP 200, JSON-массив непустой и каждый bookingid > 0.")
    void shouldReturnBookingsList() {
        Response response = bookingApiClient.getAllBookings();

        response.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("$", not(empty()))
                .body("bookingid", everyItem(greaterThan(0)));
    }

    @Test
    @Feature("Получение бронирований")
    @Story("Получение бронирования по ID")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("RB-002")
    @Tag("var1")
    @DisplayName("[Var 1] GET /booking/{id} — получение бронирования по ID из списка")
    @Description("Запрашивает список бронирований, берёт первый ID и проверяет контракт ответа GET /booking/{id}.")
    void shouldReturnBookingByIdFromList() {
        Response listResponse = bookingApiClient.getAllBookings();
        listResponse.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("$", not(empty()));

        int existingBookingId = listResponse.jsonPath().getInt("[0].bookingid");
        assertTrue(existingBookingId > 0, "ID первого бронирования должен быть положительным");

        Response bookingResponse = bookingApiClient.getBookingById(existingBookingId);
        bookingResponse.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("firstname", notNullValue())
                .body("lastname", notNullValue())
                .body("bookingdates", notNullValue());

        Booking booking = bookingResponse.as(Booking.class);
        assertNotNull(booking.getFirstname(), "Поле firstname должно присутствовать");
        assertNotNull(booking.getLastname(), "Поле lastname должно присутствовать");
        assertNotNull(booking.getBookingdates(), "Объект bookingdates должен присутствовать");
        assertNotNull(booking.getBookingdates().getCheckin(), "Дата checkin должна присутствовать");
        assertNotNull(booking.getBookingdates().getCheckout(), "Дата checkout должна присутствовать");
    }

    @Test
    @Feature("Аутентификация")
    @Story("Создание токена доступа")
    @Severity(SeverityLevel.BLOCKER)
    @TmsLink("RB-003")
    @Tag("var1")
    @Tag("smoke")
    @DisplayName("[Var 1] POST /auth — создание токена аутентификации")
    @Description("Проверяет, что POST /auth с валидными учётными данными возвращает HTTP 200 и непустой token.")
    void shouldCreateAuthToken() {
        AuthRequest authRequest = new AuthRequest(ApiSpecs.DEFAULT_USERNAME, ApiSpecs.DEFAULT_PASSWORD);
        Response response = authApiClient.createToken(authRequest);

        response.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("token", notNullValue());

        String token = response.jsonPath().getString("token");
        assertNotNull(token, "Токен не должен быть null");
        assertFalse(token.isBlank(), "Токен не должен быть пустым");
    }

    // ======================== ВАРИАНТ 2 ========================

    @Test
    @Feature("Управление бронированиями (CRUD)")
    @Story("Создание бронирования")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("RB-004")
    @Tag("var2")
    @DisplayName("[Var 2] POST /booking — создание нового бронирования с динамическим именем")
    @Description("Создаёт бронирование со случайно сгенерированным firstname и сверяет все поля ответа с запросом.")
    void shouldCreateBooking() {
        Booking expectedBooking = buildDynamicBooking("Kabanov", 250, true, "2026-05-01", "2026-05-10", "Breakfast");

        BookingResponse created = createBookingAndTrack(expectedBooking);

        assertTrue(created.getBookingid() > 0, "bookingid должен быть положительным числом");
        assertEquals(expectedBooking, created.getBooking(), "Созданное бронирование должно совпадать с отправленным");
    }

    @Test
    @Feature("Управление бронированиями (CRUD)")
    @Story("Полное обновление бронирования (PUT)")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("RB-005")
    @Tag("var2")
    @DisplayName("[Var 2] PUT /booking/{id} — полное обновление бронирования с авторизацией")
    @Description("Создаёт бронирование, обновляет все поля через PUT с Cookie token и проверяет сохранение через GET.")
    void shouldFullyUpdateBookingWithPut() {
        Booking initialBooking = buildDynamicBooking("Kabanov", 250, true, "2026-05-01", "2026-05-10", "Breakfast");
        int bookingId = createBookingAndTrack(initialBooking).getBookingid();

        Booking updatedBooking = new Booking(
                "Alexey",
                "Petrov",
                390,
                false,
                new BookingDates("2026-06-10", "2026-06-18"),
                "Late Checkout"
        );

        Response putResponse = bookingApiClient.updateBooking(bookingId, updatedBooking, authToken);
        putResponse.then()
                .spec(ApiSpecs.jsonOkResponseSpec());

        Booking putResult = putResponse.as(Booking.class);
        assertEquals(updatedBooking, putResult, "Ответ PUT должен содержать все обновлённые поля");

        Response getResponse = bookingApiClient.getBookingById(bookingId);
        getResponse.then().spec(ApiSpecs.jsonOkResponseSpec());
        assertEquals(updatedBooking, getResponse.as(Booking.class), "Изменения PUT должны сохраняться на сервере");
    }

    @Test
    @Feature("Управление бронированиями (CRUD)")
    @Story("Частичное обновление бронирования (PATCH)")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("RB-006")
    @Tag("var2")
    @DisplayName("[Var 2] PATCH /booking/{id} — частичное обновление имени без изменения остальных полей")
    @Description("Обновляет только поле firstname через PATCH и убеждается, что остальные поля не изменились.")
    void shouldPartiallyUpdateBookingWithPatch() {
        Booking initialBooking = new Booking(
                "Alexey",
                "Petrov",
                390,
                false,
                new BookingDates("2026-06-10", "2026-06-18"),
                "Late Checkout"
        );
        int bookingId = createBookingAndTrack(initialBooking).getBookingid();

        String newFirstName = "UpdatedName";
        Booking patchPayload = Booking.withFirstName(newFirstName);

        Response patchResponse = bookingApiClient.partialUpdateBooking(bookingId, patchPayload, authToken);
        patchResponse.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("firstname", equalTo(newFirstName))
                .body("lastname", equalTo(initialBooking.getLastname()))
                .body("totalprice", equalTo(initialBooking.getTotalprice()))
                .body("depositpaid", equalTo(initialBooking.getDepositpaid()));

        Booking patchedBooking = patchResponse.as(Booking.class);
        Booking expectedAfterPatch = new Booking(
                newFirstName,
                initialBooking.getLastname(),
                initialBooking.getTotalprice(),
                initialBooking.getDepositpaid(),
                initialBooking.getBookingdates(),
                initialBooking.getAdditionalneeds()
        );
        assertEquals(expectedAfterPatch, patchedBooking, "PATCH должен обновить только firstname");
    }

    // ======================== ВАРИАНТ 3 ========================

    @Test
    @Feature("Мониторинг и доступность")
    @Story("Health Check (ping)")
    @Severity(SeverityLevel.BLOCKER)
    @TmsLink("RB-007")
    @Tag("var3")
    @Tag("smoke")
    @DisplayName("[Var 3] GET /ping — проверка работоспособности API (201 Created)")
    @Description("Проверяет доступность сервиса Restful-Booker: GET /ping должен вернуть HTTP 201 и тело 'Created'.")
    void shouldConfirmApiIsAliveViaPing() {
        Response response = bookingApiClient.ping();

        response.then()
                .spec(ApiSpecs.createdResponseSpec())
                .body(is("Created"));
    }

    @Test
    @Feature("Получение бронирований")
    @Story("Негативный сценарий (404 Not Found)")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("RB-008")
    @Tag("var3")
    @Tag("negative")
    @DisplayName("[Var 3] GET /booking/{nonExistentId} — негативный сценарий (404 Not Found)")
    @Description("Проверяет, что запрос несуществующего бронирования возвращает HTTP 404 и тело 'Not Found'.")
    void shouldReturn404ForNonExistentBooking() {
        Response response = bookingApiClient.getBookingById(NON_EXISTENT_BOOKING_ID);

        response.then()
                .spec(ApiSpecs.notFoundResponseSpec())
                .body(is("Not Found"));
    }

    @Test
    @Feature("Управление бронированиями (CRUD)")
    @Story("Создание и получение в одном сценарии")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("RB-009")
    @Tag("var3")
    @Tag("smoke")
    @DisplayName("[Var 3] POST /booking → GET /booking/{id} — создание и получение бронирования в одном тесте")
    @Description("Сквозной API-сценарий: создаёт новое бронирование и сразу читает его по возвращённому bookingid.")
    void shouldCreateAndRetrieveBookingInSingleTest() {
        Booking expectedBooking = buildDynamicBooking("Ivanov", 415, true, "2026-08-01", "2026-08-07", "Airport Shuttle");
        BookingResponse created = createBookingAndTrack(expectedBooking);

        Response getResponse = bookingApiClient.getBookingById(created.getBookingid());
        getResponse.then()
                .spec(ApiSpecs.jsonOkResponseSpec());

        Booking retrievedBooking = getResponse.as(Booking.class);
        assertEquals(expectedBooking, retrievedBooking, "Полученное по ID бронирование должно совпадать с созданным");
    }

    // ======================== ВАРИАНТ 4 ========================

    @Test
    @Feature("Управление бронированиями (CRUD)")
    @Story("Удаление бронирования (DELETE)")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("RB-010")
    @Tag("var4")
    @DisplayName("[Var 4] DELETE /booking/{id} — удаление бронирования и проверка 404 после удаления")
    @Description("Создаёт бронирование, удаляет его с токеном (201 Created) и подтверждает, что повторный GET даёт 404.")
    void shouldDeleteBookingAndReturn404Afterwards() {
        Booking bookingToDelete = buildDynamicBooking("Smirnov", 300, false, "2026-10-01", "2026-10-05", "Dinner");
        int bookingId = createBookingAndTrack(bookingToDelete).getBookingid();

        Response deleteResponse = bookingApiClient.deleteBooking(bookingId, authToken);
        deleteResponse.then()
                .spec(ApiSpecs.createdResponseSpec())
                .body(is("Created"));

        // Бронирование уже удалено самим тестом — повторный DELETE в @AfterEach не требуется.
        createdBookingIds.remove(Integer.valueOf(bookingId));

        Response getAfterDeleteResponse = bookingApiClient.getBookingById(bookingId);
        getAfterDeleteResponse.then()
                .spec(ApiSpecs.notFoundResponseSpec())
                .body(is("Not Found"));
    }

    @ParameterizedTest(name = "[Var 4] POST /booking — набор #{index}: {0} {1}, цена={2}, депозит={3}, доп.={6}")
    @MethodSource("bookingCreationData")
    @Feature("Управление бронированиями (CRUD)")
    @Story("Параметризованное создание бронирований")
    @Severity(SeverityLevel.MINOR)
    @TmsLink("RB-011")
    @Tag("var4")
    @DisplayName("[Var 4] POST /booking — параметризованное создание бронирований")
    @Description("Проверяет создание бронирований для нескольких наборов тестовых данных, включая граничный кейс "
            + "с ценой 1 и additionalneeds=null.")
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

    // ======================== ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ========================

    private static Stream<Arguments> bookingCreationData() {
        return Stream.of(
                Arguments.of("Ivan", "Kabanov", 250, true, "2026-05-01", "2026-05-10", "Breakfast"),
                Arguments.of("Maria", "Sokolova", 1200, false, "2026-07-15", "2026-07-22", "Late Checkout"),
                Arguments.of("Dmitry", "Volkov", 1, true, "2026-09-01", "2026-09-02", null)
        );
    }

    @Step("Получение валидного токена аутентификации")
    private static String requestValidToken() {
        Response response = authApiClient.createToken(ApiSpecs.DEFAULT_USERNAME, ApiSpecs.DEFAULT_PASSWORD);
        response.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("token", notNullValue());
        String token = response.jsonPath().getString("token");
        assertFalse(token.isBlank(), "Полученный токен аутентификации не должен быть пустым");
        return token;
    }

    @Step("Создание тестового бронирования и регистрация ID для очистки")
    private BookingResponse createBookingAndTrack(Booking booking) {
        Response response = bookingApiClient.createBooking(booking);
        response.then()
                .spec(ApiSpecs.jsonOkResponseSpec())
                .body("bookingid", greaterThan(0))
                .body("booking", notNullValue());

        BookingResponse created = response.as(BookingResponse.class);
        createdBookingIds.add(created.getBookingid());
        return created;
    }

    private static Booking buildDynamicBooking(
            String lastname,
            int totalprice,
            boolean depositpaid,
            String checkin,
            String checkout,
            String additionalneeds
    ) {
        // Аналог Pre-request Script из Лабораторной работы №3 (Вариант 4)
        String randomFirstName = "User_" + ThreadLocalRandom.current().nextInt(100_000);
        return new Booking(
                randomFirstName,
                lastname,
                totalprice,
                depositpaid,
                new BookingDates(checkin, checkout),
                additionalneeds
        );
    }
}
