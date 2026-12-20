<script setup lang="ts">
import { computed, ref } from "vue";

import { forgetToken, getToken, setToken } from "@/api/client";
import { authState } from "@/app/auth";
import { embedded, setThemeMode, themeMode, type ThemeMode } from "@/app/theme";
import EpMenu from "@/ui/EpMenu.vue";
import Icon from "@/ui/Icon.vue";

const THEMES: { id: ThemeMode; label: string }[] = [
  { id: "auto", label: "qvq.theme.auto" },
  { id: "light", label: "qvq.theme.light" },
  { id: "dark", label: "qvq.theme.dark" },
];

const busy = ref(false);

/** 令牌来自宿主页面时登出后仍会被自动登录，所以只对独立令牌提供登出 */
const canLogout = computed(() => !embedded && Boolean(getToken()));

async function logout(): Promise<void> {
  if (busy.value) return;
  busy.value = true;
  forgetToken();
  setToken("");
  authState.loggedIn = false;
}
</script>

<template>
  <EpMenu>
    <template #trigger="{ toggle }">
      <button
        type="button"
        class="account"
        :aria-label="$t('qvq.account.title')"
        aria-haspopup="menu"
        @mousedown.prevent
        @click="toggle"
      >
        <Icon name="user" :size="15" class="account-icon" />
        <Icon name="chevron-down" :size="13" class="account-caret" />
      </button>
    </template>

    <div class="menu-label">{{ $t("qvq.theme.title") }}</div>
    <button
      v-for="item in THEMES"
      :key="item.id"
      type="button"
      class="menu-item"
      :disabled="embedded && item.id !== 'auto'"
      @click="setThemeMode(item.id)"
    >
      <span class="truncate">{{ $t(item.label) }}</span>
      <Icon v-if="themeMode.mode === item.id" name="check" :size="14" class="text-accent" />
    </button>

    <template v-if="canLogout">
      <div class="menu-sep" />
      <button type="button" class="menu-item is-danger" :disabled="busy" @click="logout">
        <span class="truncate">{{ $t("qvq.account.logout") }}</span>
      </button>
    </template>
  </EpMenu>
</template>

<style scoped>
/* 线条图标加文字，无底色 */
.account {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 36px;
  padding: 6px 8px;
  border-radius: var(--radius-pill);
  color: var(--tx-p);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color var(--dur-hover) var(--ease-smooth);
}

.account:hover {
  background: var(--accent-soft);
}

.account-icon {
  color: var(--tx-s);
}

.account-caret {
  color: var(--tx-t);
}
</style>
