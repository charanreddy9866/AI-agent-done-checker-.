import { defineConfig } from "@playwright/test";

const port = Number(process.env.E2E_PORT ?? 8123);
const python = process.env.E2E_PYTHON ?? "python";

// Tests the production build the way it is deployed: one server that delivers both the site and the API.
export default defineConfig({
  testDir: "./e2e",
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? `http://localhost:${port}`,
    channel: process.env.E2E_CHANNEL,
    trace: "retain-on-failure",
  },
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: `"${python}" -m alembic upgrade head && "${python}" -m uvicorn app.main:app --port ${port}`,
        cwd: process.env.E2E_BACKEND ?? "../backend",
        url: `http://localhost:${port}/health/ready`,
        timeout: 60_000,
        env: {
          ENVIRONMENT: "test",
          COOKIE_SECURE: "false",
          DATABASE_URL: process.env.E2E_DATABASE_URL ?? "sqlite:///./e2e.db",
          STATIC_DIR: process.env.E2E_STATIC ?? "../frontend/out",
        },
      },
});
