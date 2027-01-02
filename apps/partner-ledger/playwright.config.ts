import { defineConfig } from "@playwright/test";

// Runs the production build against a fresh, throwaway database on its own port.
// TEST_DATABASE_URL may name an EMPTY Postgres database to test against instead.
const port = 3107;
export default defineConfig({
  testDir: "tests/e2e",
  workers: 1,
  use: { baseURL: `http://localhost:${port}`, trace: "retain-on-failure", timezoneId: "America/New_York" },
  webServer: {
    command: `rm -rf test-results/db && npm run build && npx next start -p ${port}`,
    url: `http://localhost:${port}/login`,
    timeout: 180_000,
    reuseExistingServer: false,
    env: {
      BETTER_AUTH_SECRET: "only-for-tests-only-for-tests-only-for-tests",
      BETTER_AUTH_URL: `http://localhost:${port}`,
      SETUP_CODE: "test-code",
      DATA_DIR: "test-results/db",
      DATABASE_URL: process.env.TEST_DATABASE_URL ?? "",
    },
  },
});
