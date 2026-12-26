# Лабораторная работа №5. Автоматизация UI: Selenium WebDriver и Page Object Model

**Исполнитель:** Кабанов А.А.

**Группа:** ММБ-304

**Стенд:** `https://www.saucedemo.com/`

**Стек:** JDK 17 (`Eclipse Adoptium 17.0.21.1+2`), Maven `3.9.16`, JUnit 5 (`5.11.4`), Selenium `4.55.0`, Chrome `159.0.8154.113`

**Охват вариантов:** все 4 варианта (Варианты 1, 2, 3, 4 — 8 независимых UI-тестов)

**Теоретическая основа:** Лекция 5 («Автоматизация тестирования: UI и отчёты»)

**Статус:** чистовая версия (код-аудит пройден, прогоны headless `8/8`, headed `8/8`, полный `mvn clean test -B` `21/21 PASS`)

---

## 1. Расширение единого Maven-проекта

UI-автотесты добавлены в тот же Maven-проект `qa-labs/lab4-6-java-autotests/`, что и API-тесты Лабораторной работы №4. Архитектура пакетов разделяет конфигурацию, модели и API-клиенты (Лаб. 4), базовую инфраструктуру браузера и Page Objects (Лаб. 5), а также тестовые классы по слоям (`tests.api`, `tests.ui`).

```text
qa-labs/lab4-6-java-autotests/
├── pom.xml
├── README.md
└── src/test/
    ├── resources/
    │   └── config.properties                 # Конфигурация стенда API (Лаб. 4)
    └── java/ru/omsu/qa/
        ├── config/
        │   └── ApiSpecs.java                 # Request/Response Specifications (Лаб. 4)
        ├── model/
        │   ├── AuthRequest.java
        │   ├── Booking.java
        │   ├── BookingDates.java
        │   └── BookingResponse.java
        ├── api/
        │   ├── AuthApiClient.java
        │   └── BookingApiClient.java
        ├── ui/
        │   ├── BaseUiTest.java               # ThreadLocal<WebDriver>, ChromeOptions, @BeforeEach/@AfterEach
        │   └── pages/
        │       ├── LoginPage.java            # Форма авторизации, сообщение об ошибке
        │       ├── InventoryPage.java        # Каталог, корзина-бейдж, сортировка, logout
        │       ├── CartPage.java             # Содержимое корзины, удаление, переход к Checkout
        │       └── CheckoutStepOnePage.java  # Проверка формы первого шага оформления
        └── tests/
            ├── api/
            │   └── RestfulBookerApiTest.java # 13 тестов API (Лаб. 4)
            └── ui/
                └── SauceDemoUiTest.java      # 8 UI-тестов (Лаб. 5, все 4 варианта)
```

### Добавленная зависимость в `pom.xml`

| Тип | GroupId : ArtifactId | Версия | Scope / Назначение |
| :--- | :--- | :--- | :--- |
| Зависимость | `org.seleniumhq.selenium:selenium-java` | `4.55.0` | `test` — Selenium WebDriver 4, `WebDriverWait`, `ExpectedConditions`, `Select` и встроенный Selenium Manager |

Существующие зависимости Лаб. 4 (`junit-jupiter` `5.11.4`, `rest-assured` `5.5.7`, `jackson-databind` `2.18.13`) и плагины (`maven-compiler-plugin` `3.13.0`, `maven-surefire-plugin` `3.5.6`) сохранены без изменений. **Allure Framework** на данном этапе не подключался — это отдельная задача Лабораторной работы №6.

### Обоснование выбора Selenium Manager вместо ручного драйвера

В примере из презентации Лекции 5 упоминались устаревший артефакт `selenium-devtools-v142` и сторонняя библиотека `io.github.bonigarcia:webdrivermanager`. Вместо них в проекте используется актуальная зависимость `selenium-java` `4.55.0`, так как:

1. **Автоматический подбор драйвера под установленный Chrome:** встроенный в Selenium 4 компонент **Selenium Manager** сам определяет версию браузера (`Chrome 159.0.8154.113`) и загружает совместимый `ChromeDriver` без ручного хранения `chromedriver.exe` в репозитории и без стороннего `WebDriverManager`.
2. **Актуальный DevTools-протокол:** `selenium-java` `4.55.0` транзитивно включает `selenium-devtools-v159`, тогда как явный `selenium-devtools-v142` несовместим с Chrome `159.x` и привязывает сборку к устаревшему релизу браузера.
3. **Минимальный `pom.xml`:** одна основная зависимость исключает рассинхронизацию версий между `selenium-api`, `selenium-chrome-driver`, `selenium-support` и DevTools-модулями.

---

## 2. Архитектурные решения по Лекции 5

### 2.1. `BaseUiTest`: изоляция браузера, `ThreadLocal<WebDriver>` и защита от попапов

- **`ThreadLocal<WebDriver>` и `getDriver()`:** экземпляр драйвера хранится в `private static final ThreadLocal<WebDriver> DRIVER`, а доступ предоставляется через `public static WebDriver getDriver()`. Такая схема соответствует архитектуре `BaseTest` из Лекции 5 и позволяет в Лабораторной работе №6 подключать JUnit 5 `TestWatcher` для автоматического снятия скриншотов и браузерных логов.
- **Независимость каждого теста (`@BeforeEach` / `@AfterEach`):** каждый тестовый метод стартует в новой чистой сессии Chrome на `https://www.saucedemo.com/`. В `@AfterEach` вызывается `webDriver.quit()` и обязательно `DRIVER.remove()` в блоке `finally`, что предотвращает утечку ссылок в `ThreadLocal`.
- **Защита от попапов Chrome на `saucedemo.com`:** учётные данные учебного стенда (`standard_user` / `secret_sauce`) помечены Chrome как скомпрометированные, из-за чего в обычном режиме появляется всплывающее окно смены пароля. В `ChromeOptions` через `prefs` отключены `credentials_enable_service`, `profile.password_manager_enabled` и `profile.password_manager_leak_detection`, а также переданы аргументы `--incognito` и `--window-size=1920,1080`.
- **Переключаемый headless-режим:** системное свойство `-Dheadless` (по умолчанию `true`) включает современный режим `--headless=new`; при `-Dheadless=false` тесты запускаются с видимым окном браузера.
- **Подготовка к отчётности Лаб. 6:** в `ChromeOptions` включено журналирование `LogType.BROWSER` (уровень `Level.ALL`) через capability `goog:loggingPrefs`.

### 2.2. Отказ от `implicitlyWait` в пользу явных ожиданий

В соответствии с рекомендациями Лекции 5 неявные ожидания (`implicitlyWait`) и паузы `Thread.sleep()` **полностью исключены** из проекта, чтобы не смешивать таймауты и не замедлять негативные проверки.

- Во всех Page Objects используется `WebDriverWait` с таймаутом `Duration.ofSeconds(10)` и условиями `ExpectedConditions.visibilityOfElementLocated`, `visibilityOfAllElementsLocatedBy` и `elementToBeClickable`.
- В `BaseUiTest` задан только `pageLoadTimeout(Duration.ofSeconds(15))` для ограничения времени загрузки документа — он не является неявным ожиданием поиска элементов.
- Проверки отсутствия элементов (например, исчезновение бейджа корзины и пустой список товаров после удаления) выполняются через `driver.findElements(...)`. При нулевом `implicitlyWait` такой вызов возвращает пустой список мгновенно, без ожидания истечения таймаута.

### 2.3. Чистый Page Object Model (POM)

Каждый экран приложения вынесен в отдельный класс в пакете `ru.omsu.qa.ui.pages`:

- `LoginPage` — ввод логина/пароля, отправка формы (`loginAs` подходит как для позитивного, так и для негативного сценариев), проверка видимости поля логина и чтение текста ошибки.
- `InventoryPage` — чтение заголовка и списка товаров, добавление/удаление по индексу и по точному названию товара, чтение текста кнопки действия, счётчика и текста бейджа корзины, сортировка через `Select.selectByVisibleText(...)`, получение цен (`String` и `BigDecimal`), переход в корзину и выход через боковое меню.
- `CartPage` — получение названий товаров в корзине, проверка присутствия товара, счётчик бейджа, удаление по названию и переход к `Checkout`.
- `CheckoutStepOnePage` — проверка отображения заголовка, URL и всех элементов формы покупателя (`firstName`, `lastName`, `postalCode`, `continue`).

**Ограничение соблюдено:** внутри всех 4 классов страниц отсутствуют `Assertions.*` и любые импорты `org.junit.*` — проверки выполняются исключительно в `SauceDemoUiTest`.

### 2.4. Стратегия локаторов

Использованы устойчивые к изменению вёрстки локаторы без хрупких XPath и классов оформления:

- Основной приоритет — CSS-селекторы по атрибуту `data-test`: `[data-test='username']`, `[data-test='password']`, `[data-test='login-button']`, `[data-test='error']`, `[data-test='title']`, `[data-test='inventory-item']`, `[data-test='inventory-item-name']`, `[data-test='inventory-item-price']`, `[data-test='product-sort-container']`, `[data-test='shopping-cart-link']`, `[data-test='shopping-cart-badge']`, `[data-test='checkout']`, `[data-test='firstName']`, `[data-test='lastName']`, `[data-test='postalCode']`, `[data-test='continue']`.
- Для элементов бокового меню, не имеющих `data-test`, используются стабильные `id`: `react-burger-menu-btn` и `logout_sidebar_link`.
- Кнопка действия (`Add to cart` / `Remove`) ищется внутри конкретной карточки `[data-test='inventory-item']`, найденной по индексу или точному названию товара, что работает одинаково для любых названий позиций.

---

## 3. Матрица покрытия всех 4 вариантов (8 сценариев)

Все 8 сценариев реализованы в классе `ru.omsu.qa.tests.ui.SauceDemoUiTest` (по 2 независимых `@Test`-метода на каждый вариант).

| Вариант | Сценарий из задания | Тестовый метод | Используемые Page Objects | Проверяемый результат |
| :--- | :--- | :--- | :--- | :--- |
| **Вариант 1** | Успешный логин (`standard_user` / `secret_sauce`, нажать Login) | `shouldLoginSuccessfullyWithStandardUser` | `LoginPage`, `InventoryPage` | Заголовок каталога равен `"Products"` |
| **Вариант 1** | Добавление первого товара в корзину | `shouldAddFirstProductToCartAndChangeButtonToRemove` | `LoginPage`, `InventoryPage` | Текст бейджа корзины равен `"1"`, кнопка у первого товара сменилась на `"Remove"` |
| **Вариант 2** | Логин с неверным паролем (`wrong_password`) | `shouldShowErrorMessageForWrongPassword` | `LoginPage` | Отображается сообщение об ошибке, текст содержит `"Username and password do not match"` |
| **Вариант 2** | Выход из системы через боковое меню (`Logout`) | `shouldLogoutAndShowLoginUsernameField` | `LoginPage`, `InventoryPage` | После выхода отображается поле ввода логина |
| **Вариант 3** | Фильтрация товаров `"Price (high to low)"` | `shouldSortProductsByPriceHighToLow` | `LoginPage`, `InventoryPage` | Список не пуст, цена первого товара равна `"$49.99"`, все цены (`BigDecimal`) идут по невозрастанию |
| **Вариант 3** | Удаление товара из корзины | `shouldRemoveProductFromCart` | `LoginPage`, `InventoryPage`, `CartPage` | После нажатия `"Remove"` товар `"Sauce Labs Backpack"` исчезает, список пуст, бейдж корзины равен `0` |
| **Вариант 4** | Проверка содержимого корзины (`"Sauce Labs Backpack"`) | `shouldDisplayAddedProductInCart` | `LoginPage`, `InventoryPage`, `CartPage` | В корзине присутствует `"Sauce Labs Backpack"`, список позиций равен `["Sauce Labs Backpack"]` |
| **Вариант 4** | Начало оформления заказа (`Checkout`) | `shouldOpenCheckoutInformationFormFromCart` | `LoginPage`, `InventoryPage`, `CartPage`, `CheckoutStepOnePage` | Заголовок `"Checkout: Your Information"`, URL содержит `"checkout-step-one.html"`, отображаются поля `firstName`, `lastName`, `postalCode` и кнопка `continue` |

---

## 4. Ключевые листинги кода

### 4.1. `BaseUiTest.java`

```java
package ru.omsu.qa.ui;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.logging.LogType;
import org.openqa.selenium.logging.LoggingPreferences;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.logging.Level;

public abstract class BaseUiTest {

    protected static final String BASE_URL = System.getProperty("ui.base.url", "https://www.saucedemo.com/");
    protected static final Duration PAGE_LOAD_TIMEOUT = Duration.ofSeconds(15);
    private static final boolean HEADLESS = Boolean.parseBoolean(System.getProperty("headless", "true"));

    private static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();

    public static WebDriver getDriver() {
        return DRIVER.get();
    }

    @BeforeEach
    void setUpBrowser() {
        ChromeOptions options = buildChromeOptions();
        WebDriver webDriver = new ChromeDriver(options);
        webDriver.manage().timeouts().pageLoadTimeout(PAGE_LOAD_TIMEOUT);

        DRIVER.set(webDriver);
        webDriver.get(BASE_URL);
    }

    @AfterEach
    void tearDownBrowser() {
        WebDriver webDriver = DRIVER.get();
        try {
            if (webDriver != null) {
                webDriver.quit();
            }
        } finally {
            DRIVER.remove();
        }
    }

    private ChromeOptions buildChromeOptions() {
        Map<String, Object> prefs = new HashMap<>();
        prefs.put("credentials_enable_service", false);
        prefs.put("profile.password_manager_enabled", false);
        prefs.put("profile.password_manager_leak_detection", false);

        ChromeOptions options = new ChromeOptions();
        options.setExperimentalOption("prefs", prefs);
        options.addArguments("--incognito");
        options.addArguments("--window-size=1920,1080");
        if (HEADLESS) {
            options.addArguments("--headless=new");
        }

        LoggingPreferences logPrefs = new LoggingPreferences();
        logPrefs.enable(LogType.BROWSER, Level.ALL);
        options.setCapability("goog:loggingPrefs", logPrefs);

        return options;
    }
}
```

### 4.2. `InventoryPage.java`

```java
package ru.omsu.qa.ui.pages;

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

    public InventoryPage(WebDriver driver) {
        this.driver = driver;
        this.wait = new WebDriverWait(driver, WAIT_TIMEOUT);
    }

    public InventoryPage waitForPageToLoad() {
        wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE));
        wait.until(ExpectedConditions.visibilityOfElementLocated(INVENTORY_ITEMS));
        return this;
    }

    public String getPageTitle() {
        return wait.until(ExpectedConditions.visibilityOfElementLocated(PAGE_TITLE)).getText().trim();
    }

    public InventoryPage addToCart(int index) {
        WebElement button = findActionButton(findItemByIndex(index));
        ensureButtonLabel(button, ADD_TO_CART_LABEL, "индекс=" + index);
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    public InventoryPage addToCart(String productName) {
        WebElement button = findActionButton(findItemByName(productName));
        ensureButtonLabel(button, ADD_TO_CART_LABEL, "товар='" + productName + "'");
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    public InventoryPage removeFromInventory(int index) {
        WebElement button = findActionButton(findItemByIndex(index));
        ensureButtonLabel(button, REMOVE_LABEL, "индекс=" + index);
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    public InventoryPage removeFromInventory(String productName) {
        WebElement button = findActionButton(findItemByName(productName));
        ensureButtonLabel(button, REMOVE_LABEL, "товар='" + productName + "'");
        wait.until(ExpectedConditions.elementToBeClickable(button)).click();
        return this;
    }

    public String getActionButtonText(int index) {
        return findActionButton(findItemByIndex(index)).getText().trim();
    }

    public int getCartBadgeCount() {
        String badgeText = getCartBadgeText();
        return badgeText.isEmpty() ? 0 : Integer.parseInt(badgeText);
    }

    public String getCartBadgeText() {
        List<WebElement> badges = driver.findElements(CART_BADGE);
        if (badges.isEmpty()) {
            return "";
        }
        return badges.get(0).getText().trim();
    }

    public InventoryPage sortByVisibleText(String optionText) {
        WebElement selectElement = wait.until(ExpectedConditions.elementToBeClickable(SORT_SELECT));
        new Select(selectElement).selectByVisibleText(optionText);
        return this;
    }

    public List<String> getProductPriceTexts() {
        List<WebElement> priceElements = wait.until(ExpectedConditions.visibilityOfAllElementsLocatedBy(ITEM_PRICE));
        List<String> prices = new ArrayList<>(priceElements.size());
        for (WebElement priceElement : priceElements) {
            prices.add(priceElement.getText().trim());
        }
        return prices;
    }

    public List<BigDecimal> getProductPrices() {
        List<String> priceTexts = getProductPriceTexts();
        List<BigDecimal> prices = new ArrayList<>(priceTexts.size());
        for (String priceText : priceTexts) {
            prices.add(new BigDecimal(priceText.replace("$", "").trim()));
        }
        return prices;
    }

    public CartPage openCart() {
        wait.until(ExpectedConditions.elementToBeClickable(CART_LINK)).click();
        return new CartPage(driver).waitForPageToLoad();
    }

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
            if (item.findElement(ITEM_NAME).getText().trim().equals(productName)) {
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
```

### 4.3. Фрагменты `SauceDemoUiTest.java`

```java
    @Test
    @DisplayName("[Var 1] Добавление первого товара в корзину — бейдж '1' и кнопка 'Remove'")
    void shouldAddFirstProductToCartAndChangeButtonToRemove() {
        InventoryPage inventoryPage = loginAsStandardUser();

        inventoryPage.addToCart(0);

        Assertions.assertEquals(
                "1",
                inventoryPage.getCartBadgeText(),
                "Иконка корзины должна показывать '1' после добавления одного товара"
        );
        Assertions.assertEquals(
                EXPECTED_REMOVE_BUTTON_TEXT,
                inventoryPage.getActionButtonText(0),
                "Кнопка у добавленного первого товара должна смениться на 'Remove'"
        );
    }

    @Test
    @DisplayName("[Var 3] Фильтрация 'Price (high to low)' — первый товар стоит $49.99")
    void shouldSortProductsByPriceHighToLow() {
        InventoryPage inventoryPage = loginAsStandardUser();

        inventoryPage.sortByVisibleText(SORT_HIGH_TO_LOW);

        List<String> priceTexts = inventoryPage.getProductPriceTexts();
        List<BigDecimal> prices = inventoryPage.getProductPrices();

        Assertions.assertFalse(priceTexts.isEmpty(), "Список товаров не должен быть пустым");
        Assertions.assertEquals(
                EXPECTED_HIGHEST_PRICE_TEXT,
                priceTexts.get(0),
                "После сортировки 'Price (high to low)' первый товар должен стоить $49.99"
        );
        for (int i = 1; i < prices.size(); i++) {
            Assertions.assertTrue(
                    prices.get(i - 1).compareTo(prices.get(i)) >= 0,
                    "Цены должны быть отсортированы по убыванию: " + prices
            );
        }
    }

    @Test
    @DisplayName("[Var 4] Начало оформления заказа — отображается форма ввода информации")
    void shouldOpenCheckoutInformationFormFromCart() {
        InventoryPage inventoryPage = loginAsStandardUser();
        inventoryPage.addToCart(BACKPACK_NAME);

        CartPage cartPage = inventoryPage.openCart();
        CheckoutStepOnePage checkoutPage = cartPage.clickCheckout();

        Assertions.assertEquals(
                EXPECTED_CHECKOUT_TITLE,
                checkoutPage.getPageTitle(),
                "Должен отображаться заголовок первого шага оформления заказа"
        );
        Assertions.assertTrue(
                checkoutPage.getCurrentUrl().contains("checkout-step-one.html"),
                "URL должен указывать на страницу checkout-step-one.html"
        );
        Assertions.assertTrue(
                checkoutPage.isFirstNameDisplayed(),
                "Должно отображаться поле First Name"
        );
        Assertions.assertTrue(
                checkoutPage.isLastNameDisplayed(),
                "Должно отображаться поле Last Name"
        );
        Assertions.assertTrue(
                checkoutPage.isPostalCodeDisplayed(),
                "Должно отображаться поле Zip/Postal Code"
        );
        Assertions.assertTrue(
                checkoutPage.isContinueButtonDisplayed(),
                "Должна отображаться кнопка Continue"
        );
        Assertions.assertTrue(
                checkoutPage.isCheckoutFormDisplayed(),
                "Форма для ввода информации о покупателе должна полностью отображаться"
        );
    }

    private InventoryPage loginAsStandardUser() {
        LoginPage loginPage = new LoginPage(getDriver()).waitForPageToLoad();
        loginPage.loginAs(STANDARD_USER, VALID_PASSWORD);
        return new InventoryPage(getDriver()).waitForPageToLoad();
    }
```

---

## 5. Результаты реальных прогонов и выводы

### 5.1. Сводка контрольных запусков

| Прогон / Команда | Режим | Результат | Время тестов / сборки |
| :--- | :--- | :--- | :--- |
| `mvn test -B "-Dtest=SauceDemoUiTest" "-Dheadless=true"` (первый запуск со скачиванием Selenium `4.55.0`) | headless | `8 / 8 PASS` (`0` fail, `0` error, `0` skip) | `29.74 s` / `44.392 s` |
| `mvn test -B "-Dtest=SauceDemoUiTest" "-Dheadless=false"` | headed (видимое окно Chrome) | `8 / 8 PASS` (`0` fail, `0` error, `0` skip) | `25.54 s` / `28.094 s` |
| `mvn clean test -B` (финальный прогон Лаб. 4 + Лаб. 5, лог в `lab5_mvn_output.txt`) | API + headless UI | `21 / 21 PASS` (`13` API + `8` UI) | `20.56 s` + `25.48 s` / `50.307 s` |

### 5.2. Полный вывод `mvn clean test -B` (сохранён в `qa-labs/docs/sources/lab5_mvn_output.txt`)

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
[INFO] Compiling 14 source files with javac [debug target 17] to target\test-classes
[INFO] 
[INFO] --- surefire:3.5.6:test (default-test) @ lab4-6-java-autotests ---
[INFO] Using auto detected provider org.apache.maven.surefire.junitplatform.JUnitPlatformProvider
[INFO] 
[INFO] -------------------------------------------------------
[INFO]  T E S T S
[INFO] -------------------------------------------------------
[INFO] Running Restful-Booker API — Лабораторная работа №4 (Все 4 варианта)
[INFO] Tests run: 13, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 20.56 s -- in Restful-Booker API — Лабораторная работа №4 (Все 4 варианта)
[INFO] Running SauceDemo UI — Лабораторная работа №5 (Все 4 варианта)
[INFO] Tests run: 8, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 25.48 s -- in SauceDemo UI — Лабораторная работа №5 (Все 4 варианта)
[INFO] 
[INFO] Results:
[INFO] 
[INFO] Tests run: 21, Failures: 0, Errors: 0, Skipped: 0
[INFO] 
[INFO] ------------------------------------------------------------------------
[INFO] BUILD SUCCESS
[INFO] ------------------------------------------------------------------------
[INFO] Total time:  50.307 s
[INFO] Finished at: 2026-12-24T19:18:56+06:00
[INFO] ------------------------------------------------------------------------
```

### 5.3. Тайминги UI-тестов (из `TEST-ru.omsu.qa.tests.ui.SauceDemoUiTest.xml`)

| Вариант | Тестовый метод | Время, с | Статус |
| :--- | :--- | :--- | :--- |
| Вариант 1 | `shouldLoginSuccessfullyWithStandardUser` | `2.666` | PASS |
| Вариант 1 | `shouldAddFirstProductToCartAndChangeButtonToRemove` | `3.446` | PASS |
| Вариант 2 | `shouldShowErrorMessageForWrongPassword` | `2.544` | PASS |
| Вариант 2 | `shouldLogoutAndShowLoginUsernameField` | `3.258` | PASS |
| Вариант 3 | `shouldSortProductsByPriceHighToLow` | `3.051` | PASS |
| Вариант 3 | `shouldRemoveProductFromCart` | `3.562` | PASS |
| Вариант 4 | `shouldDisplayAddedProductInCart` | `3.437` | PASS |
| Вариант 4 | `shouldOpenCheckoutInformationFormFromCart` | `3.507` | PASS |

Суммарное время набора `SauceDemoUiTest` в XML-отчёте Surefire: `time="25.476"` с (`tests="8"`, `failures="0"`, `errors="0"`, `skipped="0"`, `flakes="0"`).

> *Примечание к локальному окружению:* лог `lab5_mvn_output.txt` получен через `chcp 65001`, `MAVEN_OPTS=-Dfile.encoding=UTF-8`, JDK `17.0.21.1+2` и Maven `3.9.16` (опция `-l` для записи чистого UTF-8 без BOM и без символов замены `\ufffd`).

### 5.4. Краткие выводы

1. Единый Maven-проект расширен UI-слоем (`BaseUiTest`, 4 класса Page Object и `SauceDemoUiTest`) без дублирования конфигурации и без подключения Allure, который оставлен для Лабораторной работы №6.
2. Зависимость `selenium-java` `4.55.0` со встроенным Selenium Manager автоматически обеспечила совместимость с установленным Chrome `159.0.8154.113` без устаревшего `selenium-devtools-v142` и ручной установки драйвера.
3. Все ограничения Лекции 5 соблюдены (подтверждено статическим аудитом): `0` вызовов `implicitlyWait` и `Thread.sleep`, `0` проверок `Assertions` / `org.junit` внутри `ui/pages`, устойчивые локаторы `[data-test='...']` и `id`, а также защита от попапов менеджера паролей Chrome.
4. Все 4 варианта (8 UI-тестов) стабильно проходят как в headless-, так и в headed-режиме; финальный совместный прогон `mvn clean test -B` завершился со статусом **`BUILD SUCCESS`**: **`21 / 21 PASS`** (`EXIT=0`).
5. Архитектура `BaseUiTest` с `ThreadLocal<WebDriver>`, `getDriver()` и включённым `LogType.BROWSER` готова к подключению Allure Framework и `TestWatcher` со скриншотами в Лабораторной работе №6.
