package ru.omsu.qa.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.TimeoutException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.time.Duration;

/**
 * Page Object первого шага оформления заказа SauceDemo ({@code /checkout-step-one.html}).
 * Не содержит проверок (Assertions) — инкапсулирует только локаторы, ожидания, действия и геттеры.
 */
public class CheckoutStepOnePage {

    private static final Duration WAIT_TIMEOUT = Duration.ofSeconds(10);

    private static final By PAGE_TITLE = By.cssSelector("[data-test='title']");
    private static final By FIRST_NAME_INPUT = By.cssSelector("[data-test='firstName']");
    private static final By LAST_NAME_INPUT = By.cssSelector("[data-test='lastName']");
    private static final By POSTAL_CODE_INPUT = By.cssSelector("[data-test='postalCode']");
    private static final By CONTINUE_BUTTON = By.cssSelector("[data-test='continue']");

    private final WebDriver driver;
    private final WebDriverWait wait;

    /**
     * Создаёт объект страницы первого шага оформления заказа.
     */
    public CheckoutStepOnePage(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, WAIT_TIMEOUT);
    }

    /**
     * Ожидает отображения всех полей формы информации о покупателе и кнопки {@code Continue}.
     */
    @Step("Ожидание загрузки формы Checkout: Your Information")
    public CheckoutStepOnePage waitForPageToLoad() {
        wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE));
        wait.until(ExpectedConditions.visibilityOfElementLocated(FIRST_NAME_INPUT));
        wait.until(ExpectedConditions.visibilityOfElementLocated(LAST_NAME_INPUT));
        wait.until(ExpectedConditions.visibilityOfElementLocated(POSTAL_CODE_INPUT));
        wait.until(ExpectedConditions.elementToBeClickable(CONTINUE_BUTTON));
        return this;
    }

    /**
     * Возвращает текст заголовка страницы (например, {@code "Checkout: Your Information"}).
     */
    public String getPageTitle() {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE)).getText().trim();
    }

    /**
     * Возвращает текущий URL страницы в браузере.
     */
    public String getCurrentUrl() {
        return driver.getCurrentUrl();
    }

    /**
     * Возвращает {@code true}, если поле имени отображается.
     */
    public boolean isFirstNameDisplayed() {
        return isElementVisible(FIRST_NAME_INPUT);
    }

    /**
     * Возвращает {@code true}, если поле фамилии отображается.
     */
    public boolean isLastNameDisplayed() {
        return isElementVisible(LAST_NAME_INPUT);
    }

    /**
     * Возвращает {@code true}, если поле почтового индекса отображается.
     */
    public boolean isPostalCodeDisplayed() {
        return isElementVisible(POSTAL_CODE_INPUT);
    }

    /**
     * Возвращает {@code true}, если кнопка {@code Continue} отображается.
     */
    public boolean isContinueButtonDisplayed() {
        return isElementVisible(CONTINUE_BUTTON);
    }

    /**
     * Возвращает {@code true}, если вся форма оформления (имя, фамилия, индекс и кнопка Continue) отображается.
     */
    public boolean isCheckoutFormDisplayed() {
        return isFirstNameDisplayed()
                && isLastNameDisplayed()
                && isPostalCodeDisplayed()
                && isContinueButtonDisplayed();
    }

    private boolean isElementVisible(By locator) {
        try {
            return wait.until(ExpectedConditions.visibilityOfElementLocated(locator)).isDisplayed();
        } catch (TimeoutException e) {
            return false;
        }
    }
}
