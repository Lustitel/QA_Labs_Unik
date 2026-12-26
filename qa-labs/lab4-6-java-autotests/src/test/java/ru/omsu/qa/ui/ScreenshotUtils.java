package ru.omsu.qa.ui;

import io.qameta.allure.Allure;
import org.openqa.selenium.OutputType;
import org.openqa.selenium.TakesScreenshot;
import org.openqa.selenium.WebDriver;

/**
 * Утилита для ручного прикрепления скриншотов страницы к Allure-отчёту
 * (по Лекции 5, слайд «Добавление скриншотов вручную»).
 */
public final class ScreenshotUtils {

    private ScreenshotUtils() {
    }

    /**
     * Снимает скриншот текущего окна браузера и прикрепляет его к текущему тесту в формате PNG.
     */
    public static void attachScreenshot(WebDriver driver, String name) {
        if (!(driver instanceof TakesScreenshot takesScreenshot)) {
            return;
        }
        byte[] screenshotBytes = takesScreenshot.getScreenshotAs(OutputType.BYTES);
        Allure.getLifecycle().addAttachment(name, "image/png", "png", screenshotBytes);
    }
}
