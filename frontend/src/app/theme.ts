import { reactive } from "vue";

import { THEME_MIRROR_INTERVAL_MS } from "./constants";

export type ThemeMode = "auto" | "light" | "dark";

const STORAGE_KEY = "qvq_theme";
const THEME_MODES: ThemeMode[] = ["auto", "light", "dark"];

/** 与宿主同步的根节点属性；主题属性单独解析后写入 data-theme */
const MIRRORED_ATTRS = ["data-oled", "data-density", "data-ui-style"];
/** 与背景图模式相关的属性 */
const BACKGROUND_ATTRS = ["data-bg-level", "data-bg-effect"];

/** 是否内嵌在可访问的同源页面（Dashboard）中 */
export const embedded = detectEmbedded();

export const themeMode = reactive<{ mode: ThemeMode }>({ mode: detectMode() });

const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

interface HostDocument {
  html: HTMLElement;
  body: HTMLElement;
}

function detectEmbedded(): boolean {
  try {
    if (window.parent === window) return false;
    const doc = window.parent.document;
    return Boolean(doc && doc.documentElement && doc.body);
  } catch {
    return false;
  }
}

function hostDocument(): HostDocument | null {
  if (!embedded) return null;
  try {
    const doc = window.parent.document;
    return { html: doc.documentElement, body: doc.body };
  } catch {
    return null;
  }
}

function detectMode(): ThemeMode {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark" || stored === "auto") return stored;
  } catch {
    return "auto";
  }
  return "auto";
}

/** 把主题取值落成 light 或 dark；没有明确取值时跟随系统 */
function resolveTheme(value: string | null): "light" | "dark" {
  if (value === "dark") return "dark";
  if (value === "light") return "light";
  return darkQuery.matches ? "dark" : "light";
}

/** 同步宿主的主题属性与背景图；设计令牌由本页自带，不复制宿主的自定义属性 */
function mirror(host: HostDocument): void {
  const target = document.documentElement;
  target.dataset.theme = resolveTheme(host.html.getAttribute("data-theme"));
  for (const attr of MIRRORED_ATTRS) copyAttr(host.html, target, attr);
  const wallpaper = host.html.classList.contains("bg-image");
  target.classList.toggle("bg-image", wallpaper);
  for (const attr of BACKGROUND_ATTRS) {
    if (wallpaper) copyAttr(host.html, target, attr);
    else target.removeAttribute(attr);
  }
  const style = getComputedStyle(host.body);
  setWallpaper(
    wallpaper ? style.backgroundImage : "",
    style.backgroundSize,
    style.backgroundPosition,
    style.backgroundRepeat,
  );
}

function copyAttr(from: HTMLElement, to: HTMLElement, attr: string): void {
  const value = from.getAttribute(attr);
  if (value === null) to.removeAttribute(attr);
  else to.setAttribute(attr, value);
}

function setWallpaper(image: string, size: string, position: string, repeat: string): void {
  let layer = document.getElementById("qvc-bg");
  if (!layer && image) {
    layer = document.createElement("div");
    layer.id = "qvc-bg";
    layer.setAttribute("aria-hidden", "true");
    document.body.prepend(layer);
  }
  if (!layer) return;
  layer.style.backgroundImage = image;
  layer.style.backgroundSize = size;
  layer.style.backgroundPosition = position;
  layer.style.backgroundRepeat = repeat;
}

function applyLocalMode(): void {
  const target = document.documentElement;
  target.dataset.theme = resolveTheme(themeMode.mode === "auto" ? null : themeMode.mode);
  target.removeAttribute("data-oled");
}

function sync(): void {
  const host = hostDocument();
  if (host) mirror(host);
  else applyLocalMode();
}

/** 设置主题模式；内嵌时主题跟随宿主，本设置在独立打开时生效 */
export function setThemeMode(mode: ThemeMode): void {
  themeMode.mode = mode;
  try {
    localStorage.setItem(STORAGE_KEY, mode);
  } catch {
    applyLocalMode();
    return;
  }
  applyLocalMode();
}

/** 切换到下一个主题模式 */
export function cycleThemeMode(): void {
  const index = THEME_MODES.indexOf(themeMode.mode);
  const next = THEME_MODES[(index + 1) % THEME_MODES.length];
  if (next) setThemeMode(next);
}

/** 初始化主题并开始跟随宿主与系统 */
export function initTheme(): void {
  sync();
  darkQuery.addEventListener("change", sync);
  const host = hostDocument();
  if (!host) return;
  const observer = new MutationObserver(sync);
  observer.observe(host.html, { attributes: true, attributeFilter: ["data-theme", ...MIRRORED_ATTRS, ...BACKGROUND_ATTRS, "class", "style"] });
  observer.observe(host.body, { attributes: true, attributeFilter: ["class", "style"] });
  window.setInterval(sync, THEME_MIRROR_INTERVAL_MS);
}
