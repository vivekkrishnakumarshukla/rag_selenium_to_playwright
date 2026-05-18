# Selenium Java → Playwright TypeScript RAG Migrator

A GitHub-ready Python migration agent that analyzes an existing **Selenium-Java Page Object Model project**, builds a local RAG index over the codebase, creates a **Playwright TypeScript replica framework**, migrates `src/main` first, and then migrates selected test folders such as `payment`, `customer`, `agreement`, etc.

This package is tailored for projects like:

```text
rac_pad_ui
  src
    main
      java
        com.rentacenter.racpad
          apis
          pages
          ui_base
      resources
        englishspanish.yaml
    test
      java
        com.rentacenter.racpad.tests
          accountmanagement
          agreement
          browserstack
          cashmanagement
          customer
          dashboard
          dapEvents
          docuSign
          e2e
          inventory
          Maxico
          MPO
          payment
          reports
          SLA
          tool
      resources
        testData
        testSuites
        allure.properties
        chaintest.properties
        smtp.properties
        zephyr.properties
  pom.xml
```

## What this migrator does

1. **Analyzes Selenium folder structure** and Java classes.
2. **Builds a local RAG index** over Java pages, APIs, base classes, resources, `pom.xml`, and tests.
3. **Creates a one-to-one Playwright TypeScript framework replica**.
4. **Migrates `src/main` first**: `apis`, `pages`, `ui_base`, and resources.
5. **Migrates tests folder-by-folder based on user input**:
   - Example: `payment` → `tests/payment/*.spec.ts`
   - Example: `customer` → `tests/customer/*.spec.ts`
6. **Streams logs to the VS Code terminal** using Rich console output and `logs/migration.log`.
7. **Generates traceability reports**:
   - `reports/file_mapping.csv`
   - `reports/structure_report.json`
   - `reports/migration_summary.md`
   - `reports/migration_events.jsonl`
8. **Switches between DeepSeek and OpenAI** using environment variables.
9. **Falls back to deterministic skeleton generation** if no LLM key is available, so the console never sits idle silently.

## Recommended migration flow

```bash
cd selenium_java_to_playwright_ts_rag_migrator
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
pip install -e .
cp .env.example .env
```

Edit `.env`:

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_MODEL=deepseek-v4-pro

# Optional fallback / alternate provider
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-5.5

# Local embeddings are default; OpenAI embeddings are optional.
EMBEDDING_PROVIDER=local
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

### 1. Analyze the existing Selenium project

```bash
spw analyze --selenium-root C:\work\rac_pad_ui --workspace C:\work\migration-workspace
```

### 2. Create the Playwright TypeScript target framework

```bash
spw create-target --selenium-root C:\work\rac_pad_ui --target-root C:\work\rac_pad_ui_playwright_ts --workspace C:\work\migration-workspace
```

### 3. Migrate Selenium `src/main` first

```bash
spw migrate-main --selenium-root C:\work\rac_pad_ui --target-root C:\work\rac_pad_ui_playwright_ts --workspace C:\work\migration-workspace
```

### 4. List available Selenium test folders

```bash
spw list-test-folders --selenium-root C:\work\rac_pad_ui
```

### 5. Migrate one test folder, for example `payment`

```bash
spw migrate-tests --selenium-root C:\work\rac_pad_ui --target-root C:\work\rac_pad_ui_playwright_ts --workspace C:\work\migration-workspace --folder payment
```

### 6. Or run end-to-end for one folder

```bash
spw migrate --selenium-root C:\work\rac_pad_ui --target-root C:\work\rac_pad_ui_playwright_ts --workspace C:\work\migration-workspace --folder payment
```

### 7. Migrate every test folder

```bash
spw migrate-tests --selenium-root C:\work\rac_pad_ui --target-root C:\work\rac_pad_ui_playwright_ts --workspace C:\work\migration-workspace --folder ALL
```

### 8. Verify one-to-one mapped files exist

```bash
spw verify --target-root C:\work\rac_pad_ui_playwright_ts --workspace C:\work\migration-workspace
```

## Output Playwright framework structure

```text
rac_pad_ui_playwright_ts
  package.json
  playwright.config.ts
  tsconfig.json
  .env.example
  src
    apis              # migrated from src/main/java/.../apis
    pages             # migrated from src/main/java/.../pages
    ui_base           # migrated from src/main/java/.../ui_base
    core              # Playwright support utilities
      api
      db
      fixtures.ts
      logger.ts
      config.ts
  resources           # migrated from src/main/resources
  test-resources      # migrated from src/test/resources
  tests
    payment           # migrated from Selenium test folder on demand
  reports
  logs
```

## Provider selection

DeepSeek first:

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=...
DEEPSEEK_MODEL=deepseek-v4-pro
```

OpenAI:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-5.5
```

No key:

```env
LLM_PROVIDER=offline
```

In offline mode, the tool still scans, maps, creates the framework, and generates deterministic skeletons with TODO markers. This is useful for validating structure before using paid models.

## How one-to-one mapping is enforced

The migration engine writes a mapping row for every source file:

```csv
source_path,target_path,source_kind,target_kind,status,notes
src/main/java/.../pages/LoginPage.java,src/pages/LoginPage.ts,page,page,migrated,LLM converted
src/test/java/.../tests/payment/PaymentTest.java,tests/payment/PaymentTest.spec.ts,test,test,migrated,LLM converted
```

The prompt also enforces these rules:

- Preserve original class intent and public method names where TypeScript allows.
- Convert Selenium `WebDriver` to Playwright `Page`.
- Convert Selenium `WebElement` and `@FindBy` to Playwright `Locator`.
- Convert TestNG/JUnit lifecycle to `test.beforeEach`, `test.afterEach`, `test.describe`, and `test`.
- Do not invent flows that do not exist in Java.
- Use existing migrated page objects and helper methods before generating new logic.
- Preserve folder names exactly for test categories.
- Add TODO comments when an exact API cannot be safely mapped.

## Playwright framework libraries included

The generated TypeScript project includes support for:

- `@playwright/test`
- `allure-playwright`
- `dotenv`
- `yaml`
- `axios`
- `pino`
- `pg`
- `mysql2`
- `mssql`
- `oracledb`
- `typescript`
- `ts-node`
- `eslint`
- `prettier`

## Notes for large enterprise codebases

For very large projects, migrate in this sequence:

1. `create-target`
2. `migrate-main`
3. `migrate-tests --folder payment`
4. Run `npm install && npx playwright test --list`
5. Fix any Java-specific edge cases reported in `reports/migration_summary.md`
6. Continue folder-by-folder

The tool is intentionally folder-driven because your Selenium tests are grouped by business domains such as `payment`, `customer`, `agreement`, `inventory`, etc.
