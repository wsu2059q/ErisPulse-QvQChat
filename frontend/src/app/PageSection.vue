<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch, type Component } from "vue";

import { navigate, pagePath, type SectionId } from "./router";
import Icon from "@/ui/Icon.vue";
import EpMenu from "@/ui/EpMenu.vue";
import { sectionOf } from "./sections";
import { RULE_CATEGORIES } from "@/sections/settings/rules";

const props = defineProps<{ section: SectionId; page: string }>();

const RULES_VIEW = defineAsyncComponent(() => import("@/sections/settings/PageRules.vue"));

const PAGES: Record<string, Component> = {
  "agent/models": defineAsyncComponent(() => import("@/sections/agent/PageModels.vue")),
  "agent/personas": defineAsyncComponent(() => import("@/sections/agent/PagePersonas.vue")),
  "agent/skills": defineAsyncComponent(() => import("@/sections/agent/PageSkills.vue")),
  "agent/tools": defineAsyncComponent(() => import("@/sections/agent/PageTools.vue")),
  "agent/mcp": defineAsyncComponent(() => import("@/sections/agent/PageMcp.vue")),
  "agent/extensions": defineAsyncComponent(() => import("@/sections/agent/PageExtensions.vue")),
  "agent/tasks": defineAsyncComponent(() => import("@/sections/agent/PageTasks.vue")),
  "agent/triggers": defineAsyncComponent(() => import("@/sections/agent/PageTriggers.vue")),
  "knowledge/memory": defineAsyncComponent(() => import("@/sections/knowledge/PageMemory.vue")),
  "knowledge/knowledge": defineAsyncComponent(() => import("@/sections/knowledge/PageKnowledge.vue")),
  "observe/overview": defineAsyncComponent(() => import("@/sections/ops/PageOverview.vue")),
  "observe/runs": defineAsyncComponent(() => import("@/sections/ops/PageRuns.vue")),
  "observe/usage": defineAsyncComponent(() => import("@/sections/ops/PageUsage.vue")),
  "observe/inbox": defineAsyncComponent(() => import("@/sections/ops/PageInbox.vue")),
  "data/sessions": defineAsyncComponent(() => import("@/sections/ops/PageSessions.vue")),
  "data/audit": defineAsyncComponent(() => import("@/sections/ops/PageAudit.vue")),
  "data/storage": defineAsyncComponent(() => import("@/sections/ops/PageStorage.vue")),
  "settings/channels": defineAsyncComponent(() => import("@/sections/settings/PageChannels.vue")),
};

// 各规则类别共用同一个组件，切换类别时不重新挂载
for (const category of RULE_CATEGORIES) {
  PAGES[`settings/${category.id}`] = RULES_VIEW;
}

const section = computed(() => sectionOf(props.section));

const activePage = computed(() => {
  const pages = section.value?.pages ?? [];
  return pages.find((page) => page.id === props.page) ?? pages[0];
});

function isEditable(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && Boolean(target.closest("input, textarea, select, [contenteditable='true']"));
}

/** 按 / 聚焦当前页搜索框，Esc 退出输入 */
function onHotkey(event: KeyboardEvent): void {
  const active = document.activeElement;
  if (event.key === "Escape" && active instanceof HTMLElement && active.closest(".page-toolbar")) {
    active.blur();
    return;
  }
  if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey || isEditable(event.target)) return;
  const input = document.querySelector<HTMLInputElement>(".page-toolbar .ep-search input, .page-toolbar input.ep-input");
  if (!input) return;
  event.preventDefault();
  input.focus();
}

const scrollEl = ref<HTMLElement | null>(null);
const scrollKey = (section: string, page: string): string => `qvq_scroll:${section}/${page}`;

function saveScroll(section: string, page: string): void {
  if (!scrollEl.value) return;
  try {
    sessionStorage.setItem(scrollKey(section, page), String(scrollEl.value.scrollTop));
  } catch {
    return;
  }
}

async function restoreScroll(section: string, page: string): Promise<void> {
  await nextTick();
  try {
    const saved = Number(sessionStorage.getItem(scrollKey(section, page)) || 0);
    if (scrollEl.value && Number.isFinite(saved)) scrollEl.value.scrollTop = saved;
  } catch {
    return;
  }
}

watch(
  () => [props.section, props.page] as const,
  async ([section, page], old) => {
    if (old) saveScroll(old[0], old[1]);
    await restoreScroll(section, page);
    window.setTimeout(() => void restoreScroll(section, page), 120);
  },
);

onMounted(() => void restoreScroll(props.section, props.page));
onBeforeUnmount(() => saveScroll(props.section, props.page));

onMounted(() => window.addEventListener("keydown", onHotkey));
onBeforeUnmount(() => window.removeEventListener("keydown", onHotkey));

const view = computed(() => PAGES[`${props.section}/${activePage.value?.id ?? ""}`] ?? null);

watch(
  () => [props.section, props.page] as const,
  ([, page]) => {
    const pages = section.value?.pages ?? [];
    const first = pages[0];
    if (!first) return;
    if (!page) navigate(pagePath(props.section, first.id), true);
  },
  { immediate: true },
);
</script>

<template>
  <div class="page-section">
    <div
      v-if="section && section.pages.length && section.id !== 'settings'"
      class="section-tabs"
      role="tablist"
      :aria-label="$t(section.navKey)"
    >
      <button
        v-for="page in section.pages"
        :key="page.id"
        type="button"
        class="section-tab"
        :class="{ active: activePage?.id === page.id }"
        role="tab"
        :aria-selected="activePage?.id === page.id"
        @click="navigate(pagePath(section.id, page.id))"
      >
        <Icon :name="page.icon" :size="14" class="tab-ico" />
        <span class="truncate">{{ $t(page.navKey) }}</span>
      </button>
    </div>
    <div class="page-head">
      <h1 class="page-title">{{ activePage ? $t(activePage.navKey) : "" }}</h1>
      <EpMenu v-if="section?.id === 'settings'" class="settings-switch">
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-sm btn-secondary" @click="toggle">
            <Icon :name="activePage?.icon || 'settings'" :size="14" />
            <span class="truncate">{{ $t("qvq.rules.switch_category") }}</span>
            <Icon name="chevron-down" :size="13" class="muted" />
          </button>
        </template>
        <div class="settings-menu-grid">
          <button
            v-for="page in section.pages"
            :key="page.id"
            type="button"
            class="menu-item settings-menu-item"
            :class="{ active: activePage?.id === page.id }"
            @click="navigate(pagePath(section.id, page.id))"
          >
            <Icon :name="page.icon" :size="15" class="settings-menu-ico" />
            <span class="truncate">{{ $t(page.navKey) }}</span>
            <Icon v-if="activePage?.id === page.id" name="check" :size="14" class="text-accent" />
          </button>
        </div>
      </EpMenu>
    </div>
    <div ref="scrollEl" class="page-scroll">
      <component :is="view" v-if="view" />
    </div>
  </div>
</template>

<style scoped>
.page-section {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 1080px;
  height: 100%;
  min-height: 0;
  margin: 0 auto;
  gap: 4px;
}

.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-shrink: 0;
  padding: 14px 8px 14px;
}

.page-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 6px 12px 0;
}

.settings-switch {
  flex-shrink: 0;
}

.settings-switch :deep(.btn) {
  gap: 7px;
}

.settings-menu-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 8px;
  width: min(430px, calc(100vw - 16px));
  max-height: min(70vh, 560px);
  overflow-y: auto;
  padding: 2px;
}

.settings-menu-item {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  border-radius: var(--radius-md);
}

.settings-menu-item.active {
  background: var(--accent-soft);
  color: var(--tx-p);
}

.settings-menu-ico {
  flex-shrink: 0;
  color: var(--tx-t);
}

.settings-menu-item.active .settings-menu-ico {
  color: var(--accent);
}

@media (max-width: 640px) {
  .page-head {
    padding: 0 2px 12px;
  }

  .page-title {
    font-size: 20px;
  }
}

@media (max-width: 520px) {
  .settings-menu-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .page-head {
    align-items: flex-start;
  }

  .settings-switch :deep(.btn) {
    max-width: 46vw;
  }
}
</style>
