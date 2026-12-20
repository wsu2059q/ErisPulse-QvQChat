<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import { bindPersona, getPersonas, type Persona } from "@/api/agent";
import {
  getAccounts,
  identityRemove,
  identitySet,
  type AccountInfo,
  type AdapterBot,
  type AdapterInfo,
  type IdentitySuggestion,
} from "@/api/ops";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpModal from "@/ui/EpModal.vue";
import EpSelect from "@/ui/EpSelect.vue";
import Icon from "@/ui/Icon.vue";
import { fmtNum } from "@/utils/format";

const MODES = [
  { value: "alias", label: "ident_alias" },
  { value: "merge", label: "ident_merge" },
  { value: "overwrite", label: "ident_overwrite" },
];

const { loading, busy, read, write } = useLoader();

const adapters = ref<AdapterInfo[]>([]);
const accounts = ref<AccountInfo[]>([]);
const identityMap = ref<Record<string, string>>({});
const suggestions = ref<IdentitySuggestion[]>([]);
const personas = ref<Persona[]>([]);
const migrateOpen = ref(false);
const form = reactive({ source: "", target: "", mode: "merge" });

const personaOptions = computed(() =>
  personas.value.map((persona) => ({ value: persona.id, label: persona.name })),
);

const identityRows = computed(() =>
  Object.entries(identityMap.value).map(([source, target]) => ({ source, target })),
);

const onlineStatuses = new Set(["running", "online", "connected", "started"]);

function isOnline(status: string): boolean {
  return onlineStatuses.has(status);
}

function botText(bot: AdapterBot): string {
  return bot.nickname ? `${bot.nickname} · ${bot.id}` : bot.id;
}

async function setPlatformPersona(adapter: AdapterInfo, persona: string): Promise<void> {
  const data = await write(() => bindPersona(`${adapter.platform}:*`, persona));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

async function setAccountPersona(account: AccountInfo, persona: string): Promise<void> {
  const data = await write(() => bindPersona(`@${account.account}`, persona));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

function openMigrate(source = "", target = ""): void {
  form.source = !source && target ? target : source;
  form.target = !source && target ? source : target;
  form.mode = "merge";
  migrateOpen.value = true;
}

async function submitMigrate(): Promise<void> {
  if (!form.source.trim() || !form.target.trim()) return;
  if (form.mode === "overwrite" && !(await confirm(t("identity_overwrite_confirm")))) return;
  const data = await write(() => identitySet(form.source.trim(), form.target.trim(), form.mode as "alias" | "merge" | "overwrite"));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  migrateOpen.value = false;
  await load();
}

async function runSuggestion(item: IdentitySuggestion): Promise<void> {
  if (!(await confirm(t("identity_merge_confirm")))) return;
  const data = await write(() => identitySet(item.source, item.target, "merge"));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  await load();
}

async function removeMapping(source: string): Promise<void> {
  const data = await write(() => identityRemove(source));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await load();
}

async function load(): Promise<void> {
  const data = await read(() => getAccounts());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  adapters.value = data.accounts?.adapters ?? [];
  accounts.value = data.accounts?.accounts ?? [];
  identityMap.value = data.identity_map ?? {};
  suggestions.value = data.identity_suggestions ?? [];
}

async function loadPersonas(): Promise<void> {
  const data = await getPersonas();
  if (isOk(data)) personas.value = data.personas ?? [];
}

onMounted(() => {
  void load();
  void loadPersonas();
});
</script>

<template>
  <div class="page-body">
    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("plat_adapters") }}</span>
        <span class="spacer" />
        <button type="button" class="btn btn-icon btn-ghost" :disabled="loading" :title="$t('refresh')" @click="load">
          <Icon name="refresh" :size="15" />
        </button>
      </div>
      <div v-if="adapters.length" class="p-rows">
        <div v-for="adapter in adapters" :key="adapter.platform" class="p-row channel-row">
          <div class="p-row-main">
            <span class="mono">{{ adapter.platform }}</span>
            <span class="muted channel-sub">
              <span :class="isOnline(adapter.status) ? 'text-ok' : 'muted'">
                {{ isOnline(adapter.status) ? $t("plat_running") : adapter.status || $t("acct_offline") }}
              </span>
              <template v-if="adapter.bots.length">
                · {{ adapter.bots.map(botText).join("、") }}
              </template>
            </span>
          </div>
          <EpSelect
            :model-value="adapter.persona"
            :options="personaOptions"
            :placeholder="$t('col_persona')"
            :disabled="busy"
            clearable
            @update:model-value="(value: string) => setPlatformPersona(adapter, value)"
          />
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("plat_none") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("orch_accounts") }}</span>
      </div>
      <div v-if="accounts.length" class="p-rows">
        <div v-for="account in accounts" :key="account.account" class="p-row channel-row">
          <div class="p-row-main">
            <span class="mono">{{ account.account }}</span>
            <span class="muted channel-sub">
              {{ account.platforms.join(", ") || "—" }} ·
              {{ fmtNum(account.sessions) }} {{ $t("acct_sessions_unit") }}
            </span>
          </div>
          <EpSelect
            :model-value="account.persona"
            :options="personaOptions"
            :placeholder="$t('col_persona')"
            :disabled="busy"
            clearable
            @update:model-value="(value: string) => setAccountPersona(account, value)"
          />
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("orch_accounts_empty") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("ident_title") }}</span>
        <span class="spacer" />
        <button type="button" class="btn btn-sm btn-secondary" @click="openMigrate()">{{ $t("ident_manual") }}</button>
      </div>
      <div v-if="identityRows.length" class="p-rows">
        <div v-for="row in identityRows" :key="row.source" class="p-row">
          <div class="p-row-main">
            <span class="mono truncate">{{ row.source }}</span>
            <span class="mono muted truncate">→ {{ row.target }}</span>
          </div>
          <button type="button" class="btn btn-xs btn-ghost" :disabled="busy" @click="removeMapping(row.source)">
            {{ $t("ident_remove") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("ident_map_empty") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("ident_suggest") }}</span>
      </div>
      <div v-if="suggestions.length" class="p-rows">
        <div v-for="item in suggestions" :key="`${item.source}-${item.target}`" class="p-row">
          <div class="p-row-main">
            <span class="mono truncate">{{ item.source }}</span>
            <span class="mono muted truncate">→ {{ item.target }}</span>
          </div>
          <span class="muted mono suggest-detail">{{ item.detail }}</span>
          <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="runSuggestion(item)">
            {{ $t("ident_run") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("ident_empty") }}</div>
    </section>

    <EpModal :open="migrateOpen" :title="$t('identity_manage')" @close="migrateOpen = false">
      <div class="field">
        <label class="field-label">{{ $t("bind_key_col") }}</label>
        <input v-model="form.source" class="ep-input mono" :placeholder="$t('bind_hint')" />
      </div>
      <div class="field">
        <label class="field-label">{{ $t("identity_target") }}</label>
        <input v-model="form.target" class="ep-input mono" :placeholder="$t('bind_hint')" />
      </div>
      <div class="field">
        <label class="field-label">{{ $t("ident_title") }}</label>
        <EpSelect v-model="form.mode" :options="MODES.map((item) => ({ value: item.value, label: t(item.label) }))" />
        <div class="field-desc">{{ $t("identity_merge_hint") }}</div>
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="migrateOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="submitMigrate">
          <span v-if="busy" class="spinner" />
          {{ $t("ident_run") }}
        </button>
      </template>
    </EpModal>
  </div>
</template>

<style scoped>
.channel-row {
  min-height: 56px;
}

.channel-row :deep(.ep-select-root) {
  width: 170px;
}

.channel-sub {
  font-size: 12px;
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

.suggest-detail {
  flex-shrink: 0;
  font-size: 11px;
}
</style>
