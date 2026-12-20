import { onBeforeUnmount, onMounted, ref } from "vue";

/**
 * 列表滚动加载：sentinel 进入视口时调用 loadMore。
 * canLoad 应同时判断 hasNext 与 loading。
 */
export function useInfiniteScroll(canLoad: () => boolean, loadMore: () => Promise<void>) {
  const sentinel = ref<HTMLElement | null>(null);
  let observer: IntersectionObserver | null = null;
  let running = false;

  async function trigger(): Promise<void> {
    if (running || !canLoad()) return;
    running = true;
    try {
      await loadMore();
    } finally {
      running = false;
    }
  }

  onMounted(() => {
    observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) void trigger();
      },
      { rootMargin: "240px 0px" },
    );
    if (sentinel.value) observer.observe(sentinel.value);
  });

  onBeforeUnmount(() => {
    observer?.disconnect();
    observer = null;
  });

  return { sentinel, trigger };
}
