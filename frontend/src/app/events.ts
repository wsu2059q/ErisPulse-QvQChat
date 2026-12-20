import { reactive } from "vue";
import { API_BASE, api, authHeaders } from "@/api/client";
import { parseData, readSse } from "@/api/stream";
import { EVENT_RECONNECT_MAX_MS, EVENT_RECONNECT_MS, EVENT_STREAM_STALE_MS } from "./constants";

export interface DashboardEvent {
  type: string;
  run_id: string;
  seq: number;
  data: Record<string, unknown>;
}
export const eventConnection = reactive({ connected: false, error: "", streamId: "" });
const subscribers = new Set<(event: DashboardEvent) => void>();
let controller: AbortController | null = null;
let timer: number | null = null;
let attempts = 0;

function notify(event: DashboardEvent): void {
  for (const subscriber of subscribers) subscriber(event);
}

async function connect(): Promise<void> {
  if (!subscribers.size || controller) return;
  const active = new AbortController();
  controller = active;
  let watchdog: number | null = null;
  let reconnect = true;
  const clearWatchdog = (): void => {
    if (watchdog !== null) window.clearTimeout(watchdog);
    watchdog = null;
  };
  const armWatchdog = (): void => {
    clearWatchdog();
    watchdog = window.setTimeout(() => {
      watchdog = null;
      eventConnection.error = "event stream stalled";
      active.abort();
    }, EVENT_STREAM_STALE_MS);
  };
  try {
    const response = await fetch(`${API_BASE}/api/qvq/events`, { headers: authHeaders(), signal: active.signal });
    if (response.status === 401) {
      reconnect = false;
      await api("/api/qvq/auth");
      active.abort();
      return;
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    eventConnection.connected = true;
    eventConnection.error = "";
    attempts = 0;
    armWatchdog();
    await readSse(response, (event) => {
      const data = parseData(event.data);
      if (event.event === "snapshot") {
        eventConnection.streamId = String(data.stream_id ?? "");
        notify({ type: "snapshot", run_id: "", seq: Number(data.seq ?? 0), data });
      } else if (event.event === "change" && typeof data.type === "string") {
        notify({ type: data.type, run_id: String(data.run_id ?? ""), seq: Number(data.seq ?? 0),
          data: { ...(data.data && typeof data.data === "object" ? data.data as Record<string, unknown> : {}), run: data.run } });
      }
    }, armWatchdog);
  } catch (error) {
    if (!active.signal.aborted) eventConnection.error = String(error);
  } finally {
    clearWatchdog();
    if (controller === active) {
      controller = null;
      eventConnection.connected = false;
    }
    if (subscribers.size && reconnect) {
      const delay = Math.min(EVENT_RECONNECT_MAX_MS, EVENT_RECONNECT_MS * 2 ** attempts++);
      timer = window.setTimeout(() => { timer = null; void connect(); }, delay);
    }
  }
}

export function subscribeEvents(subscriber: (event: DashboardEvent) => void): () => void {
  subscribers.add(subscriber);
  void connect();
  return () => {
    subscribers.delete(subscriber);
    if (!subscribers.size) {
      controller?.abort();
      controller = null;
      if (timer !== null) window.clearTimeout(timer);
      timer = null;
      eventConnection.connected = false;
    }
  };
}
