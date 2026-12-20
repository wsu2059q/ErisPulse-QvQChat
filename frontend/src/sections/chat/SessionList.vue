<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { api } from "@/api/client";
import { confirm } from "@/app/confirm";
import { SIDEBAR_SESSION_LIMIT } from "@/app/constants";
import { chatPath, navigate, useRoute } from "@/app/router";
import { shellState } from "@/app/shell";
import { toast } from "@/app/toast";
import { setSessionName } from "@/app/sessionNames";
import ChatLabel from "@/ui/ChatLabel.vue";
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import EpMenu from "@/ui/EpMenu.vue";
import {
  type SessionGroupKey,
  loadSessions,
  openSession,
  scheduleSearch,
  sessionGroups,
  startSessionPoll,
  state,
  stopSessionPoll,
} from "./store";
import type { Session } from "./types";

const route = useRoute();
const busyAction = ref(false);

const LIMITED_GROUPS: SessionGroupKey[] = ["recent", "sandbox"];

/** 归档分组默认折叠 */
const collapsed = ref<Record<string, boolean>>({ archived: true });

const sortLabels: Record<string, string> = {
  updated: t("sort_updated"),
  turns: t("sort_turns"),
  name: t("sort_name"),
};

const filterLabel = computed(() => {
  const parts = [`@${state.accountFilter || t("sess_all")}`, sortLabels[state.sortBy] ?? ""];
  return `${t("filter_title")} ${parts.join(" · ")}`;
});

const filterActive = computed(() => Boolean(state.accountFilter) || state.sortBy !== "updated");

const accounts = computed(() => Object.values(state.accounts));

/** 截断到上限；当前会话排在上限之外时顶替最后一项 */
function limited(items: Session[]): Session[] {
  const head = items.slice(0, SIDEBAR_SESSION_LIMIT);
  if (head.length === items.length) return head;
  const active = items.find((session) => session.chat_key === state.activeKey);
  return active && !head.includes(active) ? [...head.slice(0, -1), active] : head;
}

/** 每个分组带条目数；recent 与 sandbox 分组只列前 SIDEBAR_SESSION_LIMIT 条 */
const groups = computed(() =>
  sessionGroups().map((group) => ({
    ...group,
    count: group.items.length,
    items: LIMITED_GROUPS.includes(group.key as SessionGroupKey) ? limited(group.items) : group.items,
  })),
);

const hasMore = computed(() =>
  sessionGroups().some(
    (group) => LIMITED_GROUPS.includes(group.key) && group.items.length > SIDEBAR_SESSION_LIMIT,
  ),
);

function badgeOf(session: Session): string {
  if (session.kind === "handover") return t("hv_badge");
  if (session.kind === "sub") return t("sub_badge");
  return "";
}

function toggleGroup(key: string): void {
  collapsed.value[key] = !collapsed.value[key];
}

function groupLabel(key: string): string {
  const labels: Record<string, string> = {
    pinned: t("sess_group_pinned"),
    recent: t("sess_recent"),
    sandbox: t("chat_sandbox_group"),
    archived: t("chat_archived"),
  };
  return labels[key] ?? key;
}

/** 打开会话；不在对话分区时切到对话页，由对话页按地址打开 */
function pick(chatKey: string): void {
  shellState.navOpen = false;
  if (route.section === "chat") void openSession(chatKey);
  else navigate(chatPath(chatKey));
}

async function createSession(): Promise<void> {
  if (busyAction.value) return;
  busyAction.value = true;
  try {
    const data = await api("/api/qvq/sessions/create", "POST", {});
    if (data.__http !== 200) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return;
    }
    await loadSessions();
    if (typeof data.chat_key === "string") await openSession(data.chat_key);
  } catch (error) {
    toast(String(error), "er");
  } finally {
    busyAction.value = false;
  }
}

async function renameSession(session: Session): Promise<void> {
  if (busyAction.value) return;
  const name = window.prompt(t("session_rename"), session.name || "");
  if (name === null) return;
  busyAction.value = true;
  try {
    const data = await api("/api/qvq/session/rename", "POST", { chat_key: session.chat_key, name });
    if (data.__http !== 200) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return;
    }
    setSessionName(session.chat_key, String(data.name ?? name));
    await loadSessions();
  } catch (error) {
    toast(String(error), "er");
  } finally {
    busyAction.value = false;
  }
}

async function toggleFlag(session: Session, flag: "pinned" | "archived"): Promise<void> {
  if (busyAction.value) return;
  busyAction.value = true;
  try {
    const data = await api("/api/qvq/session/flags", "POST", { chat_key: session.chat_key, [flag]: !session[flag] });
    if (data.__http !== 200) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return;
    }
    await loadSessions();
  } catch (error) {
    toast(String(error), "er");
  } finally {
    busyAction.value = false;
  }
}

async function deleteSession(session: Session): Promise<void> {
  if (busyAction.value) return;
  if (!(await confirm(t("session_delete_confirm")))) return;
  busyAction.value = true;
  try {
    const data = await api("/api/qvq/sessions/delete", "POST", { chat_key: session.chat_key });
    if (data.__http !== 200) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return;
    }
    setSessionName(session.chat_key, "");
    await loadSessions();
  } catch (error) {
    toast(String(error), "er");
  } finally {
    busyAction.value = false;
  }
}

function clearFilter(): void {
  state.accountFilter = "";
  state.sortBy = "updated";
}

onMounted(() => {
  void loadSessions();
  startSessionPoll();
});

onBeforeUnmount(() => {
  stopSessionPoll();
});
</script>

<template>
  <div class="sessions">
    <div class="sessions-head">
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="state.query" class="ep-input" :placeholder="$t('search_ph')" @input="scheduleSearch" />
      </div>
      <EpMenu>
        <template #trigger="{ toggle }">
          <button
            type="button"
            class="btn btn-icon btn-sm"
            :class="{ 'is-active': filterActive }"
            :title="$t('filter_title')"
            @click="toggle"
          >
            <Icon name="sliders" :size="15" />
          </button>
        </template>
        <div class="menu-label">{{ $t("filter_account") }}</div>
        <button
          type="button"
          class="menu-item"
          :class="{ 'is-active': !state.accountFilter }"
          @click="state.accountFilter = ''"
        >
          <span class="truncate">{{ $t("sess_all") }}</span>
          <Icon v-if="!state.accountFilter" name="check" :size="14" class="text-accent" />
        </button>
        <button
          v-for="account in accounts"
          :key="account.account"
          type="button"
          class="menu-item"
          :class="{ 'is-active': state.accountFilter === account.account }"
          @click="state.accountFilter = account.account"
        >
          <span class="truncate">{{ account.persona || account.account }}</span>
          <span class="muted num">{{ account.sessions ?? 0 }}</span>
        </button>
        <div class="menu-sep" />
        <div class="menu-label">{{ $t("filter_sort") }}</div>
        <button
          v-for="(label, key) in sortLabels"
          :key="key"
          type="button"
          class="menu-item"
          @click="state.sortBy = key as 'updated' | 'turns' | 'name'"
        >
          <span class="truncate">{{ label }}</span>
          <Icon v-if="state.sortBy === key" name="check" :size="14" class="text-accent" />
        </button>
      </EpMenu>
      <button type="button" class="btn btn-icon btn-sm" :title="$t('chat_new')" @click="createSession">
        <Icon name="plus" :size="15" />
      </button>
    </div>
    <button v-if="filterActive" type="button" class="sessions-filter" @click="clearFilter">
      <span class="truncate">{{ filterLabel }}</span>
      <Icon name="x" :size="13" />
    </button>

    <div class="sessions-list">
      <div v-for="group in groups" :key="group.key" class="sess-group">
        <button type="button" class="sess-group-head" @click="toggleGroup(group.key)">
          <Icon :name="collapsed[group.key] ? 'chevron-right' : 'chevron-down'" :size="12" />
          <span class="sess-group-label">{{ groupLabel(group.key) }}</span>
          <span class="num">{{ group.count }}</span>
        </button>
        <template v-if="!collapsed[group.key]">
          <div
            v-for="session in group.items"
            :key="session.chat_key"
            class="sess-item"
            :class="{ active: session.chat_key === state.activeKey }"
            @mousedown.prevent
            @click="pick(session.chat_key)"
          >
            <div class="sess-main">
              <div class="sess-title truncate"><ChatLabel :chat-key="session.chat_key" :name="session.name" /></div>
              <div v-if="session.name" class="sess-key truncate">{{ session.chat_key }}</div>
            </div>
            <span v-if="badgeOf(session)" class="chip">{{ badgeOf(session) }}</span>
            <EpMenu>
              <template #trigger="{ toggle }">
                <button
                  type="button"
                  class="sess-more"
                  :title="$t('chat_more')"
                  @mousedown.prevent
                  @click.stop="toggle"
                >
                  <Icon name="more" :size="15" />
                </button>
              </template>
              <button type="button" class="menu-item" @click="toggleFlag(session, 'pinned')">
                {{ session.pinned ? $t("chat_unpin") : $t("chat_pin") }}
              </button>
              <button type="button" class="menu-item" @click="toggleFlag(session, 'archived')">
                {{ session.archived ? $t("chat_unarchive") : $t("chat_archive") }}
              </button>
              <button type="button" class="menu-item" @click="renameSession(session)">
                {{ $t("session_rename") }}
              </button>
              <div class="menu-sep" />
              <button type="button" class="menu-item is-danger" @click="deleteSession(session)">
                {{ $t("chat_delete") }}
              </button>
            </EpMenu>
          </div>
        </template>
      </div>
      <button v-if="hasMore" type="button" class="sess-all" @click="navigate('/data/sessions')">
        {{ $t("qvq.session.all") }}
        <Icon name="chevron-right" :size="12" />
      </button>
      <div v-if="!groups.length && !state.loadingSessions" class="sess-empty muted">
        <span>{{ $t("chat_search_none") }}</span>
        <button v-if="!state.query.trim()" type="button" class="btn btn-sm btn-secondary" @click="createSession">
          {{ $t("chat_new") }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* 会话列表相对「对话」分组标题缩进 */
.sessions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 0 0 6px 10px;
}

.sessions-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 2px;
}

.sessions-head .ep-search {
  flex: 1;
}

.sessions-filter {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 4px 12px;
  border: none;
  border-radius: var(--radius-pill);
  background: var(--accent-soft);
  color: var(--tx-p);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.sessions-list {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.sess-group + .sess-group {
  margin-top: 4px;
}

.sess-group-head {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 8px 8px 4px;
  border: none;
  background: transparent;
  color: var(--tx-t);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.sess-group-label {
  flex: 1;
  text-align: left;
}

.sess-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 6px 5px 26px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background-color 0.3s var(--ease-smooth);
}

.sess-item:hover {
  background: var(--bg-s);
}

.sess-item.active {
  background: var(--accent-soft);
}

.sess-main {
  flex: 1;
  min-width: 0;
}

.sess-title {
  font-size: 13px;
  font-weight: 500;
  color: var(--tx-p);
}

.sess-item.active .sess-title {
  font-weight: 500;
}

.sess-key {
  margin-top: 1px;
  color: var(--tx-t);
  font-family: var(--font-mono);
  font-size: 11px;
}

.sess-more {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--tx-t);
  opacity: 0;
  cursor: pointer;
}

.sess-item:hover .sess-more,
.sess-item.active .sess-more {
  opacity: 1;
}

.sess-more:hover {
  background: var(--bg-t);
  color: var(--tx-p);
}

.sess-all {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 4px 0 0 26px;
  padding: 4px 6px;
  border: none;
  background: transparent;
  color: var(--accent);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.sess-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 24px 8px;
  font-size: 13px;
  text-align: center;
}
</style>
