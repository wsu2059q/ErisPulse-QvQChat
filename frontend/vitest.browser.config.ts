import { fileURLToPath, URL } from "node:url";
import vue from "@vitejs/plugin-vue";
import { playwright } from "@vitest/browser-playwright";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  optimizeDeps: {
    include: [
      "@tanstack/vue-virtual",
      "highlight.js/lib/core",
      ...["bash", "css", "javascript", "json", "markdown", "python", "sql", "typescript", "xml", "yaml"].map(language => `highlight.js/lib/languages/${language}`),
    ],
  },
  test: {
    include: ["browser-tests/**/*.test.ts"],
    browser: {
      enabled: true,
      headless: true,
      provider: playwright(),
      instances: [{ browser: "chromium" }],
      viewport: { width: 1440, height: 1000 },
    },
  },
});
