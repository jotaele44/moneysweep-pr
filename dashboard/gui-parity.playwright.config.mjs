import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

function findRepositoryRoot(start) {
  let current = start;
  while (current !== path.dirname(current)) {
    if (fs.existsSync(path.join(current, ".federation", "gui-capabilities.json"))) {
      return current;
    }
    current = path.dirname(current);
  }
  throw new Error("Could not locate .federation/gui-capabilities.json");
}

const frontendRoot = path.dirname(fileURLToPath(import.meta.url));
const repositoryRoot = findRepositoryRoot(frontendRoot);
const frontendPort = process.env.GUI_FRONTEND_PORT || "5173";
const frontendUrl = `http://127.0.0.1:${frontendPort}`;
const backendUrl = "http://127.0.0.1:8000";
const seedScript = path.join(repositoryRoot, "server", "ingestion", "seed_demo.py");
const backendCommand = fs.existsSync(seedScript)
  ? "python server/ingestion/seed_demo.py && python -m uvicorn server.backend.main:app --host 127.0.0.1 --port 8000"
  : "python -m uvicorn server.backend.main:app --host 127.0.0.1 --port 8000";

export default defineConfig({
  testDir: "./tests",
  testMatch: [
    "gui-parity.spec.mjs",
    "runtime-receipt.spec.mjs",
    "campaign-finance.spec.mjs",
    "api-keys.spec.mjs",
    "data-sources.spec.mjs",
    "hud-drgr-audit.spec.mjs",
    "org-change-monitor.spec.mjs",
    "financial-leaderboards.spec.mjs",
    "ownership-deep-dive.spec.mjs",
    "grid-cell-profile.spec.mjs",
  ],
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: process.env.CI
    ? [["line"], ["html", { outputFolder: "playwright-report/gui-parity", open: "never" }], ["./tests/fixtures/runtime-receipt.mjs"]]
    : (process.env.CANONICAL_RUNTIME_RECEIPT === "1" ? [["line"], ["./tests/fixtures/runtime-receipt.mjs"]] : "line"),
  use: {
    baseURL: frontendUrl,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium-gui-parity",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: backendCommand,
      cwd: repositoryRoot,
      env: {
        ...process.env,
        ALLOWED_ORIGINS: frontendUrl,
        MONEYSWEEP_CORS_ORIGINS: frontendUrl,
        // grid-cell-profile.spec.mjs asserts the real NOT_CONFIGURED boundary, so a
        // profile root exported in the developer's shell must not leak in.
        PRII_GRID_V2_PROFILE_ROOT: "",
        PYTHONPATH: [
          path.join(repositoryRoot, "src"),
          repositoryRoot,
          process.env.PYTHONPATH,
        ]
          .filter(Boolean)
          .join(path.delimiter),
      },
      url: `${backendUrl}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort} --strictPort`,
      cwd: frontendRoot,
      env: {
        ...process.env,
        VITE_API_BASE: backendUrl,
        VITE_FEDERATION_API_BASE_URL: `${backendUrl}/api`,
        VITE_HUB_API_BASE_URL: `${backendUrl}/api`,
        VITE_SKYWATCHER_API_BASE_URL: `${backendUrl}/api`,
      },
      url: frontendUrl,
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
