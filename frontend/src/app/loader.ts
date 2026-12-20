import { ref, type Ref } from "vue";

/** 页面请求的进行状态与最近一次异常文案 */
export interface Loader {
  /** 读取请求进行中 */
  loading: Ref<boolean>;
  /** 写入请求进行中 */
  busy: Ref<boolean>;
  /** 最近一次抛出的异常文案；没有异常时为空串 */
  error: Ref<string>;
  /** 执行读取：期间 loading 为 true；抛出异常时返回 undefined 并写入 error */
  read<T>(task: () => Promise<T>): Promise<T | undefined>;
  /** 执行写入：期间 busy 为 true；抛出异常时返回 undefined 并写入 error */
  write<T>(task: () => Promise<T>): Promise<T | undefined>;
}

/** 请求进行状态：loading 对应读取，busy 对应写入 */
export function useLoader(): Loader {
  const loading = ref(false);
  const busy = ref(false);
  const error = ref("");

  const active = new Map<Ref<boolean>, number>();

  async function run<T>(flag: Ref<boolean>, task: () => Promise<T>): Promise<T | undefined> {
    active.set(flag, (active.get(flag) ?? 0) + 1);
    flag.value = true;
    error.value = "";
    try {
      return await task();
    } catch (err) {
      error.value = String(err);
      return undefined;
    } finally {
      const count = (active.get(flag) ?? 1) - 1;
      active.set(flag, count);
      flag.value = count > 0;
    }
  }

  return {
    loading,
    busy,
    error,
    read: (task) => run(loading, task),
    write: (task) => run(busy, task),
  };
}
