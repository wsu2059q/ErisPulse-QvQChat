<script setup lang="ts">
import { computed, ref } from "vue";

import { type ConfigField } from "@/api/config";
import { useRoute } from "@/app/router";
import Icon from "@/ui/Icon.vue";
import RuleFields from "./RuleFields.vue";
import { configState, titleOf } from "./model";
import { RULE_CATEGORIES, UNCATEGORIZED_GROUP, ruleCategoryOf } from "./rules";
import { CHAT_SECTIONS, type RuleSection } from "./sections";

/** 对话类别的字段最多，下面再分小节 */
const CHAT_CATEGORY = "chat";

const route = useRoute();
const query = ref("");
const showKeys = ref(false);

const category = computed(() => ruleCategoryOf(route.page) ?? RULE_CATEGORIES[0]);
const keyword = computed(() => query.value.trim().toLowerCase());

function matches(field: ConfigField): boolean {
  return [field.key, field.description, titleOf(field)].some((text) =>
    text.toLowerCase().includes(keyword.value),
  );
}

/** 没有关键词时显示当前类别；有关键词时跨类别搜索键名、标题与说明，按类别归档 */
const sections = computed<RuleSection[]>(() => {
  if (!keyword.value) return category.value?.id === CHAT_CATEGORY ? CHAT_SECTIONS : [];
  return RULE_CATEGORIES.map((item) => ({
    id: item.id,
    labelKey: item.navKey,
    keys: configState.fields
      .filter((field) => item.groups.includes(field.group) && matches(field))
      .map((field) => field.key),
  }));
});

const groups = computed(() => {
  if (keyword.value) {
    return [...RULE_CATEGORIES.flatMap((item) => item.groups), UNCATEGORIZED_GROUP];
  }
  return [...(category.value?.groups ?? []), UNCATEGORIZED_GROUP];
});
</script>

<template>
  <div class="rules-page">
    <div class="page-toolbar">
      <div class="ep-search">
        <Icon name="search" :size="15" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('settings_search_ph')" />
      </div>
      
      <div class="toolbar-end">
      <button
        type="button"
        class="btn btn-sm btn-secondary"
        :class="{ 'is-on': showKeys }"
        :aria-pressed="showKeys"
        @click="showKeys = !showKeys"
      >
        {{ $t("settings_show_keys") }}
      </button>
      </div>
    </div>

    <RuleFields
      :groups="groups"
      :sections="sections"
      :exact="Boolean(keyword)"
      :show-keys="showKeys"
    />
  </div>
</template>

<style scoped>
.rules-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
</style>
