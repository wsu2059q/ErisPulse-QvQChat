<script setup lang="ts">
import { authState } from "./app/auth";
import AppShell from "./app/AppShell.vue";
import LoginPage from "./app/LoginPage.vue";
import EpConfirm from "./ui/EpConfirm.vue";
import EpToastHost from "./ui/EpToastHost.vue";
</script>

<template>
  <div v-if="authState.checking" class="boot">
    <span class="spinner" />
  </div>
  <LoginPage v-else-if="!authState.loggedIn" />
  <AppShell v-else />
  <EpConfirm />
  <EpToastHost />
</template>

<style scoped>
.boot {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
}
</style>
