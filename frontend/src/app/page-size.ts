import { computed } from "vue";

import { configState, loadConfig } from "@/sections/settings/model";

export const PAGE_SIZE_DEFAULT = 100;

/** 控制台列表页大小：读取 ui_page_size；未加载配置时用默认值。 */
export const uiPageSize = computed(() => {
  const field = configState.fields.find((item) => item.key === "ui_page_size");
  const value = Number(field?.value ?? PAGE_SIZE_DEFAULT);
  return Number.isFinite(value) ? Math.min(500, Math.max(20, Math.round(value))) : PAGE_SIZE_DEFAULT;
});

export async function ensurePageSize(): Promise<void> {
  if (!configState.fields.length) await loadConfig();
}
