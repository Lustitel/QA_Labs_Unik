package ru.omsu.qa.ui.pages;

import io.qameta.allure.Step;
import org.openqa.selenium.By;
import org.openqa.selenium.NoSuchElementException;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.Select;
import org.openqa.selenium.support.ui.WebDriverWait;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

/**
 * Page Object каталога товаров SauceDemo ({@code /inventory.html}).
 * Не содержит проверок (Assertions) — инкапсулирует только локаторы, ожидания, действия и геттеры.
 */
public class InventoryPage {

    private static final Duration WAIT_TIMEOUT = Duration.ofSeconds(10);
    private static final String ADD_TO_CART_LABEL = "Add to cart";
    private static final String REMOVE_LABEL = "Remove";

    private static final By PAGE_TITLE = By.cssSelector("[data-test='title']");
    private static final By INVENTORY_ITEMS = By.cssSelector("[data-test='inventory-item']");
    private static final By ITEM_NAME = By.cssSelector("[data-test='inventory-item-name']");
    private static final By ITEM_PRICE = By.cssSelector("[data-test='inventory-item-price']");
    private static final By ITEM_ACTION_BUTTON = By.tagName("button");
    private static final By CART_LINK = By.cssSelector("[data-test='shopping-cart-link']");
    private static final By CART_BADGE = By.cssSelector("[data-test='shopping-cart-badge']");
    private static final By SORT_SELECT = By.cssSelector("[data-test='product-sort-container']");
    private static final By BURGER_MENU_BUTTON = By.id("react-burger-menu-btn");
    private static final By LOGOUT_LINK = By.id("logout_sidebar_link");

    private final WebDriver driver;
    private final WebDriverWait wait;

    /**
     * Создаёт объект страницы каталога товаров для указанного {@link WebDriver}.
     */
    public InventoryPage(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, WAIT_TIMEOUT);
    }

    /**
     * Ожидает отображения заголовка страницы и карточек товаров.
     */
    public InventoryPage waitForPageToLoad() {
        wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE));
        wait.until(ExpectedConditions.visibilityOfElementLocated(INVENTORY_ITEMS));
        return this;
    }

    /**
     * Возвращает текст заголовка страницы каталога (например, {@code "Products"}).
     */
    public String getPageTitle() {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE)).getText().trim();
    }

    /**
     * Возвращает список названий всех отображаемых товаров в текущем порядке.
     */
    public List<String> getProductNames() {
        List<WebElement> items = wait.until(ExpectedConditions.visibilityOfAllElementsLocatedBy(INVENTORY_ITEMS));
        List<String> names = new ArrayList<>(items.size());
        for (WebElement item : items) {
            names.add(item.findElement(ITEM_NAME).getText().trim());
        }
        return names;
    }

    /**
     * Добавляет товар в корзину по его индексу в списке (с нуля).
     */
    @Step("Добавление товара с индексом {index} в корзину")
    public InventoryPage addToCart(int index) {
        WebElement button = findActionButton(findItemByIndex(index));
        ensureButtonLabel(button, ADD_TO_CART_LABEL, "индекс=" + index);
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    /**
     * Добавляет товар в корзину по точному названию.
     */
    @Step("Добавление товара '{productName}' в корзину")
    public InventoryPage addToCart(String productName) {
        WebElement button = findActionButton(findItemByName(productName));
        ensureButtonLabel(button, ADD_TO_CART_LABEL, "товар='" + productName + "'");
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    /**
     * Удаляет товар из корзины прямо из каталога по его индексу (с нуля).
     */
    @Step("Удаление товара с индексом {index} из каталога")
    public InventoryPage removeFromInventory(int index) {
        WebElement button = findActionButton(findItemByIndex(index));
        ensureButtonLabel(button, REMOVE_LABEL, "индекс=" + index);
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    /**
     * Удаляет товар из корзины прямо из каталога по точному названию.
     */
    @Step("Удаление товара '{productName}' из каталога")
    public InventoryPage removeFromInventory(String productName) {
        WebElement button = findActionButton(findItemByName(productName));
        ensureButtonLabel(button, REMOVE_LABEL, "товар='" + productName + "'");
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    /**
     * Возвращает текст кнопки действия ({@code "Add to cart"} или {@code "Remove"}) у товара по индексу.
     */
    public String getActionButtonText(int index) {
        return findActionButton(findItemByIndex(index)).getText().trim();
    }

    /**
     * Возвращает текст кнопки действия ({@code "Add to cart"} или {@code "Remove"}) у товара по названию.
     */
    public String getActionButtonText(String productName) {
        return findActionButton(findItemByName(productName)).getText().trim();
    }

    /**
     * Возвращает количество товаров на бейдже корзины (или {@code 0}, если бейдж отсутствует).
     */
    public int getCartBadgeCount() {
        String badgeText = getCartBadgeText();
        return badgeText.isEmpty() ? 0 : Integer.parseInt(badgeText);
    }

    /**
     * Возвращает текст бейджа корзины или пустую строку, если бейдж не отображается.
     */
    public String getCartBadgeText() {
        List<WebElement> badges = driver.findElements(CART_BADGE);
        if (badges.isEmpty()) {
            return "";
        }
        return badges.get(0).getText().trim();
    }

    /**
     * Выбирает вариант сортировки товаров по видимому тексту опции.
     */
    @Step("Сортировка товаров: '{optionText}'")
    public InventoryPage sortByVisibleText(String optionText) {
        WebElement selectElement = wait.until(ExpectedConditions.elementToBeClickable(SORT_SELECT));
        new Select(selectElement).selectByVisibleText(optionText);
        return this;
    }

    /**
     * Возвращает список строковых цен товаров (например, {@code "$49.99"}) в текущем порядке.
     */
    public List<String> getProductPriceTexts() {
        List<WebElement> priceElements = wait.until(ExpectedConditions.visibilityOfAllElementsLocatedBy(ITEM_PRICE));
        List<String> prices = new ArrayList<>(priceElements.size());
        for (WebElement priceElement : priceElements) {
            prices.add(priceElement.getText().trim());
        }
        return prices;
    }

    /**
     * Возвращает список числовых цен товаров в текущем порядке.
     */
    public List<BigDecimal> getProductPrices() {
        List<String> priceTexts = getProductPriceTexts();
        List<BigDecimal> prices = new ArrayList<>(priceTexts.size());
        for (String priceText : priceTexts) {
            prices.add(new BigDecimal(priceText.replace("$", "").trim()));
        }
        return prices;
    }

    /**
     * Открывает страницу корзины и ожидает её загрузки.
     */
    @Step("Переход в корзину")
    public CartPage openCart() {
        wait.until(ExpectedConditions.elementToBeClickable(CART_LINK)).click();
        return new CartPage(driver).waitForPageToLoad();
    }

    /**
     * Открывает боковое меню и выполняет выход из системы ({@code Logout}).
     */
    @Step("Открытие бокового меню и выход из системы (Logout)")
    public LoginPage openBurgerMenuAndLogout() {
        wait.until(ExpectedConditions.elementToBeClickable(BURGER_MENU_BUTTON)).click();
        wait.until(ExpectedConditions.elementToBeClickable(LOGOUT_LINK)).click();
        return new LoginPage(driver).waitForPageToLoad();
    }

    private WebElement findItemByIndex(int index) {
        List<WebElement> items = wait.until(ExpectedConditions.visibilityOfAllElementsLocatedBy(INVENTORY_ITEMS));
        if (index < 0 || index >= items.size()) {
            throw new IndexOutOfBoundsException(
                    "Некорректный индекс товара: " + index + ", всего товаров на странице: " + items.size()
            );
        }
        return items.get(index);
    }

    private WebElement findItemByName(String productName) {
        List<WebElement> items = wait.until(ExpectedConditions.visibilityOfAllElementsLocatedBy(INVENTORY_ITEMS));
        for (WebElement item : items) {
            String currentName = item.findElement(ITEM_NAME).getText().trim();
            if (currentName.equals(productName)) {
                return item;
            }
        }
        throw new NoSuchElementException("Товар с названием '" + productName + "' не найден в каталоге");
    }

    private WebElement findActionButton(WebElement itemCard) {
        return itemCard.findElement(ITEM_ACTION_BUTTON);
    }

    private void ensureButtonLabel(WebElement button, String expectedLabel, String targetDescription) {
        String actualLabel = button.getText().trim();
        if (!expectedLabel.equals(actualLabel)) {
            throw new IllegalStateException(
                    "Ожидалась кнопка '" + expectedLabel + "' для " + targetDescription
                            + ", но найдена '" + actualLabel + "'"
            );
        }
    }
}
