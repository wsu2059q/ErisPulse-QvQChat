<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import {
  connectMcpServer,
  deleteMcpServer,
  disconnectMcpServer,
  getMcp,
  saveMcpServer,
  type McpClient,
  type McpServer,
} from "@/api/agent";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpSelect from "@/ui/EpSelect.vue";
import Icon from "@/ui/Icon.vue";

const TRANSPORTS = [
  { value: "stdio", label: "stdio" },
  { value: "http", label: "http" },
];

const { loading, busy, read, write } = useLoader();

const servers = ref<McpServer[]>([]);
const clients = ref<McpClient[]>([]);
const editorOpen = ref(false);
const editingName = ref("");
const form = reactive({
  name: "",
  transport: "stdio",
  command: "",
  args: "",
  env: "",
  url: "",
  headers: "",
});

const rows = computed(() =>
  servers.value.map((server) => {
    const client = clients.value.find((item) => item.name === server.name);
    return { server, client, connected: client?.status === "connected" };
  }),
);

function targetOf(server: McpServer): string {
  if (server.transport === "http") return server.url ?? "";
  return [server.command, ...(server.args ?? [])].join(" ");
}

function openEditor(server?: McpServer): void {
  editingName.value = server?.name ?? "";
  form.name = server?.name ?? "";
  form.transport = server?.transport === "http" ? "http" : "stdio";
  form.command = server?.command ?? "";
  form.args = (server?.args ?? []).join("\n");
  form.env = server?.env ? JSON.stringify(server.env, null, 2) : "";
  form.url = server?.url ?? "";
  form.headers = server?.headers ? JSON.stringify(server.headers, null, 2) : "";
  editorOpen.value = true;
}

function parseJson(text: string): Record<string, string> | null | undefined {
  if (!text.trim()) return undefined;
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" && !Array.isArray(value) ? value : null;
  } catch {
    return null;
  }
}

async function save(): Promise<void> {
  if (!form.name.trim()) {
    toast(t("mcp_name_required"), "er");
    return;
  }
  const payload: Record<string, unknown> = { name: form.name.trim(), transport: form.transport };
  if (form.transport === "http") {
    const headers = parseJson(form.headers);
    if (headers === null) {
      toast("JSON", "er");
      return;
    }
    payload.url = form.url.trim();
    if (headers) payload.headers = headers;
  } else {
    const env = parseJson(form.env);
    if (env === null) {
      toast("JSON", "er");
      return;
    }
    payload.command = form.command.trim();
    payload.args = form.args.split("\n").map((line) => line.trim()).filter(Boolean);
    if (env) payload.env = env;
  }
  const data = await write(() => saveMcpServer(payload));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(data.error ? String(data.error) : t("saved"), data.error ? "er" : "ok");
  editorOpen.value = false;
  await load();
}

async function connect(server: McpServer): Promise<void> {
  const data = await write(() => connectMcpServer(server.name));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

async function disconnect(server: McpServer): Promise<void> {
  await write(() => disconnectMcpServer(server.name));
  await load();
}

async function connectAll(): Promise<void> {
  for (const row of rows.value) {
    if (row.connected) continue;
    await connect(row.server);
  }
}

async function remove(server: McpServer): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteMcpServer(server.name));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await load();
}

async function load(): Promise<void> {
  const data = await read(() => getMcp());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  servers.value = data.servers ?? [];
  clients.value = data.clients ?? [];
}

onMounted(load);
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(servers.length)) }}</span>
      
      <div class="toolbar-end">
      <button
        type="button"
        class="btn btn-sm btn-secondary"
        :disabled="busy || !rows.some((row) => !row.connected)"
        @click="connectAll"
      >
        {{ $t("mcp_connect_all") }}
      </button>
      <button type="button" class="btn btn-sm btn-primary" @click="openEditor()">
        <Icon name="plus" :size="14" />
        {{ $t("mcp_add") }}
      </button>
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
      </EpMenu>
      </div>
    </div>

    <div v-if="loading && !servers.length" class="row-list">
      <div v-for="n in 3" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="rows.length" class="row-list">
      <div v-for="row in rows" :key="row.server.name" class="row-card">
        <div class="row-main">
          <div class="row-title truncate">{{ row.server.name }}</div>
          <div class="row-sub mono truncate">{{ targetOf(row.server) }}</div>
        </div>
        <span class="row-meta mono">{{ row.server.transport }}</span>
        <span class="row-meta" :class="row.connected ? 'text-ok' : 'muted'">
          {{ $t(row.connected ? "mcp_status_on" : "mcp_status_off") }}
          <template v-if="row.connected"> · {{ row.client?.tools ?? 0 }}</template>
        </span>
        <div class="row-actions">
          <button
            v-if="row.connected"
            type="button"
            class="btn btn-xs btn-ghost"
            :disabled="busy"
            @click="disconnect(row.server)"
          >
            {{ $t("mcp_disconnect") }}
          </button>
          <button v-else type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="connect(row.server)">
            {{ $t("mcp_connect") }}
          </button>
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button type="button" class="menu-item" @click="openEditor(row.server)">{{ $t("edit") }}</button>
            <button type="button" class="menu-item is-danger" :disabled="busy" @click="remove(row.server)">
              {{ $t("del") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t('mcp_none')" /></div>

    <EpDrawer
      :open="editorOpen"
      :title="editingName ? $t('edit') : $t('mcp_add')"
      width="520px"
      @close="editorOpen = false"
    >
      <div class="form-grid cols-2">
        <div class="field">
          <label class="field-label">{{ $t("mcp_server") }}</label>
          <input v-model="form.name" class="ep-input mono" :disabled="Boolean(editingName)" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("mcp_transport") }}</label>
          <EpSelect v-model="form.transport" :options="TRANSPORTS" />
        </div>
      </div>

      <template v-if="form.transport === 'http'">
        <div class="field">
          <label class="field-label">URL</label>
          <input v-model="form.url" class="ep-input mono" placeholder="https://" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("mcp_headers") }}</label>
          <textarea v-model="form.headers" class="ep-input mono" placeholder="{&quot;Authorization&quot;: &quot;Bearer ...&quot;}" />
        </div>
      </template>
      <template v-else>
        <div class="field">
          <label class="field-label">{{ $t("mcp_command") }}</label>
          <input v-model="form.command" class="ep-input mono" placeholder="npx" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("mcp_args") }}</label>
          <textarea v-model="form.args" class="ep-input mono" />
        </div>
        <div class="field">
          <label class="field-label">env</label>
          <textarea v-model="form.env" class="ep-input mono" placeholder="{&quot;KEY&quot;: &quot;value&quot;}" />
        </div>
      </template>

      <template #footer>
        <button type="button" class="btn btn-secondary" @click="editorOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="save">
          <span v-if="busy" class="spinner" />
          {{ $t("save") }}
        </button>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
.mcp-table textarea {
  min-height: 96px;
}
</style>
