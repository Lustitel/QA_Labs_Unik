package ru.omsu.qa.ui;

import io.qameta.allure.Allure;
import org.junit.jupiter.api.extension.AfterTestExecutionCallback;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.TestWatcher;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.logging.LogEntries;
import org.openqa.selenium.logging.LogType;

import java.nio.charset.StandardCharsets;

/**
 * JUnit 5 расширение для автоматического прикрепления скриншотов и логов браузера в Allure
 * (по Лекции 5, слайды «Автоматические скриншоты»).
 * <p>
 * Реализует {@link AfterTestExecutionCallback} дополнительно к {@link TestWatcher}, так как
 * в жизненном цикле JUnit 5 метод {@code @AfterEach} (вызывающий {@code driver.quit()})
 * выполняется раньше {@code TestWatcher.testFailed()}/{@code testSuccessful()}.
 */
public class TestListener implements TestWatcher, AfterTestExecutionCallback {

    private static final ExtensionContext.Namespace NAMESPACE =
            ExtensionContext.Namespace.create(TestListener.class);
    private static final String ATTACHED_KEY = "allureArtifactsAttached";

    @Override
    public void afterTestExecution(ExtensionContext context) {
        boolean failed = context.getExecutionException().isPresent();
        attachArtifactsIfPossible(context, failed);
    }

    @Override
    public void testFailed(ExtensionContext context, Throwable cause) {
        attachArtifactsIfPossible(context, true);
    }

    @Override
    public void testSuccessful(ExtensionContext context) {
        attachArtifactsIfPossible(context, false);
    }

    private void attachArtifactsIfPossible(ExtensionContext context, boolean failed) {
        ExtensionContext.Store store = context.getStore(NAMESPACE);
        if (Boolean.TRUE.equals(store.get(ATTACHED_KEY, Boolean.class))) {
            return;
        }
        WebDriver driver = BaseUiTest.getDriver();
        if (driver == null) {
            return;
        }
        store.put(ATTACHED_KEY, Boolean.TRUE);

        String screenshotTitle = failed
                ? "Скриншот на месте падения теста"
                : "Скриншот после успешного прохождения теста";
        String logsTitle = failed
                ? "Логи после падения теста"
                : "Логи после успешного прохождения теста";

        try {
            ScreenshotUtils.attachScreenshot(driver, screenshotTitle);
        } catch (RuntimeException e) {
            Allure.addAttachment(
                    screenshotTitle + " (ошибка захвата)",
                    "text/plain",
                    "Не удалось снять скриншот: " + e.getMessage()
            );
        }

        try {
            LogEntries entries = driver.manage().logs().get(LogType.BROWSER);
            String logText = entries.getAll().isEmpty()
                    ? "Записей в консоли браузера нет."
                    : String.valueOf(entries.getAll());
            Allure.getLifecycle().addAttachment(
                    logsTitle,
                    "text/plain",
                    "txt",
                    logText.getBytes(StandardCharsets.UTF_8)
            );
        } catch (RuntimeException e) {
            Allure.addAttachment(
                    logsTitle + " (недоступно)",
                    "text/plain",
                    "Не удалось получить логи браузера: " + e.getMessage()
            );
        }
    }
}
