package ru.omsu.qa.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.TimeoutException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.time.Duration;

/**
 * Page Object страницы авторизации SauceDemo ({@code https://www.saucedemo.com/}).
 * Не содержит проверок (Assertions) — инкапсулирует только локаторы, ожидания, действия и геттеры.
 */
public class LoginPage {

    private static final Duration WAIT_TIMEOUT = Duration.ofSeconds(10);

    private static final By USERNAME_INPUT = By.cssSelector("[data-test='username']");
    private static final By PASSWORD_INPUT = By.cssSelector("[data-test='password']");
    private static final By LOGIN_BUTTON = By.cssSelector("[data-test='login-button']");
    private static final By ERROR_MESSAGE = By.cssSelector("[data-test='error']");

    private final WebDriverWait wait;

    /**
     * Создаёт объект страницы авторизации для указанного {@link WebDriver}.
     */
    public LoginPage(WebDriver driver) {
        this.wait = new WebDriverWait(driver, WAIT_TIMEOUT);
    }

    /**
     * Ожидает загрузки основных элементов формы авторизации.
     */
    public LoginPage waitForPageToLoad() {
        wait.until(ExpectedConditions.visibilityOfElementLocated(USERNAME_INPUT));
        wait.until(ExpectedConditions.visibilityOfElementLocated(PASSWORD_INPUT));
        wait.until(ExpectedConditions.elementToBeClickable(LOGIN_BUTTON));
        return this;
    }

    /**
     * Вводит имя пользователя в поле логина.
     */
    @Step("Ввод имени пользователя '{username}'")
    public LoginPage enterUsername(String username) {
        WebElement field = wait.until(ExpectedConditions.elementToBeClickable(USERNAME_INPUT));
        field.clear();
        field.sendKeys(username);
        return this;
    }

    /**
     * Вводит пароль в поле пароля.
     */
    @Step("Ввод пароля в поле password")
    public LoginPage enterPassword(String password) {
        WebElement field = wait.until(ExpectedConditions.elementToBeClickable(PASSWORD_INPUT));
        field.clear();
        field.sendKeys(password);
        return this;
    }

    /**
     * Нажимает кнопку входа {@code Login}.
     */
    @Step("Нажатие кнопки Login")
    public void clickLoginButton() {
        wait.until(ExpectedConditions.elementToBeClickable(LOGIN_BUTTON)).click();
    }

    /**
     * Выполняет ввод логина, пароля и нажатие кнопки {@code Login}.
     * Подходит как для позитивного, так и для негативного сценариев.
     */
    @Step("Вход в систему под пользователем '{username}'")
    public void loginAs(String username, String password) {
        enterUsername(username);
        enterPassword(password);
        clickLoginButton();
    }

    /**
     * Возвращает {@code true}, если поле ввода логина отображается.
     */
    public boolean isUsernameInputDisplayed() {
        try {
            return wait.until(ExpectedConditions.visibilityOfElementLocated(USERNAME_INPUT)).isDisplayed();
        } catch (TimeoutException e) {
            return false;
        }
    }

    /**
     * Возвращает {@code true}, если контейнер сообщения об ошибке отображается.
     */
    public boolean isErrorMessageDisplayed() {
        try {
            return wait.until(ExpectedConditions.visibilityOfElementLocated(ERROR_MESSAGE)).isDisplayed();
        } catch (TimeoutException e) {
            return false;
        }
    }

    /**
     * Возвращает текст сообщения об ошибке на странице авторизации.
     */
    public String getErrorMessageText() {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(ERROR_MESSAGE)).getText().trim();
    }
}
