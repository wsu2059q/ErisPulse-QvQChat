import { reactive } from "vue";

import { apiBlob, isOk } from "@/api/client";
import {
  cancelExportJob,
  createExportJob,
  exportJobDownloadUrl,
  getExportJobs,
  type ExportJob,
} from "@/api/ops";
import { DOWNLOAD_URL_TTL_MS, EXPORT_POLL_MS } from "./constants";

/** 导出任务面板共享的状态：任务列表与正在下载的任务号 */
export const exportJobs = reactive<{ jobs: ExportJob[]; downloading: string }>({ jobs: [], downloading: "" });

let timer: number | null = null;
let polling: Promise<void> | null = null;

function isActive(job: ExportJob): boolean {
  return job.status === "queued" || job.status === "running";
}

function stopPolling(): void {
  if (timer !== null) {
    window.clearInterval(timer);
    timer = null;
  }
}

function poll(): Promise<void> {
  if (polling) return polling;
  polling = (async () => {
    try {
      const data = await getExportJobs();
      if (isOk(data)) exportJobs.jobs = data.jobs ?? [];
      if (exportJobs.jobs.some(isActive)) {
        if (timer === null) timer = window.setInterval(() => void poll(), EXPORT_POLL_MS);
      } else {
        stopPolling();
      }
    } catch {
      stopPolling();
    }
  })().finally(() => {
    polling = null;
  });
  return polling;
}

/** 刷新任务列表；有未结束的任务时开始轮询 */
export function refreshExportJobs(): Promise<void> {
  return poll();
}

/** 创建导出任务并开始跟踪进度；创建失败返回 false */
export async function startExport(body: {
  format: "json" | "zip";
  sanitize?: boolean;
  domains?: string[];
}): Promise<boolean> {
  const data = await createExportJob(body);
  if (!isOk(data)) return false;
  await poll();
  return true;
}

/** 领取成品并触发浏览器下载；成品已过期时刷新列表并返回 false */
export async function downloadExport(job: ExportJob): Promise<boolean> {
  exportJobs.downloading = job.id;
  try {
    const response = await apiBlob(exportJobDownloadUrl(job.id));
    if (!response.ok) {
      await poll();
      throw new Error(`HTTP ${response.status}`);
    }
    const url = URL.createObjectURL(await response.blob());
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = job.name;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), DOWNLOAD_URL_TTL_MS);
    return true;
  } finally {
    exportJobs.downloading = "";
  }
}

/** 取消未结束的任务，或从列表移除已结束的任务 */
export async function cancelExport(job: ExportJob): Promise<void> {
  const result = await cancelExportJob(job.id);
  if (result.__http !== 200 || !result.ok) throw new Error(result.error || `HTTP ${result.__http}`);
  await poll();
}
