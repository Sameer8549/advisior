import { postFieldActionState } from "./client";

export type FieldActionStatus = "done" | "snoozed" | "dismissed";

const QUEUE_KEY = "advisior-field-action-queue-v1";
const LOCAL_STATES_KEY = "advisior-field-action-states-v1";

export type QueuedFieldActionState = {
  field_id: string;
  action_key: string;
  status: FieldActionStatus;
  snooze_until: string | null;
  created_at: string;
};

type LocalStateMap = Record<string, { status: FieldActionStatus; snooze_until: string | null }>;

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function writeJson(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota errors in restricted webviews.
  }
}

function stateKey(fieldId: string, actionKey: string): string {
  return `${fieldId}::${actionKey}`;
}

export function getLocalActionStates(fieldId: string): Set<string> {
  const map = readJson<LocalStateMap>(LOCAL_STATES_KEY, {});
  const now = Date.now();
  const hidden = new Set<string>();
  for (const [k, v] of Object.entries(map)) {
    if (!k.startsWith(`${fieldId}::`)) continue;
    const actionKey = k.slice(fieldId.length + 2);
    if (v.status === "done" || v.status === "dismissed") {
      hidden.add(actionKey);
    } else if (v.status === "snoozed" && v.snooze_until) {
      const untilMs = Date.parse(v.snooze_until);
      if (!Number.isNaN(untilMs) && untilMs > now) {
        hidden.add(actionKey);
      }
    }
  }
  return hidden;
}

export function recordLocalActionState(
  fieldId: string,
  actionKey: string,
  status: FieldActionStatus,
  snoozeUntil: string | null,
): void {
  const map = readJson<LocalStateMap>(LOCAL_STATES_KEY, {});
  map[stateKey(fieldId, actionKey)] = { status, snooze_until: snoozeUntil };
  writeJson(LOCAL_STATES_KEY, map);
}

export function getActionQueue(): QueuedFieldActionState[] {
  return readJson<QueuedFieldActionState[]>(QUEUE_KEY, []);
}

export async function enqueueAndSyncActionState(
  fieldId: string,
  actionKey: string,
  status: FieldActionStatus,
  options?: { isOnline?: boolean },
): Promise<{ synced: boolean; snoozeUntil: string | null }> {
  const snoozeUntil =
    status === "snoozed" ? new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString() : null;

  // 1. Update optimistic local state immediately (works fully offline).
  recordLocalActionState(fieldId, actionKey, status, snoozeUntil);

  // 2. Append / deduplicate inside persistent offline queue.
  const queue = getActionQueue().filter(
    (item) => !(item.field_id === fieldId && item.action_key === actionKey),
  );
  queue.push({
    field_id: fieldId,
    action_key: actionKey,
    status,
    snooze_until: snoozeUntil,
    created_at: new Date().toISOString(),
  });
  writeJson(QUEUE_KEY, queue);

  // 3. Try immediate server sync only when online and field is server-backed.
  const canSync =
    (options?.isOnline ?? (typeof navigator === "undefined" ? true : navigator.onLine)) &&
    !fieldId.startsWith("local_");
  if (!canSync) {
    return { synced: false, snoozeUntil };
  }
  const flushed = await flushFieldActionQueue();
  return { synced: flushed > 0, snoozeUntil };
}

export async function flushFieldActionQueue(): Promise<number> {
  const queue = getActionQueue();
  if (queue.length === 0) return 0;
  const remaining: QueuedFieldActionState[] = [];
  let synced = 0;

  for (const item of queue) {
    if (item.field_id.startsWith("local_")) {
      remaining.push(item);
      continue;
    }
    try {
      await postFieldActionState(item.field_id, {
        action_key: item.action_key,
        status: item.status,
        snooze_until: item.snooze_until,
      });
      synced += 1;
    } catch {
      remaining.push(item);
    }
  }
  writeJson(QUEUE_KEY, remaining);
  return synced;
}
