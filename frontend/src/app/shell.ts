import { reactive } from "vue";

import { NARROW_BREAKPOINT_PX } from "./constants";

/** 应用壳的界面状态 */
export const shellState = reactive({
  /** 窄屏下导航抽屉是否展开 */
  navOpen: false,
  /** 当前是否为窄屏布局 */
  narrow: false,
  /** 命令面板（全局搜索）是否展开 */
  paletteOpen: false,
});

let watching = false;

/** 开始跟踪视口宽度；离开窄屏时收起导航抽屉。重复调用无效 */
export function initShellViewport(): void {
  if (watching) return;
  watching = true;
  const query = window.matchMedia(`(max-width: ${NARROW_BREAKPOINT_PX}px)`);
  const sync = (narrow: boolean): void => {
    shellState.narrow = narrow;
    if (!narrow) shellState.navOpen = false;
  };
  sync(query.matches);
  query.addEventListener("change", (event) => sync(event.matches));
}
