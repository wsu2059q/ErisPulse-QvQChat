import { reactive } from "vue";

import { THEME_MIRROR_INTERVAL_MS } from "./constants";

export type ThemeMode = "auto" | "light" | "dark";

const STORAGE_KEY = "qvq_theme";
const THEME_MODES: ThemeMode[] = ["auto", "light", "dark"];

/** 与宿主同步的根节点属性；主题属性单独解析后写入 data-theme */
const MIRRORED_ATTRS = ["data-oled", "data-density", "data-ui-style"];
/** 与背景图模式相关的属性 */
const BACKGROUND_ATTRS = ["data-bg-level", "data-bg-effect"];
/** 内嵌在宿主（ErisPulse Dashboard）时根节点标记：壳层据此收敛为统一布局 */
export const EMBEDDED_CLASS = "qvq-embedded";

/** 与宿主同名的设计令牌：直接镜像，使内嵌视图跟随宿主主题包 / 换肤 / 密度 */
const HOST_TOKENS = [
  "--bg-p",
  "--bg-s",
  "--bg-t",
  "--bg-float",
  "--tx-p",
  "--tx-s",
  "--tx-t",
  "--bd",
  "--bd-h",
  "--accent",
  "--accent-h",
  "--accent-rgb",
  "--accent-soft",
  "--accent-ring",
  "--accent-solid",
  "--accent-solid-h",
  "--accent-ink",
  "--fg-on-accent",
  "--accent-fill",
  "--accent-fill-h",
  "--ok-c",
  "--ok-bg",
  "--ok-bd",
  "--wr-c",
  "--wr-bg",
  "--wr-bd",
  "--er-c",
  "--er-bg",
  "--er-bd",
  "--er-fill",
  "--pr-c",
  "--pr-bg",
  "--pr-bd",
  "--sc-c",
  "--sc-bg",
  "--sc-bd",
  "--lk",
  "--focus-ring",
  "--modal",
  "--sh",
  "--shadow-card",
  "--shadow-hover",
  "--shadow-float",
  "--shadow-btn",
  "--glass-bg",
  "--glass-strong",
  "--glass-border",
  "--glass-highlight",
  "--glass-blur",
  "--radius-xs",
  "--radius-sm",
  "--radius-md",
  "--radius-lg",
  "--radius-xl",
  "--radius-panel",
  "--gap-shell",
  "--font-body",
] as const;

/** 本页特有令牌：由宿主基础令牌推导，避免内嵌时与宿主视觉脱节 */
const DERIVED_TOKENS = [
  "--action",
  "--accent-fill-grad",
  "--accent-veil",
  "--accent-glow",
  "--radius-row",
  "--card-sheen",
  "--glass-sheen",
] as const;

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

/** 清空内嵌时写入的令牌覆盖，回到本页自带令牌 */
function clearHostTokens(): void {
  const target = document.documentElement.style;
  for (const name of [...HOST_TOKENS, ...DERIVED_TOKENS]) target.removeProperty(name);
}

/** 镜像宿主的 CSS 令牌：颜色、阴影、圆角、字体随宿主主题一起切换 */
function mirrorTokens(host: HostDocument): void {
  const source = getComputedStyle(host.html);
  const target = document.documentElement.style;
  const read = (name: string): string => source.getPropertyValue(name).trim();
  for (const name of HOST_TOKENS) {
    const value = read(name);
    if (value) target.setProperty(name, value);
    else target.removeProperty(name);
  }
  const fill = read("--accent-fill") || read("--accent-solid") || read("--accent");
  if (fill) {
    target.setProperty("--accent-fill", fill);
    target.setProperty("--accent-fill-h", read("--accent-fill-h") || read("--accent-solid-h") || fill);
    target.setProperty("--action", fill);
    target.setProperty("--accent-fill-grad", fill);
  }
  const soft = read("--accent-soft");
  if (soft) target.setProperty("--accent-veil", soft);
  const ring = read("--accent-ring");
  if (ring) target.setProperty("--accent-glow", ring);
  const rowRadius = read("--radius-md");
  if (rowRadius) target.setProperty("--radius-row", rowRadius);
  target.setProperty("--card-sheen", "var(--bg-t)");
  target.setProperty("--glass-sheen", "none");
}

/** 同步宿主的主题属性、令牌与背景图 */
function mirror(host: HostDocument): void {
  const target = document.documentElement;
  target.classList.add(EMBEDDED_CLASS);
  target.dataset.theme = resolveTheme(host.html.getAttribute("data-theme"));
  for (const attr of MIRRORED_ATTRS) copyAttr(host.html, target, attr);
  mirrorTokens(host);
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
  document.documentElement.classList.toggle(EMBEDDED_CLASS, Boolean(host));
  if (host) {
    mirror(host);
    return;
  }
  clearHostTokens();
  applyLocalMode();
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
  observer.observe(host.html, {
    attributes: true,
    attributeFilter: ["data-theme", ...MIRRORED_ATTRS, ...BACKGROUND_ATTRS, "class", "style"],
  });
  observer.observe(host.body, { attributes: true, attributeFilter: ["class", "style"] });
  window.setInterval(sync, THEME_MIRROR_INTERVAL_MS);
}
