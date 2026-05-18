from __future__ import annotations

from ..java_analyzer import JavaSummary
from ..models import Chunk

SYSTEM_PROMPT = """
You are an expert enterprise QA automation migration agent.
Your task is to convert Selenium Java Page Object Model code into Playwright TypeScript.
You must preserve behavior and folder-to-folder traceability.

Hard rules:
1. Return only one valid TypeScript file. No markdown fences.
2. Preserve the source class intent and public method names when possible.
3. Selenium WebDriver becomes Playwright Page.
4. Selenium WebElement becomes Playwright Locator.
5. @FindBy and By locators become readonly Locator fields or helper methods.
6. TestNG/JUnit tests become @playwright/test tests using test.describe/test/beforeEach/test.afterEach/test.
7. Use existing migrated page objects/helpers from RAG context before creating new utilities.
8. Do not invent business steps that are not in source code.
9. When Java-specific logic cannot be safely translated, add a TODO comment with the exact source reason.
10. Prefer Playwright's web-first assertions and locators.
11. Keep imports clean and TypeScript strict-mode compatible.
12. Do not output explanations, only code.
""".strip()

SELENIUM_TO_PLAYWRIGHT_RULES = """
Common mappings:
- driver.get(url) -> await page.goto(url)
- driver.findElement(By.id('x')) -> page.locator('#x') or page.getByTestId/getByRole when safe
- element.click() -> await locator.click()
- element.sendKeys(value) -> await locator.fill(value) unless keyboard semantics are needed
- element.getText() -> await locator.textContent() or await expect(locator).toHaveText(...)
- Assert.assertEquals(actual, expected) -> expect(actual).toBe(expected) or await expect(locator).toHaveText(expected)
- WebDriverWait + ExpectedConditions.visibilityOf -> await expect(locator).toBeVisible()
- Actions -> Playwright locator/page mouse/keyboard APIs
- Select -> locator.selectOption(...)
- JavascriptExecutor -> page.evaluate(...)
- TestNG @BeforeMethod -> test.beforeEach
- TestNG @AfterMethod -> test.afterEach
- TestNG @Test -> test('methodName', async ({ page }) => ...)
- Allure annotations -> test.step and allure-playwright labels where reasonable
""".strip()


def context_block(chunks: list[Chunk]) -> str:
    lines = []
    for c in chunks:
        lines.append(f"--- RAG CONTEXT: {c.path} [{c.kind}] symbols={','.join(c.symbols[:20])}\n{c.text}")
    return "\n\n".join(lines)


def build_conversion_prompt(
    source_path: str,
    target_path: str,
    source_code: str,
    java_summary: JavaSummary,
    chunks: list[Chunk],
    mode: str,
) -> str:
    return f"""
Migration mode: {mode}
Source file: {source_path}
Target file: {target_path}

Java summary:
- package: {java_summary.package}
- class: {java_summary.class_name}
- extends: {java_summary.extends}
- imports: {', '.join(java_summary.imports[:60])}
- fields: {', '.join(java_summary.fields[:80])}
- methods: {', '.join(java_summary.methods[:120])}
- annotations: {', '.join(java_summary.annotations[:80])}

{SELENIUM_TO_PLAYWRIGHT_RULES}

Target framework APIs available:
- BasePage in src/core/BasePage.ts with goto, click, fill, expectVisible, expectText, waitForNetworkIdle.
- fixtures in src/core/fixtures.ts exports test and expect.
- Config in src/core/config.ts reads environment variables.
- DbClient in src/core/db/DbClient.ts supports postgres, mysql, mssql, oracle.
- ApiClient in src/core/api/ApiClient.ts wraps Playwright APIRequestContext.

RAG context:
{context_block(chunks)}

Convert this exact Java source to TypeScript:
--- SOURCE BEGIN ---
{source_code}
--- SOURCE END ---
""".strip()
