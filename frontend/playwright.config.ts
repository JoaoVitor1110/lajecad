import { defineConfig } from "@playwright/test";

const PORTA = 8765;

/** Testes no navegador contra o app de verdade (API + telas compiladas), com um SQLite novo a cada rodada. */
export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: `http://127.0.0.1:${PORTA}`, trace: "retain-on-failure" },
  webServer: {
    command: `node e2e/servidor.mjs ${PORTA}`,
    url: `http://127.0.0.1:${PORTA}/api/saude`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
