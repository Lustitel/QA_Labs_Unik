package ru.omsu.qa.ui;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import org.openqa.selenium.logging.LogType;
import org.openqa.selenium.logging.LoggingPreferences;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.logging.Level;

/**
 * Базовый класс для UI-тестов на Selenium WebDriver 4.
 * Хранит экземпляр драйвера в {@link ThreadLocal} для изоляции тестов
 * и использования в {@link TestListener} (автоматические скриншоты и логи в Allure).
 * Используются только явные ожидания в Page Object — неявные ожидания запрещены.
 */
@ExtendWith(TestListener.class)
public abstract class BaseUiTest {

    protected static final String BASE_URL = System.getProperty("ui.base.url", "https://www.saucedemo.com/");
    protected static final Duration PAGE_LOAD_TIMEOUT = Duration.ofSeconds(15);
    private static final boolean HEADLESS = Boolean.parseBoolean(System.getProperty("headless", "true"));

    private static final ThreadLocal<WebDriver> DRIVER = new ThreadLocal<>();

    /**
     * Возвращает экземпляр {@link WebDriver} для текущего потока.
     */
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
