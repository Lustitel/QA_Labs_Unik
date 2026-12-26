package ru.omsu.qa.api;

import io.qameta.allure.Step;
import io.restassured.response.Response;
import ru.omsu.qa.config.ApiSpecs;
import ru.omsu.qa.model.AuthRequest;

import static io.restassured.RestAssured.given;

/**
 * API-клиент для работы с эндпоинтом аутентификации (Page Object-like паттерн).
 * Возвращает raw {@link Response} без встроенных проверок (assertions).
 */
public class AuthApiClient {

    @Step("POST /auth — запрос токена аутентификации")
    public Response createToken(AuthRequest authRequest) {
        return given()
                .spec(ApiSpecs.jsonRequestSpec())
                .body(authRequest)
                .when()
                .post(ApiSpecs.AUTH_PATH);
    }

    @Step("POST /auth — запрос токена для пользователя '{username}'")
    public Response createToken(String username, String password) {
        return createToken(new AuthRequest(username, password));
    }
}
