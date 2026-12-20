<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, ref } from "vue";

import {
  clearProfile,
  deleteMemory,
  editProfile,
  getMemory,
  type MemoryEntry,
  type MemoryScope,
  type ProfileSection,
  type UserProfile,
} from "@/api/knowledge";
import { confirm } from "@/app/confirm";
import { useInfiniteScroll } from "@/app/infinite";
import { ensurePageSize, uiPageSize } from "@/app/page-size";
import { useLoader } from "@/app/loader";
import { ensureSessionNames } from "@/app/sessionNames";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import ChatLabel from "@/ui/ChatLabel.vue";
import EpMenu from "@/ui/EpMenu.vue";
import Icon from "@/ui/Icon.vue";
import { fmtTs } from "@/utils/format";

type MemoryTab = "entries" | "profile";

const SECTIONS: { id: ProfileSection; label: string }[] = [
  { id: "traits", label: "profile_sec_traits" },
  { id: "preferences", label: "profile_sec_preferences" },
  { id: "facts", label: "profile_sec_facts" },
];

const { loading, busy, read, write } = useLoader();

const scopes = ref<MemoryScope[]>([]);
const selected = ref("");
const tab = ref<MemoryTab>("entries");
const total = ref(0);
const offset = ref(0);
const entries = ref<MemoryEntry[]>([]);
const profileUser = ref("");
const profile = ref<UserProfile>({ traits: [], preferences: [], facts: [], updated: 0 });
const editing = ref<{ section: ProfileSection; text: string } | null>(null);

const profileTotal = computed(
  () => profile.value.traits.length + profile.value.preferences.length + profile.value.facts.length,
);

function sectionItems(section: ProfileSection): string[] {
  return profile.value[section].map((item) => item.text);
}

async function load(): Promise<void> {
  const keepProfile = tab.value === "profile";
  const previous = selected.value;
  const data = await read(() => getMemory());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  scopes.value = data.scopes ?? [];
  profileUser.value = data.profile_user ?? "";
  profile.value = data.profile ?? { traits: [], preferences: [], facts: [], updated: 0 };
  entries.value = [];
  selected.value = "";
  const target = scopes.value.find((scope) => scope.chat_key === previous) ?? scopes.value[0];
  if (target) await pick(target);
  if (keepProfile || (!target && profileTotal.value > 0)) tab.value = "profile";
  else tab.value = "entries";
}

async function loadEntries(reset = true): Promise<void> {
  if (!selected.value) return;
  const begin = reset ? 0 : offset.value;
  const data = await read(() => getMemory(selected.value, { limit: uiPageSize.value, offset: begin }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  const page = data.entries ?? [];
  entries.value = reset ? page : [...entries.value, ...page];
  total.value = data.total ?? 0;
  offset.value = begin + page.length;
  if (data.profile_user) profileUser.value = data.profile_user;
  if (data.profile) profile.value = data.profile;
  scopes.value = scopes.value.map((scope) =>
    scope.chat_key === selected.value ? { ...scope, count: total.value } : scope,
  );
}

async function pick(scope: MemoryScope): Promise<void> {
  selected.value = scope.chat_key;
  editing.value = null;
  offset.value = 0;
  tab.value = "entries";
  await loadEntries(true);
}

const { sentinel } = useInfiniteScroll(
  () => offset.value < total.value && !loading.value,
  () => loadEntries(false),
);
void sentinel;

async function removeEntry(item: MemoryEntry): Promise<void> {
  const data = await write(() => deleteMemory(selected.value, { content: item.content }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await refreshSelected();
}

async function clearScope(): Promise<void> {
  if (!(await confirm(t("memory_clear")))) return;
  const data = await write(() => deleteMemory(selected.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await refreshSelected();
}

async function refreshSelected(): Promise<void> {
  offset.value = 0;
  await loadEntries(true);
}

function startEdit(section: ProfileSection): void {
  editing.value = { section, text: sectionItems(section).join("\n") };
}

async function saveProfile(): Promise<void> {
  if (!editing.value || !profileUser.value) return;
  const section = editing.value.section;
  const items = editing.value.text.split("\n").map((line) => line.trim()).filter(Boolean);
  const data = await write(() => editProfile(profileUser.value, section, items));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  profile.value = data.profile;
  editing.value = null;
  toast(t("saved"), "ok");
}

async function clearUserProfile(): Promise<void> {
  if (!profileUser.value || !(await confirm(t("profile_card_confirm")))) return;
  const data = await write(() => clearProfile(profileUser.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  profile.value = { traits: [], preferences: [], facts: [], updated: 0 };
  toast(t("deleted"), "ok");
  if (!entries.value.length) tab.value = "entries";
}

onMounted(async () => {
  await ensurePageSize();
  void ensureSessionNames().catch(() => undefined);
  await load();
});
</script>

<template>
  <div class="memory-layout">
    <section class="list-panel memory-scopes">
      <div class="panel-head">
        <span class="panel-title">{{ $t("memory_desc") }}</span>
        <span class="spacer" />
        <button type="button" class="btn btn-icon btn-ghost" :disabled="loading" :title="$t('refresh')" @click="load">
          <Icon name="refresh" :size="15" />
        </button>
      </div>
      <div v-if="scopes.length" class="p-rows scope-rows">
        <button
          v-for="scope in scopes"
          :key="scope.chat_key"
          type="button"
          class="p-row scope-row"
          :class="{ active: scope.chat_key === selected }"
          @click="pick(scope)"
        >
          <div class="p-row-main scope-main">
            <ChatLabel :chat-key="scope.chat_key" />
            <span class="muted num scope-meta">{{ scope.count }} · {{ scope.last_text }}</span>
          </div>
        </button>
      </div>
      <div v-else class="muted empty-hint">{{ $t(loading ? "loading" : "memory_pick") }}</div>
    </section>

    <section class="list-panel memory-panel">
      <div class="memory-head">
        <div class="view-toggle">
          <button
            type="button"
            class="view-btn"
            :class="{ active: tab === 'entries' }"
            @click="tab = 'entries'"
          >
            {{ $t("memory_tab_entries") }}
            <span class="num">{{ total }}</span>
          </button>
          <button
            type="button"
            class="view-btn"
            :class="{ active: tab === 'profile' }"
            @click="tab = 'profile'"
          >
            {{ $t("memory_tab_profile") }}
            <span class="num">{{ profileTotal }}</span>
          </button>
        </div>
        <span class="spacer" />
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button
            type="button"
            class="menu-item is-danger"
            :disabled="busy || (tab === 'entries' ? !selected || !entries.length : !profileTotal)"
            @click="tab === 'entries' ? clearScope() : clearUserProfile()"
          >
            {{ tab === "entries" ? $t("memory_clear") : $t("profile_card_clear") }}
          </button>
        </EpMenu>
      </div>

      <div v-if="tab === 'entries'" class="memory-body">
        <div v-if="selected" class="scope-caption">
          <ChatLabel :chat-key="selected" detail />
          <span class="muted num">{{ total }}</span>
        </div>
        <div v-if="entries.length" class="memory-list">
          <div v-for="item in entries" :key="item.content" class="memory-row">
            <div class="memory-main">
              <span class="memory-content">{{ item.content }}</span>
              <span class="muted num memory-meta">
                <span v-if="item.category">{{ item.category }} · </span>
                {{ $t("memory_importance") }} {{ item.importance }} · {{ fmtTs(item.ts) }}
              </span>
            </div>
            <button
              type="button"
              class="btn btn-icon btn-ghost btn-xs memory-del"
              :disabled="busy"
              :title="$t('del')"
              :aria-label="$t('del')"
              @click="removeEntry(item)"
            >
              <Icon name="trash" :size="13" />
            </button>
          </div>
        </div>
        <div v-else class="muted empty-hint">{{ $t(selected ? "memory_empty" : "memory_pick") }}</div>
        <div ref="sentinel" class="scroll-sentinel">
          <span v-if="loading && entries.length" class="spinner" />
          <span v-else-if="offset >= total && entries.length" class="muted">{{ $t("list_end") }}</span>
        </div>
      </div>

      <div v-else class="profile-pane">
        <p v-if="profileTotal && !profile.scope_verified" class="muted" role="status">{{ $t('profile_review_hint') }}</p>
        <div class="profile-user-line">
          <span class="mono truncate">{{ profileUser || "—" }}</span>
          <span v-if="profile.updated" class="muted num">{{ fmtTs(profile.updated) }}</span>
        </div>
        <div class="profile-grid">
          <div v-for="section in SECTIONS" :key="section.id" class="profile-section">
            <div class="profile-head">
              <span class="profile-title">{{ $t(section.label) }}</span>
              <span class="muted num">{{ profile[section.id].length }}</span>
              <span class="spacer" />
              <button
                v-if="editing?.section !== section.id"
                type="button"
                class="btn btn-xs btn-ghost"
                :disabled="!profileUser"
                @click="startEdit(section.id)"
              >
                {{ $t("edit") }}
              </button>
            </div>
            <template v-if="editing?.section === section.id">
              <textarea v-model="editing.text" class="ep-input mono profile-editor" />
              <div class="row profile-actions">
                <button type="button" class="btn btn-xs btn-secondary" @click="editing = null">
                  {{ $t("cancel") }}
                </button>
                <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="saveProfile">
                  {{ $t("save") }}
                </button>
              </div>
            </template>
            <template v-else>
              <div v-if="sectionItems(section.id).length" class="profile-items">
                <div v-for="text in sectionItems(section.id)" :key="text" class="profile-item">{{ text }}</div>
              </div>
              <div v-else class="muted profile-none">{{ $t("profile_card_empty") }}</div>
            </template>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.memory-layout {
  display: grid;
  grid-template-columns: minmax(230px, 280px) minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}

.memory-scopes {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 260px);
  min-height: 0;
}

.scope-rows {
  min-height: 0;
  overflow-y: auto;
}

.scope-row {
  width: 100%;
  border: none;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
  border-radius: var(--radius-md);
  padding: 9px 10px;
  transition: background-color var(--dur-hover) var(--ease-smooth);
}

.scope-row:hover,
.scope-row.active {
  background: var(--accent-soft);
}

.scope-meta {
  display: block;
  margin-top: 2px;
  margin-left: 32px;
  overflow: hidden;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.memory-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 420px;
}

.memory-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--bd);
}

.memory-head .view-btn {
  gap: 6px;
}

.memory-head .view-btn .num {
  color: var(--tx-t);
  font-size: 11px;
}

.memory-body {
  padding-top: 4px;
}

.scope-caption {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 9px 2px;
  color: var(--tx-t);
  font-size: 12px;
}

.scope-caption .mono {
  min-width: 0;
}

.memory-list {
  display: flex;
  flex-direction: column;
}

.memory-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 11px 2px;
  border-bottom: 1px solid var(--bd);
}

.memory-row:last-child {
  border-bottom: 0;
}

.memory-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.memory-content {
  font-size: 14px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.memory-meta {
  font-size: 12px;
}

.memory-del {
  opacity: 0;
  flex-shrink: 0;
  transition: opacity var(--dur-hover) var(--ease-smooth);
}

.memory-row:hover .memory-del,
.memory-del:focus-visible {
  opacity: 1;
}

.empty-hint {
  padding: 16px 2px;
  font-size: 12px;
}

.scroll-sentinel {
  display: flex;
  justify-content: center;
  min-height: 20px;
  padding: 6px 0;
}

.profile-pane {
  padding-top: 4px;
}

.profile-user-line {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 2px 0;
  color: var(--tx-t);
  font-size: 12px;
}

.profile-user-line .mono {
  min-width: 0;
}

.profile-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
  margin-top: 12px;
}

.profile-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.profile-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 4px;
}

.profile-title {
  font-size: 13px;
  font-weight: 600;
}

.profile-items {
  display: flex;
  flex-direction: column;
}

.profile-item {
  padding: 8px 0;
  border-top: 1px solid var(--bd);
  font-size: 13px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.profile-item:first-child {
  border-top: 0;
  padding-top: 2px;
}

.profile-none {
  padding: 4px 0;
  font-size: 12px;
}

.profile-editor {
  min-height: 160px;
  font-size: 13px;
}

.profile-actions {
  justify-content: flex-end;
}

@media (max-width: 1100px) {
  .profile-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .memory-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .memory-scopes {
    position: static;
    max-height: none;
  }

  .scope-rows {
    max-height: 240px;
  }
}

@media (max-width: 600px) {
  .profile-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (hover: none) {
  .memory-del {
    opacity: 1;
  }
}
</style>
