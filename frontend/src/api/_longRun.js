// frontend/src/api/_longRun.js
/**
 * THE long run of the app (homogenisation T1): a POST whose server work can
 * outlast the client's bulk timeout (an AI pipeline: one or more LLM calls,
 * up to minutes). One mechanism for every long run — the Game Plan first; the
 * deal health and the activity extraction move onto it with T2 / T3, as is.
 *
 *   1. a DETERMINISTIC Idempotency-Key, sha256 of the run's stable inputs
 *      (keyParts — rule R4 of backend core/timeout_conventions.py): a double
 *      click, a second tab, a re-click after a timeout are ONE operation
 *      server side; a legitimate new run (new inputs) has a new key;
 *   2. the POST (bulk profile);
 *   3. on a 202 (the same operation already running) or a client timeout:
 *      the operation is polled (utils/pollOperationStatus.js, the existing
 *      poller, on /core/operations/{key}/status/) for LONG_RUN_POLL_CONFIG;
 *   4. ONE result: { status, data, code, error, httpStatus } — status one of
 *      LONG_RUN_STATUS:
 *        succeeded     — the run answered 2xx (data: its body's data);
 *        info          — a business rule answered 200 + an INFO code
 *                        (`infoCodes`): never an error;
 *        failed        — a genuine failure (4xx / 5xx, the operation failed);
 *        still_running — the polling window is over, the server still works:
 *                        an INFO, never an error.
 *
 * The callers' caches are revalidated on every outcome (`revalidate`).
 */

import { api } from "utils/axiosClient";
import { revalidateMultiple } from "api/_swr";
import { pollOperationStatus } from "utils/pollOperationStatus";

// ==============================|| CONSTANTS ||============================== //

export const LONG_RUN_STATUS = {
  SUCCEEDED: "succeeded",
  INFO: "info",
  FAILED: "failed",
  STILL_RUNNING: "still_running",
};

// The polling window after a 202 / a client timeout — sized on the server's
// worst case: a Game Plan / a deal health call times out at 150 s
// (DEAL_HEALTH_TIMEOUT_S) and is retried once on a parse failure (2 x 150 s =
// 300 s). Delays 2 s, 4 s, then 5 s: 2 + 4 + 64 x 5 = 326 s. Within the
// operation's Redis life (IDEMPOTENCY_REDIS_TTL_SECONDS, 10 min). Mirrored by
// backend core/timeout_conventions.py FRONTEND_POLL_LONG_RUN (held by
// tests/core/test_timeout_conventions_mirror.py).
export const LONG_RUN_POLL_CONFIG = {
  maxAttempts: 66,
  baseDelay: 2000,
  maxDelay: 5000,
  exponentialFactor: 2,
};

// ==============================|| THE KEY ||============================== //

/**
 * A deterministic Idempotency-Key: sha256 of the parts joined by « :: »
 * (rule R4). Two parts give exactly the former activityExtraction.js key
 * (sha256(activityId::curatedTranscript)) and the deal health's
 * (sha256(cycleId::latestSnapshotId)).
 *
 * @param {...string} parts - the run's stable inputs.
 * @returns {Promise<string>} 64-char hex SHA-256 string.
 */
export async function computeIdempotencyKey(...parts) {
  const data = new TextEncoder().encode(parts.join("::"));
  const hashBuffer = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(hashBuffer))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

// ==============================|| THE RESULT ||============================== //

/** An answer of the run (live, or replayed by the operation status). */
function fromAnswer(httpStatus, body, infoCodes) {
  const ok = httpStatus >= 200 && httpStatus < 300 && body?.success !== false;
  if (!ok) {
    return {
      status: LONG_RUN_STATUS.FAILED,
      error: body?.error || null,
      code: body?.code || null,
      httpStatus,
      data: body?.data ?? null,
    };
  }
  if (body?.code && infoCodes.includes(body.code)) {
    return { status: LONG_RUN_STATUS.INFO, code: body.code, data: body.data ?? null };
  }
  return { status: LONG_RUN_STATUS.SUCCEEDED, data: body?.data ?? body ?? null };
}

/**
 * The poller's outcome as a long-run result (the generalisation of
 * activityExtraction.js mapPollResult).
 *
 * not_found — the operation is unknown to the store (no Redis in dev, or
 * expired): the run may still be writing its result — an INFO, not an error.
 *
 * @param {Object|null} pollResult - from pollOperationStatus.
 * @param {string[]} infoCodes
 * @returns {Object} a long-run result.
 */
export function mapLongRunPoll(pollResult, infoCodes = []) {
  switch (pollResult?.status) {
    case "succeeded": {
      const cached = pollResult.result || {};
      return fromAnswer(cached.http_status ?? 200, cached.data ?? cached, infoCodes);
    }
    case "failed":
      return {
        status: LONG_RUN_STATUS.FAILED,
        error: String(pollResult.error?.message || pollResult.error || "") || null,
      };
    case "still_running":
    case "not_found":
      return { status: LONG_RUN_STATUS.STILL_RUNNING };
    default:
      return { status: LONG_RUN_STATUS.FAILED, error: null };
  }
}

// ==============================|| THE RUN ||============================== //

/**
 * Run one long operation.
 *
 * @param {Object} params
 * @param {string} params.url - the POST endpoint.
 * @param {Object} params.body - the POST body.
 * @param {string[]} params.keyParts - the run's stable inputs (the key).
 * @param {string[]} [params.infoCodes] - the INFO codes of its business rules.
 * @param {string[]} [params.revalidate] - SWR prefixes revalidated at the end.
 * @param {Function} [params.onProgress] - polling progress (attempt, max).
 * @returns {Promise<Object>} a long-run result (module docstring).
 */
export async function runLongOperation({
  url, body, keyParts, infoCodes = [], revalidate = [], onProgress = null,
}) {
  const requestConfig = { profile: "bulk" };
  let key = null;
  try {
    key = await computeIdempotencyKey(...keyParts);
    requestConfig.headers = { "Idempotency-Key": key };
  } catch {
    // crypto.subtle unavailable: the client's auto-injected random key
    // (utils/axiosClient.js) — no dedup, the run still goes on.
  }

  try {
    const result = await api.post(url, body, requestConfig);

    // The same operation already running (202), or the client gave up
    // waiting (timeout): the server keeps working — poll it.
    if (result?.data?.__is202 || result?.isTimeout) {
      const pollKey = key || result.data?.__idempotency_key || result.idempotencyKey;
      const polled = await pollOperationStatus(pollKey, { ...LONG_RUN_POLL_CONFIG, onProgress });
      return mapLongRunPoll(polled, infoCodes);
    }

    if (result?.success) return fromAnswer(200, result.data, infoCodes);

    return {
      status: LONG_RUN_STATUS.FAILED,
      error: result?.error || null,
      code: result?.data?.code || null,
      httpStatus: result?.status || 0,
      data: result?.data ?? null,
    };
  } finally {
    if (revalidate.length) revalidateMultiple(revalidate);
  }
}
