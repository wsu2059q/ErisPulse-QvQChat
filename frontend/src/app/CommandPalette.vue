<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";

import { api } from "@/api/client";
import { LANGS, lang, setLang, t } from "@/i18n";
import { setThemeMode, themeMode, type ThemeMode } from "@/app/theme";
import Icon from "@/ui/Icon.vue";
import type { IconName } from "@/ui/icons";
import { chatPath, navigate, pagePath } from "./router";
import { SECTIONS } from "./sections";

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

const query = ref("");
const active = ref(0);
const input = ref<HTMLInputElement | null>(null);

interface PaletteItem {
  key: string;
  label: string;
  section: string;
  path?: string;
  icon: IconName;
  run?: () => void | Promise<void>;
}

const THEME_ORDER: ThemeMode[] = ["auto", "light", "dark"];

function nextTheme(): ThemeMode {
  const index = THEME_ORDER.indexOf(themeMode.mode);
  return THEME_ORDER[(index + 1) % THEME_ORDER.length] ?? "auto";
}

function nextLanguage(): { id: (typeof LANGS)[number]["id"]; label: string } {
  const index = LANGS.findIndex((item) => item.id === lang.value);
  return LANGS[(index + 1) % LANGS.length] ?? LANGS[0]!;
}

async function newSandboxChat(): Promise<void> {
  const data = await api<{ chat_key?: string }>("/api/qvq/sessions/create", "POST", {});
  if (data.chat_key) navigate(chatPath(data.chat_key));
}

const items = computed<PaletteItem[]>(() => {
  const nextLang = nextLanguage();
  const rows: PaletteItem[] = [
    {
      key: "act:new_chat",
      label: t("quick_act_new_chat"),
      section: "",
      icon: "plus",
      run: newSandboxChat,
    },
    {
      key: "act:theme",
      label: t("quick_act_theme"),
      section: t(`qvq.theme.${nextTheme()}`),
      icon: nextTheme() === "dark" ? "moon" : "sun",
      run: () => setThemeMode(nextTheme()),
    },
    {
      key: "act:lang",
      label: t("quick_act_lang"),
      section: nextLang.label,
      icon: "globe",
      run: () => setLang(nextLang.id),
    },
    { key: "chat", label: t("qvq.section.chat"), section: "", path: "/chat", icon: "message" },
  ];
  for (const section of SECTIONS) {
    for (const page of section.pages) {
      rows.push({
        key: `${section.id}/${page.id}`,
        label: t(page.navKey),
        section: t(section.navKey),
        path: pagePath(section.id, page.id),
        icon: page.icon,
      });
    }
  }
  return rows;
});

const filtered = computed(() => {
  const needle = query.value.trim().toLowerCase();
  if (!needle) return items.value;
  return items.value.filter((item) =>
    `${item.label} ${item.section}`.toLowerCase().includes(needle),
  );
});

watch(
  () => props.open,
  async (open) => {
    if (!open) return;
    query.value = "";
    active.value = 0;
    await nextTick();
    input.value?.focus();
  },
);

watch(filtered, () => {
  active.value = 0;
});

function choose(item?: PaletteItem): void {
  if (!item) return;
  if (item.run) void item.run();
  else if (item.path) navigate(item.path);
  emit("close");
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") {
    emit("close");
    return;
  }
  if (event.key === "ArrowDown") {
    event.preventDefault();
    active.value = Math.min(active.value + 1, Math.max(0, filtered.value.length - 1));
    return;
  }
  if (event.key === "ArrowUp") {
    event.preventDefault();
    active.value = Math.max(0, active.value - 1);
    return;
  }
  if (event.key === "Enter") {
    event.preventDefault();
    choose(filtered.value[active.value]);
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="palette-mask" @mousedown="emit('close')">
      <div class="palette" role="dialog" aria-modal="true" :aria-label="$t('cmd_palette_placeholder')" @mousedown.stop>
        <div class="palette-search">
          <Icon name="search" :size="16" class="muted" />
          <input
            ref="input"
            v-model="query"
            class="ep-input"
            :placeholder="$t('cmd_palette_placeholder')"
            @keydown="onKey"
          />
        </div>
        <div v-if="filtered.length" class="palette-list">
          <button
            v-for="(item, index) in filtered"
            :key="item.key"
            type="button"
            class="palette-item"
            :class="{ active: index === active }"
            @mouseenter="active = index"
            @click="choose(item)"
          >
            <Icon :name="item.icon" :size="15" class="palette-ico" />
            <span class="truncate">{{ item.label }}</span>
            <span class="muted truncate palette-section">{{ item.section }}</span>
          </button>
        </div>
        <div v-else class="muted palette-empty">{{ $t("cmd_palette_empty") }}</div>
        <div class="palette-hint muted">{{ $t("cmd_palette_hint") }}</div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.palette-mask {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding-top: 12vh;
  background: var(--modal);
}

.palette {
  display: flex;
  flex-direction: column;
  width: min(560px, calc(100vw - 24px));
  max-height: min(64vh, 620px);
  padding: 10px;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  background: var(--glass-strong);
  -webkit-backdrop-filter: var(--glass-blur);
  backdrop-filter: var(--glass-blur);
  box-shadow: var(--shadow-float);
}

.palette-search {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 10px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
}

.palette-search .ep-input {
  border: 0;
  background: transparent;
  box-shadow: none;
}

.palette-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 8px;
  overflow-y: auto;
}

.palette-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--tx-p);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.palette-item.active,
.palette-item:hover {
  background: var(--accent-soft);
}

.palette-ico {
  flex-shrink: 0;
  color: var(--tx-t);
}

.palette-section {
  margin-left: auto;
  max-width: 35%;
  font-size: 12px;
}

.palette-empty {
  padding: 20px 10px;
  font-size: 13px;
}

.palette-hint {
  margin-top: 6px;
  padding: 4px 10px 2px;
  font-size: 11px;
}
</style>
