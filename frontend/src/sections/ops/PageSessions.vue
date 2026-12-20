<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import {
  batchDeleteSessions,
  mergeAccounts,
  deleteArchivedSessions,
  deleteSession,
  getSessions,
  renameSession,
  setSessionFlags,
} from "@/api/ops";
import { SEARCH_DEBOUNCE_MS } from "@/app/constants";
import { useInfiniteScroll } from "@/app/infinite";
import { ensurePageSize, uiPageSize } from "@/app/page-size";
import { confirm } from "@/app/confirm";
import { chatPath, navigate } from "@/app/router";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { noteSessionNames, setSessionName } from "@/app/sessionNames";
import ChatLabel from "@/ui/ChatLabel.vue";
import { t } from "@/i18n";
import type { Session } from "@/sections/chat/types";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpModal from "@/ui/EpModal.vue";
import EpSelect from "@/ui/EpSelect.vue";
import Icon from "@/ui/Icon.vue";
import { fmtNum, fmtRel } from "@/utils/format";

const { loading, busy, read, write } = useLoader();

const sessions = ref<Session[]>([]);
const total = ref(0);
const cursor = ref("");
let generation = 0;
const archived = ref(false);
const query = ref("");
const renameOpen = ref(false);
const renameKey = ref("");
const renameValue = ref("");
const checked = ref<string[]>([]);
const selectMode = ref(false);
const mergeOpen = ref(false);
const mergePlatform = ref("");
const mergeFrom = ref("");
const mergeTo = ref("");
const mergeMode = ref<"merge" | "overwrite">("merge");

let searchTimer = 0;

const hasNext = computed(() => Boolean(cursor.value));
const allChecked = computed(() =>
  sessions.value.length > 0 && checked.value.length === sessions.value.length,
);

function flagsOf(item: Session): string[] {
  const flags: string[] = [];
  if (item.pinned) flags.push(t("chat_pin"));
  if (item.archived) flags.push(t("chat_archived"));
  if (item.live) flags.push(t("plat_running"));
  if (item.policy?.muted) flags.push(t("sess_policy_muted"));
  return flags;
}

function openRename(item: Session): void {
  renameKey.value = item.chat_key;
  renameValue.value = item.name ?? "";
  renameOpen.value = true;
}

async function submitRename(): Promise<void> {
  const data = await write(() => renameSession(renameKey.value, renameValue.value.trim()));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  setSessionName(renameKey.value, String(data.name ?? renameValue.value.trim()));
  toast(t("saved"), "ok");
  renameOpen.value = false;
  await load();
}

async function toggleFlag(item: Session, flag: "pinned" | "archived"): Promise<void> {
  const data = await write(() => setSessionFlags(item.chat_key, { [flag]: !item[flag] }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

async function remove(item: Session): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteSession(item.chat_key));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  setSessionName(item.chat_key, "");
  toast(t("deleted"), "ok");
  await load(true);
}

async function clearArchived(): Promise<void> {
  if (!(await confirm(t("sess_clear_archived")))) return;
  const data = await write(() => deleteArchivedSessions());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(`${t("deleted")} ${data.removed ?? 0}`, "ok");
  cursor.value = "";
  await load(true);
}

function isChecked(key: string): boolean {
  return checked.value.includes(key);
}

function toggleCheck(key: string): void {
  checked.value = checked.value.includes(key)
    ? checked.value.filter((item) => item !== key)
    : [...checked.value, key];
}

function exitSelect(): void {
  selectMode.value = false;
  checked.value = [];
}

function toggleAll(): void {
  checked.value = allChecked.value ? [] : sessions.value.map((item) => item.chat_key);
}

async function deleteSelected(): Promise<void> {
  if (!checked.value.length) return;
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => batchDeleteSessions(checked.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  for (const key of checked.value) setSessionName(key, "");
  toast(t("deleted"), "ok");
  checked.value = [];
  selectMode.value = false;
  await load(true);
}

function openMerge(): void {
  mergePlatform.value = "";
  mergeFrom.value = "";
  mergeTo.value = "";
  mergeMode.value = "merge";
  mergeOpen.value = true;
}

async function runMerge(): Promise<void> {
  const platform = mergePlatform.value.trim();
  const from = mergeFrom.value.trim();
  const to = mergeTo.value.trim();
  if (!platform || !from || !to || from === to) {
    toast(t("merge_invalid"), "er");
    return;
  }
  const data = await write(() => mergeAccounts(platform, from, to, mergeMode.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("merge_done").replace("{n}", String(data.migrated ?? 0)), "ok");
  mergeOpen.value = false;
  await load(true);
}

async function load(reset = true): Promise<void> {
  if (!reset && !cursor.value) return;
  const version = reset ? ++generation : generation;
  const data = await read(() =>
    getSessions({
      limit: uiPageSize.value,
      cursor: reset ? "" : cursor.value,
      archived: archived.value,
      q: query.value.trim(),
    }),
  );
  if (version !== generation) return;
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  const page = data.sessions ?? [];
  noteSessionNames(page);
  sessions.value = reset ? page : [...sessions.value, ...page];
  total.value = data.total ?? 0;
  cursor.value = data.next_cursor ?? "";
  checked.value = [];
}

const { sentinel } = useInfiniteScroll(
  () => hasNext.value && !loading.value,
  () => load(false),
);
void sentinel;

watch(query, () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => {
    cursor.value = "";
    void load(true);
  }, SEARCH_DEBOUNCE_MS);
});

function setArchived(value: boolean): void {
  archived.value = value;
  cursor.value = "";
  void load(true);
}

onMounted(async () => {
  await ensurePageSize();
  await load(true);
});
onBeforeUnmount(() => window.clearTimeout(searchTimer));
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(total)) }}</span>
      <div class="view-toggle">
        <button type="button" class="view-btn" :class="{ active: !archived }" @click="setArchived(false)">
          {{ $t("sess_all") }}
        </button>
        <button type="button" class="view-btn" :class="{ active: archived }" @click="setArchived(true)">
          {{ $t("chat_archived") }}
        </button>
      </div>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('search_ph')" />
      </div>
      
      <div class="toolbar-end">
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button v-if="!selectMode" type="button" class="menu-item" @click="selectMode = true">{{ $t("select_mode") }}</button>
        <template v-else>
          <button type="button" class="menu-item" @click="toggleAll">{{ $t(allChecked ? "audit_clear_selection" : "audit_select_page") }}</button>
          <button type="button" class="menu-item is-danger" :disabled="busy || !checked.length" @click="deleteSelected">
            {{ $t("audit_delete_selected") }}{{ checked.length ? ` · ${checked.length}` : "" }}
          </button>
          <button type="button" class="menu-item" @click="exitSelect">{{ $t("select_exit") }}</button>
        </template>
        <div class="menu-sep" />
        <button type="button" class="menu-item" @click="openMerge">{{ $t("merge_account") }}</button>
        <button type="button" class="menu-item" :disabled="loading" @click="load(true)">{{ $t("refresh") }}</button>
        <div class="menu-sep" />
        <button type="button" class="menu-item is-danger" :disabled="busy || !archived" @click="clearArchived">
          {{ $t("sess_clear_archived") }}
        </button>
      </EpMenu>
      </div>
    </div>

    <div v-if="loading && !sessions.length" class="row-list">
      <div v-for="n in 5" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="sessions.length" class="row-list">
      <div v-for="item in sessions" :key="item.chat_key" class="row-card">
        <label v-if="selectMode" class="row-check" @click.stop>
          <input type="checkbox" :checked="isChecked(item.chat_key)" @change="toggleCheck(item.chat_key)" />
        </label>
        <div class="row-main">
          <button type="button" class="session-name truncate" @click="navigate(chatPath(item.chat_key))">
            <ChatLabel :chat-key="item.chat_key" :name="item.name" />
          </button>
          <div class="row-sub mono truncate">{{ item.chat_key }}</div>
          <div v-if="item.snippet" class="row-sub truncate">{{ item.snippet }}</div>
        </div>
        <span class="row-meta">{{ item.platform }}</span>
        <span class="row-meta num">{{ $t("col_turns") }} {{ fmtNum(item.turns) }}</span>
        <span class="row-meta num">{{ fmtRel(item.updated, t) }}</span>
        <div class="session-flags">
          <span v-for="flag in flagsOf(item)" :key="flag" class="chip">{{ flag }}</span>
        </div>
        <div class="row-actions">
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button type="button" class="menu-item" @click="openRename(item)">{{ $t("rename") }}</button>
            <button type="button" class="menu-item" :disabled="busy" @click="toggleFlag(item, 'pinned')">
              {{ item.pinned ? $t("chat_unpin") : $t("chat_pin") }}
            </button>
            <button type="button" class="menu-item" :disabled="busy" @click="toggleFlag(item, 'archived')">
              {{ item.archived ? $t("chat_unarchive") : $t("chat_archive") }}
            </button>
            <div class="menu-sep" />
            <button type="button" class="menu-item is-danger" :disabled="busy" @click="remove(item)">
              {{ $t("del") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t('home_recent_empty')" /></div>

    <div ref="sentinel" class="scroll-sentinel">
      <span v-if="loading && sessions.length" class="spinner" />
      <span v-else-if="!hasNext && sessions.length" class="muted">{{ $t("list_end") }}</span>
    </div>

    <EpModal :open="mergeOpen" :title="$t('merge_account')" @close="mergeOpen = false">
      <p class="muted reset-hint">{{ $t("merge_hint") }}</p>
      <div class="form-grid cols-2">
        <div class="field">
          <label class="field-label">{{ $t("merge_platform") }}</label>
          <input v-model="mergePlatform" class="ep-input mono" placeholder="onebot11" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("merge_mode") }}</label>
          <EpSelect
            v-model="mergeMode"
            :options="[{ value: 'merge', label: $t('merge_mode_merge') }, { value: 'overwrite', label: $t('merge_mode_overwrite') }]"
          />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("merge_from") }}</label>
          <input v-model="mergeFrom" class="ep-input mono" placeholder="old_account" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("merge_to") }}</label>
          <input v-model="mergeTo" class="ep-input mono" placeholder="stable_account" />
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="mergeOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="runMerge">
          <span v-if="busy" class="spinner" />
          {{ $t("merge_account") }}
        </button>
      </template>
    </EpModal>

    <EpModal :open="renameOpen" :title="$t('rename')" @close="renameOpen = false">
      <div class="field">
        <label class="field-label">{{ $t("skills_name") }}</label>
        <input v-model="renameValue" class="ep-input" @keydown.enter="submitRename" />
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="renameOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="submitRename">
          <span v-if="busy" class="spinner" />
          {{ $t("save") }}
        </button>
      </template>
    </EpModal>
  </div>
</template>

<style scoped>
.session-name {
  max-width: 100%;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--tx-p);
  font-size: 15px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.session-name:hover {
  color: var(--accent);
}

.row-check {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
}

.row-check input {
  width: 15px;
  height: 15px;
  accent-color: var(--accent-fill);
  cursor: pointer;
}

.session-flags {
  display: flex;
  flex-shrink: 0;
  flex-wrap: wrap;
  gap: 4px;
}

.pager {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 2px;
}
</style>
