<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, watch } from "vue";

import AccountMenu from "./AccountMenu.vue";
import CommandPalette from "./CommandPalette.vue";
import NavSidebar from "./NavSidebar.vue";
import { useRoute } from "./router";
import { initShellViewport, shellState } from "./shell";
import { embedded } from "./theme";
import { LANGS, lang, setLang } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import EpMenu from "@/ui/EpMenu.vue";
import ChatSection from "@/sections/chat/ChatSection.vue";
import SettingsDrawer from "@/sections/settings/SettingsDrawer.vue";
import PageSection from "./PageSection.vue";
import { subscribeEvents } from "./events";

initShellViewport();

const route = useRoute();

const isChat = computed(() => route.section === "chat");
function onPaletteKey(event: KeyboardEvent): void {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    shellState.paletteOpen = !shellState.paletteOpen;
  }
}

let stopEvents: (() => void) | undefined;
onMounted(() => {
  window.addEventListener("keydown", onPaletteKey);
  stopEvents = subscribeEvents(() => {});
});
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onPaletteKey);
  stopEvents?.();
});

watch(
  () => route.path,
  () => {
    shellState.navOpen = false;
  },
);
</script>

<template>
  <div class="shell" :class="{ embedded }">
    <header class="shell-top">
      <button
        type="button"
        class="btn btn-icon btn-ghost shell-menu"
        :aria-label="$t('qvq.action.menu')"
        @click="shellState.navOpen = true"
      >
        <Icon name="menu" :size="18" />
      </button>
      <div class="brand">QvQChat</div>
      <div class="spacer" />
      <div class="shell-actions">
        <button
          type="button"
          class="btn btn-icon btn-ghost"
          :aria-label="$t('cmd_palette_placeholder')"
          @click="shellState.paletteOpen = true"
        >
          <Icon name="search" :size="16" />
        </button>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button
              type="button"
              class="btn btn-icon btn-ghost"
              :aria-label="$t('qvq.action.language')"
              @click="toggle"
            >
              <Icon name="globe" :size="16" />
            </button>
          </template>
          <button
            v-for="item in LANGS"
            :key="item.id"
            type="button"
            class="menu-item"
            @click="setLang(item.id)"
          >
            <span class="truncate">{{ item.label }}</span>
            <Icon v-if="lang === item.id" name="check" :size="14" class="text-accent" />
          </button>
        </EpMenu>
        <AccountMenu />
      </div>
    </header>

    <NavSidebar v-if="!shellState.narrow" class="shell-side" :compact="embedded" />
    <main class="shell-main">
      <ChatSection v-if="isChat" />
      <PageSection v-else :section="route.section" :page="route.page" />
    </main>

    <SettingsDrawer />
    <CommandPalette :open="shellState.paletteOpen" @close="shellState.paletteOpen = false" />

    <template v-if="shellState.narrow && shellState.navOpen">
      <div class="shell-mask" @click="shellState.navOpen = false" />
      <aside class="shell-drawer" role="dialog" aria-modal="true" :aria-label="$t('qvq.nav.sections')">
        <div class="drawer-head">
          <div class="drawer-brand">QvQChat</div>
          <button
            type="button"
            class="btn btn-icon btn-ghost"
            :aria-label="$t('aria_close')"
            @click="shellState.navOpen = false"
          >
            <Icon name="x" :size="18" />
          </button>
        </div>
        <NavSidebar class="drawer-nav" />
      </aside>
    </template>
  </div>
</template>

<style scoped>
/* 外框：顶栏通栏，侧栏与内容区各占一列 */
.shell {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  grid-template-rows: 56px minmax(0, 1fr);
  gap: var(--gap-shell);
  height: 100%;
  padding: var(--gap-shell);
}

.shell-top {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 14px 0 18px;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  background: var(--glass-bg);
  -webkit-backdrop-filter: var(--glass-blur);
  backdrop-filter: var(--glass-blur);
  box-shadow: inset 0 1px 0 var(--glass-highlight);
}

.shell-menu {
  display: none;
}

.brand {
  flex-shrink: 0;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--tx-p);
}

.shell-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.shell-side {
  height: 100%;
}

.shell-main {
  grid-column: 2;
  grid-row: 2;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}

.shell-mask {
  position: fixed;
  inset: 0;
  z-index: 40;
  background: var(--modal);
}

.shell-drawer {
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 41;
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: min(320px, 88vw);
  padding: 14px 12px 12px;
  border-radius: 0 var(--radius-xl) var(--radius-xl) 0;
  background: var(--bg-p);
  box-shadow: var(--shadow-float);
  animation: slideInLeft var(--dur-fast) var(--ease-smooth) both;
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 0 2px 10px;
  border-bottom: 1px solid var(--bd);
}

.drawer-brand {
  flex-shrink: 0;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--tx-p);
}

.drawer-nav {
  flex: 1;
  min-height: 0;
  padding: 4px 0 0;
}

@media (max-width: 860px) {
  .shell {
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
    padding: 10px;
  }

  .shell-main {
    grid-column: 1 / -1;
  }

  .shell-top {
    padding: 0 4px;
  }

  .shell-menu {
    display: inline-flex;
  }
}

@media (max-width: 600px) {
  .shell {
    gap: 8px;
    padding: 8px;
    padding-top: max(8px, env(safe-area-inset-top));
    padding-bottom: max(8px, env(safe-area-inset-bottom));
  }

  .shell-top {
    border-radius: 20px;
  }

  .brand {
    font-size: 15px;
  }

  .shell-actions {
    gap: 2px;
  }
}

/* 内嵌于 ErisPulse Dashboard：去掉重复的顶栏，侧栏收敛为图标轨道，内容区铺满 */
.shell.embedded {
  grid-template-columns: 64px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  gap: 0;
  padding: 0;
}

.shell.embedded .shell-top {
  display: none;
}

/* 图标轨道铺半透明底色：内嵌画布透明，图标不直接压在宿主背景上 */
.shell.embedded .shell-side {
  grid-column: 1;
  grid-row: 1;
  padding: 10px 6px;
  border-right: 1px solid var(--bd);
  background: color-mix(in srgb, var(--bg-t) 72%, transparent);
}

.shell.embedded :deep(.side-section.active) {
  background: var(--accent-soft);
  box-shadow: none;
}

.shell.embedded .shell-main {
  grid-column: 2;
  grid-row: 1;
  padding: 12px 16px 12px 14px;
}

@media (max-width: 860px) {
  .shell.embedded {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: 48px minmax(0, 1fr);
  }

  .shell.embedded .shell-top {
    display: flex;
    grid-column: 1;
    grid-row: 1;
    border-width: 0 0 1px;
    border-radius: 0;
  }

  .shell.embedded .shell-side {
    display: none;
  }

  .shell.embedded .shell-main {
    grid-column: 1;
    grid-row: 2;
    padding: 8px 10px;
  }
}
</style>
