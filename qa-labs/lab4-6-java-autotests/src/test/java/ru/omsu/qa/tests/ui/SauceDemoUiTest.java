package ru.omsu.qa.tests.ui;

import io.qameta.allure.Description;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Link;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import io.qameta.allure.Step;
import io.qameta.allure.Story;
import io.qameta.allure.TmsLink;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import ru.omsu.qa.ui.BaseUiTest;
import ru.omsu.qa.ui.ScreenshotUtils;
import ru.omsu.qa.ui.pages.CartPage;
import ru.omsu.qa.ui.pages.CheckoutStepOnePage;
import ru.omsu.qa.ui.pages.InventoryPage;
import ru.omsu.qa.ui.pages.LoginPage;

import java.math.BigDecimal;
import java.util.List;

/**
 * UI-автотесты сайта SauceDemo ({@code https://www.saucedemo.com/}) на Selenium WebDriver + POM.
 * Покрывает все 4 варианта Лабораторной работы №5 (8 независимых тестовых методов).
 */
@Epic("SauceDemo UI")
@Link(name = "SauceDemo Web App", url = "https://www.saucedemo.com/")
@Tag("ui")
@Tag("regression")
@DisplayName("SauceDemo UI — Лабораторная работа №5 (Все 4 варианта)")
class SauceDemoUiTest extends BaseUiTest {

    private static final String STANDARD_USER = "standard_user";
    private static final String VALID_PASSWORD = "secret_sauce";
    private static final String WRONG_PASSWORD = "wrong_password";

    private static final String EXPECTED_PRODUCTS_TITLE = "Products";
    private static final String EXPECTED_CHECKOUT_TITLE = "Checkout: Your Information";
    private static final String EXPECTED_LOGIN_ERROR_SUBSTRING = "Username and password do not match";
    private static final String BACKPACK_NAME = "Sauce Labs Backpack";
    private static final String SORT_HIGH_TO_LOW = "Price (high to low)";
    private static final String EXPECTED_HIGHEST_PRICE_TEXT = "$49.99";
    private static final String EXPECTED_REMOVE_BUTTON_TEXT = "Remove";

    // ======================== ВАРИАНТ 1 ========================

    @Test
    @Feature("Аутентификация")
    @Story("Успешный вход стандартного пользователя")
    @Severity(SeverityLevel.BLOCKER)
    @TmsLink("SD-001")
    @Tag("var1")
    @Tag("smoke")
    @DisplayName("[Var 1] Успешный логин — отображается заголовок 'Products'")
    @Description("Проверяет вход под standard_user/secret_sauce и отображение заголовка каталога 'Products'.")
    void shouldLoginSuccessfullyWithStandardUser() {
        InventoryPage inventoryPage = loginAsStandardUser();

        Assertions.assertEquals(
                EXPECTED_PRODUCTS_TITLE,
                inventoryPage.getPageTitle(),
                "После успешного логина должен отображаться заголовок 'Products'"
        );
    }

    @Test
    @Feature("Корзина")
    @Story("Добавление товара в корзину")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("SD-002")
    @Tag("var1")
    @Tag("smoke")
    @DisplayName("[Var 1] Добавление первого товара в корзину — бейдж '1' и кнопка 'Remove'")
    @Description("После логина добавляет первый товар в корзину, проверяет бейдж '1' и смену текста кнопки на 'Remove'.")
    void shouldAddFirstProductToCartAndChangeButtonToRemove() {
        InventoryPage inventoryPage = loginAsStandardUser();

        inventoryPage.addToCart(0);
        ScreenshotUtils.attachScreenshot(getDriver(), "Каталог после добавления первого товара");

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

    // ======================== ВАРИАНТ 2 ========================

    @Test
    @Feature("Аутентификация")
    @Story("Негативный вход с неверным паролем")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("SD-003")
    @Tag("var2")
    @Tag("negative")
    @DisplayName("[Var 2] Логин с неверным паролем — отображается сообщение об ошибке")
    @Description("Проверяет отображение сообщения об ошибке при попытке входа с паролем wrong_password.")
    void shouldShowErrorMessageForWrongPassword() {
        LoginPage loginPage = new LoginPage(getDriver()).waitForPageToLoad();

        loginPage.loginAs(STANDARD_USER, WRONG_PASSWORD);

        Assertions.assertTrue(
                loginPage.isErrorMessageDisplayed(),
                "При вводе неверного пароля должно отображаться сообщение об ошибке"
        );
        Assertions.assertTrue(
                loginPage.getErrorMessageText().contains(EXPECTED_LOGIN_ERROR_SUBSTRING),
                "Текст ошибки должен сообщать о несоответствии логина и пароля"
        );
    }

    @Test
    @Feature("Аутентификация")
    @Story("Выход из системы (Logout)")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("SD-004")
    @Tag("var2")
    @DisplayName("[Var 2] Выход из системы — после Logout отображается поле ввода логина")
    @Description("Выполняет вход, открывает боковое меню, нажимает Logout и проверяет возврат к форме логина.")
    void shouldLogoutAndShowLoginUsernameField() {
        InventoryPage inventoryPage = loginAsStandardUser();

        LoginPage loginPage = inventoryPage.openBurgerMenuAndLogout();

        Assertions.assertTrue(
                loginPage.isUsernameInputDisplayed(),
                "После выхода из системы должно отображаться поле для ввода логина"
        );
    }

    // ======================== ВАРИАНТ 3 ========================

    @Test
    @Feature("Каталог товаров")
    @Story("Сортировка по цене (от высокой к низкой)")
    @Severity(SeverityLevel.MINOR)
    @TmsLink("SD-005")
    @Tag("var3")
    @DisplayName("[Var 3] Фильтрация 'Price (high to low)' — первый товар стоит $49.99")
    @Description("Выбирает сортировку 'Price (high to low)' и проверяет, что первый товар стоит $49.99, а цены убывают.")
    void shouldSortProductsByPriceHighToLow() {
        InventoryPage inventoryPage = loginAsStandardUser();

        inventoryPage.sortByVisibleText(SORT_HIGH_TO_LOW);
        ScreenshotUtils.attachScreenshot(getDriver(), "Каталог после сортировки Price (high to low)");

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
    @Feature("Корзина")
    @Story("Удаление товара из корзины")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("SD-006")
    @Tag("var3")
    @DisplayName("[Var 3] Удаление товара из корзины — товар исчезает из корзины")
    @Description("Добавляет Sauce Labs Backpack, переходит в корзину, удаляет товар и проверяет, что корзина пуста.")
    void shouldRemoveProductFromCart() {
        InventoryPage inventoryPage = loginAsStandardUser();
        inventoryPage.addToCart(BACKPACK_NAME);

        CartPage cartPage = inventoryPage.openCart();
        Assertions.assertTrue(
                cartPage.isItemInCart(BACKPACK_NAME),
                "Перед удалением товар '" + BACKPACK_NAME + "' должен присутствовать в корзине"
        );

        cartPage.removeItemByName(BACKPACK_NAME);

        Assertions.assertFalse(
                cartPage.isItemInCart(BACKPACK_NAME),
                "После нажатия 'Remove' товар '" + BACKPACK_NAME + "' должен исчезнуть из корзины"
        );
        Assertions.assertTrue(
                cartPage.getCartItemNames().isEmpty(),
                "Корзина должна быть пустой после удаления единственного товара"
        );
        Assertions.assertEquals(
                0,
                cartPage.getCartBadgeCount(),
                "Бейдж корзины должен исчезнуть (счётчик = 0) после удаления единственного товара"
        );
    }

    // ======================== ВАРИАНТ 4 ========================

    @Test
    @Feature("Корзина")
    @Story("Проверка содержимого корзины")
    @Severity(SeverityLevel.NORMAL)
    @TmsLink("SD-007")
    @Tag("var4")
    @DisplayName("[Var 4] Проверка содержимого корзины — название соответствует добавленному товару")
    @Description("Добавляет конкретный товар 'Sauce Labs Backpack' и проверяет его наличие и точное название в корзине.")
    void shouldDisplayAddedProductInCart() {
        InventoryPage inventoryPage = loginAsStandardUser();
        inventoryPage.addToCart(BACKPACK_NAME);

        CartPage cartPage = inventoryPage.openCart();

        Assertions.assertTrue(
                cartPage.isItemInCart(BACKPACK_NAME),
                "В корзине должен отображаться добавленный товар '" + BACKPACK_NAME + "'"
        );
        Assertions.assertEquals(
                List.of(BACKPACK_NAME),
                cartPage.getCartItemNames(),
                "Список товаров в корзине должен содержать только '" + BACKPACK_NAME + "'"
        );
    }

    @Test
    @Feature("Оформление заказа")
    @Story("Переход к форме ввода данных покупателя")
    @Severity(SeverityLevel.CRITICAL)
    @TmsLink("SD-008")
    @Tag("var4")
    @Tag("smoke")
    @DisplayName("[Var 4] Начало оформления заказа — отображается форма ввода информации")
    @Description("Добавляет товар, открывает корзину, нажимает Checkout и проверяет отображение формы первого шага.")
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

    // ======================== ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ========================

    @Step("Авторизация под стандартным пользователем standard_user")
    private InventoryPage loginAsStandardUser() {
        LoginPage loginPage = new LoginPage(getDriver()).waitForPageToLoad();
        loginPage.loginAs(STANDARD_USER, VALID_PASSWORD);
        return new InventoryPage(getDriver()).waitForPageToLoad();
    }
}
