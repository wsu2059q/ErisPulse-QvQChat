<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";

defineOptions({ inheritAttrs: false });

const emit = defineEmits<{ "update:open": [value: boolean] }>();

const open = ref(false);
const instanceId = Math.random().toString(36).slice(2);
let openHandler: ((event: Event) => void) | null = null;
const trigger = ref<HTMLElement | null>(null);
const panel = ref<HTMLElement | null>(null);
const pos = ref({ top: "0px", left: "0px", minWidth: "0px" });

const GAP_PX = 4;
const EDGE_PX = 8;
const MAX_TRIGGER_WIDTH_PX = 240;
// 面板最小宽度：低于该值时菜单项会挤成竖排
const MIN_MENU_WIDTH_PX = 180;

watch(open, (value) => emit("update:open", value), { flush: "sync" });

/** 面板对齐触发元素右沿：下方放不下时翻到上方，四周不超出视口 */
function place(): void {
  const anchor = trigger.value?.getBoundingClientRect();
  const el = panel.value;
  if (!anchor || !el) return;
  const width = el.offsetWidth;
  const height = el.offsetHeight;
  let top = anchor.bottom + GAP_PX;
  if (top + height > window.innerHeight - EDGE_PX) top = Math.max(EDGE_PX, anchor.top - height - GAP_PX);
  const left = Math.max(EDGE_PX, Math.min(anchor.right - width, window.innerWidth - width - EDGE_PX));
  pos.value = {
    top: `${top}px`,
    left: `${left}px`,
    minWidth: `${Math.max(MIN_MENU_WIDTH_PX, Math.min(anchor.width, MAX_TRIGGER_WIDTH_PX))}px`,
  };
}

async function show(): Promise<void> {
  window.dispatchEvent(new CustomEvent("ep-menu-open", { detail: instanceId }));
  open.value = true;
  await nextTick();
  place();
}

function toggle(): void {
  if (open.value) open.value = false;
  else void show();
}

function close(): void {
  open.value = false;
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") open.value = false;
}

function onReposition(): void {
  if (open.value) place();
}

function onPanelClick(event: MouseEvent): void {
  const item = (event.target as HTMLElement).closest<HTMLButtonElement>(".menu-item");
  if (item && !item.dataset.keep) open.value = false;
}

onMounted(() => {
  window.addEventListener("keydown", onKey);
  openHandler = (event: Event) => {
    if ((event as CustomEvent).detail !== instanceId) open.value = false;
  };
  window.addEventListener("ep-menu-open", openHandler);
  window.addEventListener("resize", onReposition);
  window.addEventListener("scroll", onReposition, true);
});

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKey);
  if (openHandler) window.removeEventListener("ep-menu-open", openHandler);
  window.removeEventListener("resize", onReposition);
  window.removeEventListener("scroll", onReposition, true);
});

defineExpose({ close, toggle, isOpen: () => open.value });
</script>

<template>
  <div ref="trigger" class="menu-root" v-bind="$attrs">
    <slot name="trigger" :toggle="toggle" :open="open" />
  </div>
  <Teleport to="body">
    <div v-if="open" class="menu-mask" @pointerdown="open = false" />
    <div v-if="open" ref="panel" class="menu" :style="pos" @click="onPanelClick">
      <slot :close="close" />
    </div>
  </Teleport>
</template>
