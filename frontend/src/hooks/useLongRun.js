// frontend/src/hooks/useLongRun.js
//
// Homogenisation T1 — THE run state of a long operation (api/_longRun.js),
// shared by every component of the page: the hooks/useDealHealthRunner.js
// pattern (a module registry read through useSyncExternalStore), keyed by the
// caller's run key (e.g. « game-plan:<activityId> »).
//
//   * one run per key at a time: start() while running is ignored (a double
//     click, a second trigger) — and the server dedups too (the key of
//     runLongOperation is deterministic);
//   * the state lives in the module, not in the component: leaving the tab
//     and coming back shows the run still going, its trigger still disabled;
//   * the last outcome (failed / still_running) stays readable until the next
//     run, so a reopened tab shows it too.
// The state is local to the browser tab (lost on reload); across tabs and
// users, the server's idempotency guards.

import { useCallback, useSyncExternalStore } from "react";

import { LONG_RUN_STATUS } from "api/_longRun";

// ==============================|| SHARED RUN STATE ||============================== //

const IDLE = Object.freeze({ running: false, outcome: null });
const runs = new Map();
const listeners = new Set();

function read(key) {
  return runs.get(key) || IDLE;
}

function write(key, state) {
  runs.set(key, Object.freeze(state));
  listeners.forEach((listener) => listener());
}

function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

// ==============================|| HOOK ||============================== //

/**
 * @param {string|null} key - the run's key (null: no run possible).
 * @returns {{ running: boolean, outcome: Object|null, start: Function }}
 *   start(operation, onResult): runs `operation()` (a Promise of a long-run
 *   result) unless one is already running for the key; `onResult(result)` is
 *   called when it ends — even if the component is gone (snackbars, caches).
 */
export default function useLongRun(key) {
  const state = useSyncExternalStore(subscribe, () => read(key), () => IDLE);

  const start = useCallback(
    async (operation, onResult) => {
      if (!key || read(key).running) return null;
      write(key, { running: true, outcome: null });
      let result = null;
      try {
        result = await operation();
      } catch (err) {
        result = { status: LONG_RUN_STATUS.FAILED, error: err?.message || null };
      }
      write(key, { running: false, outcome: result });
      if (onResult) onResult(result);
      return result;
    },
    [key],
  );

  return { running: state.running, outcome: state.outcome, start };
}
