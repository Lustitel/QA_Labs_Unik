package ru.omsu.qa.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.NoSuchElementException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

/**
 * Page Object страницы корзины SauceDemo ({@code /cart.html}).
 * Не содержит проверок (Assertions) — инкапсулирует только локаторы, ожидания, действия и геттеры.
 */
public class CartPage {

    private static final Duration WAIT_TIMEOUT = Duration.ofSeconds(10);

    private static final By PAGE_TITLE = By.cssSelector("[data-test='title']");
    private static final By CART_ITEMS = By.cssSelector("[data-test='inventory-item']");
    private static final By ITEM_NAME = By.cssSelector("[data-test='inventory-item-name']");
    private static final By ITEM_REMOVE_BUTTON = By.tagName("button");
    private static final By CART_BADGE = By.cssSelector("[data-test='shopping-cart-badge']");
    private static final By CHECKOUT_BUTTON = By.cssSelector("[data-test='checkout']");

    private final WebDriver driver;
    private final WebDriverWait wait;

    /**
     * Создаёт объект страницы корзины для указанного {@link WebDriver}.
     */
    public CartPage(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, WAIT_TIMEOUT);
    }

    /**
     * Ожидает загрузки страницы корзины.
     */
    public CartPage waitForPageToLoad() {
        wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE));
        wait.until(ExpectedConditions.elementToBeClickable(CHECKOUT_BUTTON));
        return this;
    }

    /**
     * Возвращает текст заголовка страницы корзины (например, {@code "Your Cart"}).
     */
    public String getPageTitle() {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE)).getText().trim();
    }

    /**
     * Возвращает список названий всех товаров в корзине (пустой список, если корзина пуста).
     */
    public List<String> getCartItemNames() {
        List<WebElement> items = driver.findElements(CART_ITEMS);
        List<String> names = new ArrayList<>(items.size());
        for (WebElement item : items) {
            names.add(item.findElement(ITEM_NAME).getText().trim());
        }
        return names;
    }

    /**
     * Возвращает {@code true}, если товар с указанным названием присутствует в корзине.
     */
    public boolean isItemInCart(String productName) {
        return getCartItemNames().contains(productName);
    }

    /**
     * Возвращает количество товаров на бейдже корзины (или {@code 0}, если бейдж отсутствует).
     */
    public int getCartBadgeCount() {
        List<WebElement> badges = driver.findElements(CART_BADGE);
        if (badges.isEmpty()) {
            return 0;
        }
        return Integer.parseInt(badges.get(0).getText().trim());
    }

    /**
     * Удаляет товар из корзины по точному названию.
     */
    @Step("Удаление товара '{productName}' из корзины")
    public CartPage removeItemByName(String productName) {
        List<WebElement> items = driver.findElements(CART_ITEMS);
        for (WebElement item : items) {
            String currentName = item.findElement(ITEM_NAME).getText().trim();
            if (currentName.equals(productName)) {
                WebElement removeButton = item.findElement(ITEM_REMOVE_BUTTON);
                wait.until(ExpectedConditions.elementToBeClickable(removeButton)).click();
                return this;
            }
        }
        throw new NoSuchElementException("Товар с названием '" + productName + "' не найден в корзине");
    }

    /**
     * Нажимает кнопку {@code Checkout} и переходит на первый шаг оформления заказа.
     */
    @Step("Нажатие кнопки Checkout в корзине")
    public CheckoutStepOnePage clickCheckout() {
        wait.until(ExpectedConditions.elementToBeClickable(CHECKOUT_BUTTON)).click();
        return new CheckoutStepOnePage(driver).waitForPageToLoad();
    }
}
