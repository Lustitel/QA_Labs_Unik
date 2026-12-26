package ru.omsu.qa.config;

import io.qameta.allure.restassured.AllureRestAssured;
import io.restassured.builder.RequestSpecBuilder;
import io.restassured.builder.ResponseSpecBuilder;
import io.restassured.http.ContentType;
import io.restassured.specification.RequestSpecification;
import io.restassured.specification.ResponseSpecification;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

import static org.hamcrest.Matchers.lessThan;

/**
 * Единая конфигурация API-запросов: базовый URL, константы эндпоинтов/заголовков,
 * а также переиспользуемые RequestSpecification и ResponseSpecification (Вариант 4).
 */
public final class ApiSpecs {

    private static final String CONFIG_FILE = "config.properties";
    private static final Properties CONFIG = loadProperties();

    public static final String BASE_URL = resolveSetting(
            "base.url",
            "BASE_URL",
            "https://restful-booker.herokuapp.com"
    );
    public static final String DEFAULT_USERNAME = resolveSetting("auth.username", "AUTH_USERNAME", "admin");
    public static final String DEFAULT_PASSWORD = resolveSetting("auth.password", "AUTH_PASSWORD", "password123");
    public static final long MAX_RESPONSE_TIME_MS = Long.parseLong(
            resolveSetting("response.max-time-ms", "RESPONSE_MAX_TIME_MS", "10000")
    );

    public static final String PING_PATH = "/ping";
    public static final String AUTH_PATH = "/auth";
    public static final String BOOKING_PATH = "/booking";
    public static final String BOOKING_BY_ID_PATH = "/booking/{id}";

    public static final String HEADER_ACCEPT = "Accept";
    public static final String HEADER_COOKIE = "Cookie";
    public static final String MEDIA_TYPE_JSON = "application/json";
    public static final String TOKEN_COOKIE_PREFIX = "token=";

    private static final RequestSpecification BASE_REQUEST_SPEC = new RequestSpecBuilder()
            .setBaseUri(BASE_URL)
            .addFilter(new AllureRestAssured())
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

    private ApiSpecs() {
    }

    /**
     * Базовая спецификация запроса с baseUri (для GET /ping и запросов без JSON-тела).
     */
    public static RequestSpecification baseRequestSpec() {
        return BASE_REQUEST_SPEC;
    }

    /**
     * Спецификация GET-запроса, ожидающего строгий заголовок Accept: application/json.
     */
    public static RequestSpecification acceptJsonRequestSpec() {
        return ACCEPT_JSON_REQUEST_SPEC;
    }

    /**
     * Спецификация JSON-запроса (baseUri + Content-Type и Accept: application/json).
     */
    public static RequestSpecification jsonRequestSpec() {
        return JSON_REQUEST_SPEC;
    }

    /**
     * Спецификация авторизованного запроса без тела (например, DELETE /booking/{id}).
     */
    public static RequestSpecification authorizedRequestSpec(String token) {
        return new RequestSpecBuilder()
                .addRequestSpecification(BASE_REQUEST_SPEC)
                .addHeader(HEADER_COOKIE, TOKEN_COOKIE_PREFIX + token)
                .build();
    }

    /**
     * Спецификация авторизованного JSON-запроса (PUT / PATCH /booking/{id}).
     */
    public static RequestSpecification authorizedJsonRequestSpec(String token) {
        return new RequestSpecBuilder()
                .addRequestSpecification(JSON_REQUEST_SPEC)
                .addHeader(HEADER_COOKIE, TOKEN_COOKIE_PREFIX + token)
                .build();
    }

    /**
     * Ожидаемый успешный JSON-ответ: 200 OK, Content-Type JSON и время ответа в пределах SLA.
     */
    public static ResponseSpecification jsonOkResponseSpec() {
        return JSON_OK_RESPONSE_SPEC;
    }

    /**
     * Ожидаемый ответ 201 Created (контракт GET /ping и DELETE /booking/{id} в Restful-Booker).
     */
    public static ResponseSpecification createdResponseSpec() {
        return CREATED_RESPONSE_SPEC;
    }

    /**
     * Ожидаемый ответ 404 Not Found для негативных сценариев.
     */
    public static ResponseSpecification notFoundResponseSpec() {
        return NOT_FOUND_RESPONSE_SPEC;
    }

    private static Properties loadProperties() {
        Properties properties = new Properties();
        try (InputStream stream = ApiSpecs.class.getClassLoader().getResourceAsStream(CONFIG_FILE)) {
            if (stream != null) {
                try (InputStreamReader reader = new InputStreamReader(stream, StandardCharsets.UTF_8)) {
                    properties.load(reader);
                }
            }
        } catch (IOException e) {
            throw new ExceptionInInitializerError("Не удалось загрузить " + CONFIG_FILE + ": " + e.getMessage());
        }
        return properties;
    }

    private static String resolveSetting(String propertyKey, String envKey, String defaultValue) {
        String systemValue = System.getProperty(propertyKey);
        if (systemValue != null && !systemValue.isBlank()) {
            return systemValue.trim();
        }
        String envValue = System.getenv(envKey);
        if (envValue != null && !envValue.isBlank()) {
            return envValue.trim();
        }
        String fileValue = CONFIG.getProperty(propertyKey);
        if (fileValue != null && !fileValue.isBlank()) {
            return fileValue.trim();
        }
        return defaultValue;
    }
}
