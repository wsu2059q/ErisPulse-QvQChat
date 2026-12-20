import { reactive } from "vue";

/** 相关设置抽屉：能力页用它打开设置页里的同一组配置项 */
export const settingsDrawer = reactive<{ open: boolean; title: string; groups: string[] }>({
  open: false,
  title: "",
  groups: [],
});

export function openSettings(groups: string[], title: string): void {
  settingsDrawer.groups = groups;
  settingsDrawer.title = title;
  settingsDrawer.open = true;
}
