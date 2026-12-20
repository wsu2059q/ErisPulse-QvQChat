<script setup lang="ts">
import { ref } from "vue";

import { authState } from "./auth";
import { authWith, setToken } from "@/api/client";
import { t } from "@/i18n";

const token = ref("");
const busy = ref(false);
const error = ref("");

async function submit(): Promise<void> {
  const value = token.value.trim();
  if (!value || busy.value) return;
  busy.value = true;
  error.value = "";
  setToken(value);
  const ok = await authWith(value);
  busy.value = false;
  if (!ok) {
    error.value = t("login_fail");
    return;
  }
  try {
    localStorage.setItem("qvq_token", value);
  } catch {
    // localStorage 不可写时令牌仅在本次会话内有效
  }
  authState.loggedIn = true;
}
</script>

<template>
  <div class="login">
    <form class="card login-card" @submit.prevent="submit">
      <div class="login-head">
        <div>
          <h1 class="login-title">QvQChat</h1>
          <p class="login-desc">{{ $t("subtitle") }}</p>
        </div>
      </div>
      <label class="field">
        <span class="field-label">{{ $t("login_token") }}</span>
        <input
          v-model="token"
          class="ep-input"
          type="password"
          autocomplete="off"
          :placeholder="$t('login_token_ph')"
        />
      </label>
      <p v-if="error" class="text-er login-error">{{ error }}</p>
      <button type="submit" class="btn btn-primary btn-block" :disabled="busy || !token.trim()">
        <span v-if="busy" class="spinner" />
        {{ $t("login_btn") }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.login {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100%;
  padding: 24px;
}

.login-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: min(360px, 100%);
  padding: 24px;
}

.login-head {
  display: flex;
  align-items: center;
  gap: 12px;
}

.login-title {
  font-size: 20px;
  font-weight: 600;
  letter-spacing: -0.02em;
}

.login-desc {
  font-size: 13px;
  color: var(--tx-t);
}

.login-error {
  font-size: 13px;
}
</style>
