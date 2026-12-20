import { fileURLToPath, URL } from "node:url";

import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vitest/config";

// 该前缀下的文件由 QvQChat 模块经 HTTP 路由提供
const BASE = "/QvQChat/static/";
// 接口转发的目标：缺省为本机 8000 端口的 ErisPulse，QVQ_API_TARGET 可指向其它后端
const API_TARGET = process.env.QVQ_API_TARGET || "http://127.0.0.1:8000";

export default defineConfig({
  base: BASE,
  plugins: [vue()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  build: {
    outDir: fileURLToPath(new URL("../QvQChat/dashboard/static", import.meta.url)),
    emptyOutDir: true,
    target: "es2022",
    sourcemap: false,
    manifest: true,
    chunkSizeWarningLimit: 600,
  },
  test: {
    include: ["src/**/*.test.ts"],
    environment: "node",
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/QvQChat/api": API_TARGET,
      "/QvQChat/v1": API_TARGET,
    },
  },
});
