package ru.omsu.qa.tests.ui;

import io.qameta.allure.Description;
import io.qameta.allure.Epic;
import io.qameta.allure.Feature;
import io.qameta.allure.Issue;
import io.qameta.allure.Severity;
import io.qameta.allure.SeverityLevel;
import io.qameta.allure.Step;
import io.qameta.allure.Story;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.openqa.selenium.By;
import org.openqa.selenium.support.ui.ExpectedConditions;
import org.openqa.selenium.support.ui.WebDriverWait;
import ru.omsu.qa.ui.BaseUiTest;
import ru.omsu.qa.ui.pages.InventoryPage;
import ru.omsu.qa.ui.pages.LoginPage;

import java.time.Duration;

/**
 * Демонстрационный класс с намеренно падающим ({@code failed}) и сломанным ({@code broken})
 * UI-тестами для отработки анализа стектрейсов и категорий дефектов в Allure Framework
 * (Лабораторная работа №6, Вариант 4).
 * <p>
 * Исключён из стандартного регрессионного прогона {@code mvn clean test} через тег {@code defect-demo}.
 * Для запуска используйте профиль: {@code mvn clean test -Pallure-demo}.
 */
@Epic("Диагностика дефектов (Лаб. 6, Вариант 4)")
@Feature("Анализ failed и broken тестов в Allure")
@Tag("ui")
@Tag("defect-demo")
@DisplayName("Демонстрация дефектов и стектрейсов — Лаб. 6 (Вариант 4)")
class AllureDefectDemoTest extends BaseUiTest {

    private static final String STANDARD_USER = "standard_user";
    private static final String VALID_PASSWORD = "secret_sauce";

    @Test
    @Story("Product defect — несоответствие ожидаемого заголовка")
    @Severity(SeverityLevel.CRITICAL)
    @Issue("BUG-UI-101")
    @DisplayName("[Demo Failed] Проверка заголовка каталога — ожидается 'Catalog' вместо 'Products'")
    @Description("Учебный падающий тест (статус Failed / категория Product defects) для демонстрации стектрейса "
            + "AssertionFailedError и автоматического скриншота страницы при падении (Вариант 4).")
    void shouldFailWhenProductsTitleMismatch() {
        InventoryPage inventoryPage = loginAsStandardUser();

        String actualTitle = inventoryPage.getPageTitle();
        Assertions.assertEquals(
                "Catalog",
                actualTitle,
                "Заголовок страницы каталога не соответствует ожидаемому значению 'Catalog'"
        );
    }

    @Test
    @Story("Test defect — ожидание отсутствующего элемента")
    @Severity(SeverityLevel.NORMAL)
    @Issue("BUG-TEST-202")
    @DisplayName("[Demo Broken] Поиск несуществующего промо-баннера — TimeoutException")
    @Description("Учебный сломанный тест (статус Broken / категория Test defects) для демонстрации "
            + "исключения Selenium TimeoutException, стектрейса и автоматического скриншота в Allure.")
    void shouldBreakWhenPromoBannerNotFound() {
        loginAsStandardUser();

        waitForPromoBanner();
    }

    @Step("Авторизация под standard_user")
    private InventoryPage loginAsStandardUser() {
        LoginPage loginPage = new LoginPage(getDriver()).waitForPageToLoad();
        loginPage.loginAs(STANDARD_USER, VALID_PASSWORD);
        return new InventoryPage(getDriver()).waitForPageToLoad();
    }

    @Step("Ожидание промо-баннера [data-test='promo-code-banner'] (таймаут 2 сек)")
    private void waitForPromoBanner() {
        new WebDriverWait(getDriver(), Duration.ofSeconds(2))
                .until(ExpectedConditions.visibilityOfElementLocated(By.cssSelector("[data-test='promo-code-banner']")));
    }
}
