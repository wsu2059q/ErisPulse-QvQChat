<script setup lang="ts">
import { navigate, pagePath, useRoute, type SectionId } from "./router";
import { SECTIONS } from "./sections";
import { shellState } from "./shell";
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";

defineProps<{ compact?: boolean }>();

const route = useRoute();

function openSection(id: SectionId): void {
  const section = SECTIONS.find((item) => item.id === id);
  if (!section) return;
  const first = section.pages[0];
  navigate(first ? pagePath(id, first.id) : "/chat");
  shellState.navOpen = false;
}
</script>

<template>
  <nav class="side" :class="{ compact }" :aria-label="t('qvq.nav.sections')">
    <button
      v-for="section in SECTIONS"
      :key="section.id"
      type="button"
      class="side-section"
      :class="{ active: route.section === section.id }"
      :title="compact ? t(section.navKey) : undefined"
      :aria-label="t(section.navKey)"
      :aria-current="route.section === section.id ? 'page' : undefined"
      @mousedown.prevent
      @click="openSection(section.id)"
    >
      <Icon :name="section.icon" :size="17" class="side-ico" />
      <span v-if="!compact" class="truncate">{{ $t(section.navKey) }}</span>
    </button>
    <button
      v-if="compact"
      type="button"
      class="side-section side-search"
      :title="t('cmd_palette_placeholder')"
      :aria-label="t('cmd_palette_placeholder')"
      @click="shellState.paletteOpen = true"
    >
      <Icon name="search" :size="17" class="side-ico" />
    </button>
  </nav>
</template>

<style scoped>
/* 侧栏只做布局：大区直接铺在画布上，不再套玻璃卡片 */
.side {
  display: flex;
  flex-direction: column;
  min-height: 0;
  gap: 4px;
  padding: 4px 0;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.side-section {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 44px;
  padding: 8px 12px;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--tx-s);
  font-size: 14px;
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  transition:
    background-color var(--dur-hover) var(--ease-smooth),
    color var(--dur-hover) var(--ease-smooth),
    box-shadow var(--dur-hover) var(--ease-smooth);
}

.side-section:focus-visible {
  outline-offset: -2px;
}

.side-ico {
  flex-shrink: 0;
  color: var(--tx-t);
  transition: color var(--dur-hover) var(--ease-smooth);
}

.side-section:hover {
  color: var(--tx-p);
  background: color-mix(in srgb, var(--accent-soft) 70%, transparent);
}

.side-section.active {
  color: var(--tx-p);
  background: var(--bg-t);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06);
}

.side-section:hover .side-ico {
  color: var(--tx-p);
}

.side-section.active .side-ico {
  color: var(--accent);
}

/* 内嵌紧凑轨道：只留图标，悬停提示由 title 提供 */
.side.compact {
  align-items: center;
  gap: 6px;
}

.side.compact .side-section {
  justify-content: center;
  width: 44px;
  min-height: 44px;
  padding: 10px 0;
  border-radius: var(--radius-md);
}

.side.compact .side-search {
  margin-top: auto;
}
</style>
