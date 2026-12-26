package ru.omsu.qa.api;

import io.qameta.allure.Step;
import io.restassured.response.Response;
import ru.omsu.qa.config.ApiSpecs;
import ru.omsu.qa.model.Booking;

import static io.restassured.RestAssured.given;

/**
 * API-клиент для работы с эндпоинтами {@code /ping} и {@code /booking} (Page Object-like паттерн).
 * Методы инкапсулируют детали HTTP-вызовов и возвращают raw {@link Response} без assertions.
 */
public class BookingApiClient {

    @Step("GET /ping — проверка работоспособности API")
    public Response ping() {
        return given()
                .spec(ApiSpecs.baseRequestSpec())
                .when()
                .get(ApiSpecs.PING_PATH);
    }

    @Step("GET /booking — получение списка всех бронирований")
    public Response getAllBookings() {
        return given()
                .spec(ApiSpecs.acceptJsonRequestSpec())
                .when()
                .get(ApiSpecs.BOOKING_PATH);
    }

    @Step("GET /booking/{bookingId} — получение бронирования по ID")
    public Response getBookingById(int bookingId) {
        return given()
                .spec(ApiSpecs.acceptJsonRequestSpec())
                .pathParam("id", bookingId)
                .when()
                .get(ApiSpecs.BOOKING_BY_ID_PATH);
    }

    @Step("POST /booking — создание нового бронирования")
    public Response createBooking(Booking booking) {
        return given()
                .spec(ApiSpecs.jsonRequestSpec())
                .body(booking)
                .when()
                .post(ApiSpecs.BOOKING_PATH);
    }

    @Step("PUT /booking/{bookingId} — полное обновление бронирования")
    public Response updateBooking(int bookingId, Booking booking, String token) {
        return given()
                .spec(ApiSpecs.authorizedJsonRequestSpec(token))
                .pathParam("id", bookingId)
                .body(booking)
                .when()
                .put(ApiSpecs.BOOKING_BY_ID_PATH);
    }

    @Step("PATCH /booking/{bookingId} — частичное обновление бронирования")
    public Response partialUpdateBooking(int bookingId, Booking partialBooking, String token) {
        return given()
                .spec(ApiSpecs.authorizedJsonRequestSpec(token))
                .pathParam("id", bookingId)
                .body(partialBooking)
                .when()
                .patch(ApiSpecs.BOOKING_BY_ID_PATH);
    }

    @Step("DELETE /booking/{bookingId} — удаление бронирования")
    public Response deleteBooking(int bookingId, String token) {
        return given()
                .spec(ApiSpecs.authorizedRequestSpec(token))
                .pathParam("id", bookingId)
                .when()
                .delete(ApiSpecs.BOOKING_BY_ID_PATH);
    }
}
