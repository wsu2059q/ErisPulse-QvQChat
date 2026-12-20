<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";

import {
  EFFORTS,
  fetchRemoteModels,
  saveProvider,
  type PoolModel,
  type Provider,
  type ProviderPreset,
} from "@/api/models";
import { isOk } from "@/api/client";
import { PROVIDER_KEYS_MAX } from "@/app/constants";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { newId } from "@/utils/id";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpSelect from "@/ui/EpSelect.vue";
import Icon from "@/ui/Icon.vue";

const props = defineProps<{ open: boolean; provider: Provider | null; presets: ProviderPreset[] }>();

const emit = defineEmits<{
  close: [];
  saved: [];
}>();

const { busy, read, write } = useLoader();

const form = reactive({
  id: "",
  name: "",
  base_url: "",
  keys: [] as { id: string; label: string; api_key: string; api_key_masked: string; enabled: boolean; status: string; cooldown_left: number }[],
  reasoning_effort: "",
  models: [] as PoolModel[],
});

const presetId = ref("");
const remote = ref<{ id: string; picked: boolean; owned: boolean }[]>([]);
const picking = ref(false);
const remoteQuery = ref("");

const isNew = computed(() => !props.provider);

const presetOptions = computed(() => props.presets.map((item) => ({ value: item.id, label: item.name })));

const effortOptions = computed(() =>
  EFFORTS.map((value) => ({ value, label: value ? t(`qvq.effort.${value}`) : t("model_effort_follow") })),
);

/** 拉取结果里还没被过滤掉的条目 */
const remoteShown = computed(() => {
  const keyword = remoteQuery.value.trim().toLowerCase();
  return remote.value.filter((item) => !keyword || item.id.toLowerCase().includes(keyword));
});

const pickedCount = computed(() => remote.value.filter((item) => item.picked).length);

function reset(): void {
  const provider = props.provider;
  form.id = provider?.id ?? "";
  form.name = provider?.name ?? "";
  form.base_url = provider?.base_url ?? "";
  form.keys = (provider?.api_keys ?? []).filter(key => key.api_key_masked).map(key => ({ ...key, api_key: "" }));
  if (!provider) addKey();
  form.reasoning_effort = provider?.reasoning_effort ?? "";
  form.models = (provider?.models ?? []).map((model) => ({ ...model }));
  presetId.value = "";
  remote.value = [];
  picking.value = false;
  remoteQuery.value = "";
}

watch(
  () => props.open,
  (open) => {
    if (open) reset();
  },
  { immediate: true },
);

function addKey(): void {
  if (form.keys.length < PROVIDER_KEYS_MAX) form.keys.push({ id: newId(), label: "", api_key: "", api_key_masked: "", enabled: true, status: "", cooldown_left: 0 });
}

function onPreset(value: string): void {
  presetId.value = value;
  const preset = props.presets.find((item) => item.id === value);
  if (!preset) return;
  form.name = form.name || preset.name;
  form.base_url = preset.base_url;
}

function onBaseUrl(): void {
  const preset = props.presets.find((item) => item.base_url && form.base_url.startsWith(item.base_url));
  presetId.value = preset?.id ?? "";
}

function remove(modelId: string): void {
  form.models = form.models.filter((model) => model.id !== modelId);
}

async function fetchList(): Promise<void> {
  const data = await read(() =>
    fetchRemoteModels({ id: form.id || undefined, base_url: form.base_url, api_key: form.keys.find(key => key.enabled && key.api_key.trim())?.api_key }),
  );
  if (!isOk(data) || !data?.ok) {
    toast(String(data?.error ?? t("models_fetch_fail")), "er");
    return;
  }
  const owned = new Set(form.models.map((model) => model.id));
  remote.value = (data.models ?? []).map((item) => ({
    id: String(item.id),
    picked: false,
    owned: owned.has(String(item.id)),
  }));
  picking.value = true;
  if (!remote.value.length) toast(t("models_remote_empty"), "wr");
}

function pickAll(): void {
  const next = pickedCount.value === 0;
  for (const item of remote.value) {
    if (!item.owned) item.picked = next;
  }
}

function addPicked(): void {
  for (const item of remote.value) {
    if (item.picked && !item.owned) form.models.push({ id: item.id, enabled: true });
  }
  picking.value = false;
  remote.value = [];
}

async function save(): Promise<void> {
  if (!form.name.trim() || !form.base_url.trim()) return;
  const data = await write(() =>
    saveProvider({
      id: form.id || undefined,
      name: form.name.trim(),
      base_url: form.base_url.trim(),
      ...((form.keys.length || props.provider?.api_keys?.some(key => key.api_key_masked)) ? { api_keys: form.keys.map(({ id, label, api_key, enabled }) => ({ id, label: label.trim(), api_key: api_key.trim(), enabled })) } : {}),
      reasoning_effort: form.reasoning_effort,
      models: form.models,
    }),
  );
  if (!isOk(data) || !data?.ok) {
    toast(String(data?.error ?? t("qvq.rules.save_failed")), "er");
    return;
  }
  toast(t("saved"), "ok");
  emit("saved");
}
</script>

<template>
  <EpDrawer
    :open="open"
    :title="$t(isNew ? 'prov_add' : 'prov_edit')"
    width="min(520px, 100vw)"
    @close="emit('close')"
  >
    <div class="prov-form">
      <div v-if="isNew" class="field">
        <label class="field-label">{{ $t("models_preset") }}</label>
        <EpSelect
          :model-value="presetId"
          :options="presetOptions"
          :placeholder="$t('models_preset')"
          searchable
          clearable
          @update:model-value="onPreset"
        />
      </div>

      <label class="field">
        <span class="field-label">{{ $t("models_name") }}</span>
        <input v-model="form.name" class="ep-input" />
      </label>

      <label class="field">
        <span class="field-label">{{ $t("models_baseurl") }}</span>
        <input v-model="form.base_url" class="ep-input" :spellcheck="false" placeholder="https://api.example.com/v1" @change="onBaseUrl" />
      </label>

      <section class="field">
        <div class="keys-head"><span class="field-label">{{ $t('provider_keys') }}</span><button type="button" class="btn btn-xs btn-secondary" :disabled="form.keys.length >= PROVIDER_KEYS_MAX" @click="addKey">{{ $t('provider_key_add') }}</button></div>
        <p class="field-desc">{{ $t('provider_keys_hint') }}</p>
        <div v-for="(key, index) in form.keys" :key="key.id" class="key-row">
          <input v-model="key.label" class="ep-input" :aria-label="$t('provider_key_label')" :placeholder="$t('provider_key_label')" />
          <input v-model="key.api_key" type="password" class="ep-input" autocomplete="new-password" :spellcheck="false" :aria-label="$t('models_apikey')" :placeholder="key.api_key_masked" />
          <div class="keys-head"><label class="check-row"><input v-model="key.enabled" type="checkbox" />{{ $t('enabled') }}</label><span v-if="key.status" class="field-desc">{{ $t(`provider_key_${key.status}`) }}<template v-if="key.cooldown_left"> · {{ key.cooldown_left }}s</template></span><button type="button" class="btn btn-xs btn-ghost" :aria-label="$t('del')" @click="form.keys.splice(index, 1)">{{ $t('del') }}</button></div>
        </div>
        <span v-if="provider" class="field-desc">{{ $t('qvq.models.key_keep') }}</span>
      </section>

      <div class="field">
        <label class="field-label">{{ $t("model_effort") }}</label>
        <EpSelect v-model="form.reasoning_effort" :options="effortOptions" />
        <p class="field-desc">{{ $t("model_effort_provider_hint") }}</p>
      </div>

      <div class="field">
        <span class="field-label">
          {{ $t("model_manage") }}
          <span class="muted num">{{ form.models.length }} {{ $t("prov_models") }}</span>
        </span>
        <div class="prov-models">
          <span v-for="model in form.models" :key="model.id" class="prov-model">
            <span class="truncate">{{ model.id }}</span>
            <button type="button" class="prov-model-x" :aria-label="$t('del')" @click="remove(model.id)">
              <Icon name="x" :size="12" />
            </button>
          </span>
        </div>
        <button
          type="button"
          class="btn btn-secondary btn-sm prov-fetch"
          :disabled="busy || !form.base_url.trim()"
          @click="fetchList"
        >
          <span v-if="busy" class="spinner" />
          {{ busy ? $t("models_fetching") : $t("models_fetch") }}
        </button>
      </div>

      <div v-if="picking" class="prov-remote">
        <div class="prov-remote-head">
          <div class="prov-remote-search">
            <Icon name="search" :size="13" class="muted" />
            <input v-model="remoteQuery" class="ep-input" :placeholder="$t('qvq.models.remote_search')" />
          </div>
          <button type="button" class="btn btn-xs btn-ghost" @click="pickAll">{{ $t("prov_remote_all") }}</button>
        </div>
        <p class="field-desc">{{ $t("prov_remote_pick") }}</p>
        <div class="prov-remote-list">
          <label
            v-for="item in remoteShown"
            :key="item.id"
            class="ep-check"
            :class="{ 'is-owned': item.owned }"
          >
            <input v-model="item.picked" type="checkbox" :disabled="item.owned" />
            <span class="truncate">{{ item.id }}</span>
            <span v-if="item.owned" class="muted">{{ $t("qvq.models.owned") }}</span>
          </label>
        </div>
        <div class="prov-remote-foot">
          <button type="button" class="btn btn-sm btn-secondary" @click="picking = false">{{ $t("cancel") }}</button>
          <button type="button" class="btn btn-sm btn-primary" :disabled="!pickedCount" @click="addPicked">
            {{ $t("prov_remote_add") }}
            <span class="num">{{ pickedCount }}</span>
          </button>
        </div>
      </div>
    </div>

    <template #footer>
      <button type="button" class="btn btn-secondary" @click="emit('close')">{{ $t("cancel") }}</button>
      <button
        type="button"
        class="btn btn-primary"
        :disabled="busy || !form.name.trim() || !form.base_url.trim()"
        @click="save"
      >
        {{ $t("save") }}
      </button>
    </template>
  </EpDrawer>
</template>

<style scoped>
.keys-head { display: flex; align-items: center; gap: 12px; justify-content: space-between; }
.key-row { display: grid; gap: 8px; padding: 12px 0; border-bottom: 1px solid var(--bd); }
.prov-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.prov-models {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.prov-model {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 3px 4px 3px 10px;
  border-radius: var(--radius-pill);
  background: var(--bg-s);
  font-size: 12px;
}

.prov-model-x {
  display: inline-flex;
  padding: 2px;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--tx-t);
  cursor: pointer;
}

.prov-model-x:hover {
  background: var(--bg-p);
  color: var(--er-c);
}

.prov-fetch {
  align-self: flex-start;
}

.prov-remote {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
}

.prov-remote-head {
  display: flex;
  gap: 8px;
}

.prov-remote-search {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
  padding-left: 10px;
  border-radius: var(--radius-md);
  background: var(--bg-t);
  box-shadow: inset 0 0 0 1px var(--bd);
}

.prov-remote-search .ep-input {
  min-height: 30px;
  padding: 3px 8px 3px 0;
  border: none;
  background: transparent;
}

.prov-remote-search .ep-input:focus {
  box-shadow: none;
}

.prov-remote-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 260px;
  overflow-y: auto;
}

.prov-remote-list .ep-check {
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  font-size: 13px;
}

.prov-remote-list .ep-check:hover {
  background: var(--bg-p);
}

.prov-remote-list .is-owned {
  color: var(--tx-t);
}

.prov-remote-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
