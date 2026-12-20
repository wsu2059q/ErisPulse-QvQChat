<script setup lang="ts">
import { dismiss, toasts } from "@/app/toast";

import Icon from "./Icon.vue";

const ICONS = { ok: "check", er: "alert", wr: "alert", "" : "info" } as const;
</script>

<template>
  <div class="toast-host">
    <div
      v-for="item in toasts"
      :key="item.id"
      class="toast"
      :class="item.kind ? `toast-${item.kind}` : ''"
      role="status"
      @click="dismiss(item.id)"
    >
      <Icon :name="ICONS[item.kind]" :size="16" />
      <span>{{ item.text }}</span>
    </div>
  </div>
</template>
