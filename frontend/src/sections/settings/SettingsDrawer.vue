<script setup lang="ts">
import { ref } from "vue";

import { confirm } from "@/app/confirm";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import RuleFields from "./RuleFields.vue";
import { settingsDrawer } from "./drawer";

const editor = ref<InstanceType<typeof RuleFields> | null>(null);

async function close(): Promise<void> {
  if (editor.value?.dirtyCount && !(await confirm(t("settings_unsaved")))) return;
  settingsDrawer.open = false;
}
</script>

<template>
  <EpDrawer
    :open="settingsDrawer.open"
    :title="settingsDrawer.title"
    width="min(540px, 100vw)"
    @close="close"
  >
    <RuleFields v-if="settingsDrawer.open" ref="editor" :groups="settingsDrawer.groups" flat />
  </EpDrawer>
</template>
