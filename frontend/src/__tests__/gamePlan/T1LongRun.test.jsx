// frontend/src/__tests__/gamePlan/T1LongRun.test.jsx
//
// Homogénéisation T1 — the Game Plan on the common long-run mechanism
// (api/_longRun.js runLongOperation + hooks/useLongRun.js):
//
//   * a 202 (the same generation already running) is a WAIT, not « Game Plan
//     generated »: the operation is polled (/core/operations/{key}/status/);
//   * after a client timeout the operation is polled too: the plan appears
//     without a reload;
//   * a DETERMINISTIC Idempotency-Key (the activity, the last snapshot): one
//     generation for a re-click — the run outlives the tab (leave, come back:
//     still running, the button still disabled, no second POST);
//   * a genuine failure is red IN the rendered component; the wait is not
//     an error (an indicator + « Generating your Game Plan… »); the polling
//     window exhausted -> a blue INFO « still running, it will appear here ».
//
// Before T1 (ActivityPreparationTab.jsx handleGenerate + prepCall.js
// runPrepCall): a 202 resolved as a success (« Game Plan generated »), a
// timeout was a red error with nothing polled, the axios client injected a
// random key per POST, the running state was the component's useState (lost
// with the tab), and a Regenerate failure showed nothing red in the tab (the
// error snackbar only).
//
// Real path: ActivityPreparationTab rendered (Testing Library); the API
// mocked at its edge (the axios client: POST and the operation status GET);
// SWR's cache simulated by a store the revalidations refresh from the
// « server »; the snackbars spied.

import { createHash } from "node:crypto";
import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import { render, renderHook, screen, cleanup, fireEvent, waitFor, act } from "@testing-library/react";
import { useSyncExternalStore } from "react";

import AphoriqTheme from "../_utils/aphoriqTheme";

// --- the « server » and SWR's cache ------------------------------------------
const server = { snapshot: null };
const cache = { snapshot: null, listeners: new Set() };
function refreshCache() {
  cache.snapshot = server.snapshot;
  cache.listeners.forEach((l) => l());
}

vi.mock("hooks/useAuth", () => ({ useAuth: () => ({ tenantId: "t1" }) }));
vi.mock("utils/axiosClient", () => ({ api: { post: vi.fn(), get: vi.fn() } }));
vi.mock("api/_swr", () => ({
  tenantKey: (k) => k,
  revalidateMultiple: vi.fn(() => refreshCache()),
}));
vi.mock("swr", () => ({
  default: function useSWRMock() {
    const snapshot = useSyncExternalStore(
      (l) => { cache.listeners.add(l); return () => cache.listeners.delete(l); },
      () => cache.snapshot,
    );
    return { data: { data: snapshot }, isLoading: false, error: null, mutate: vi.fn(refreshCache) };
  },
}));
vi.mock("utils/displayError", () => ({
  displaySuccessSnackbar: vi.fn(),
  displayErrorSnackbar: vi.fn(),
  displayInfoSnackbar: vi.fn(),
  displayWarningSnackbar: vi.fn(),
}));

import { api } from "utils/axiosClient";
import { displayErrorSnackbar, displayInfoSnackbar, displaySuccessSnackbar } from "utils/displayError";
import ActivityPreparationTab from "sections/activities/workspace/ActivityPreparationTab";
import useLongRun from "hooks/useLongRun";

const RUN_URL = "/module-ai-pipelines/prep-call/run/";
const GENERATING = /Generating your Game Plan… this can take up to a minute/;
const LONG = 15 * 60 * 1000; // beyond any polling window

let seq = 0;
function newId() {
  seq += 1;
  return `11111111-1111-4111-8111-${String(seq).padStart(12, "0")}`;
}

function activity(id) {
  return { id, activity_type: "MEETING", status: "PLANNED", can_run_game_plan: true, game_plan_blocked_reason: null };
}

const PLAN_V1 = (text) => ({ id: `snap-${text}`, brief: { context: text }, created_at: "2026-12-01T10:00:00Z" });

function renderTab(id) {
  return render(
    <AphoriqTheme>
      <ActivityPreparationTab activity={activity(id)} />
    </AphoriqTheme>,
  );
}

const runButton = () => screen.getByRole("button", { name: /generat/i });
const sha = (text) => createHash("sha256").update(text).digest("hex");

// The operation status endpoint: a queue of answers per key; « running » once empty.
const ops = new Map();
function opAnswers(key, ...answers) { ops.set(key, answers); }
function statusGet(url) {
  const key = url.match(/\/core\/operations\/([^/]+)\/status\//)?.[1];
  const queue = ops.get(key) || [];
  const next = queue.length > 1 ? queue.shift() : queue[0];
  if (typeof next === "function") return Promise.resolve(next());
  return Promise.resolve(next || { success: true, data: { status: "running" } });
}
const succeeded = (body, httpStatus = 201) => ({ success: true, data: { status: "succeeded", result: { http_status: httpStatus, data: body } } });
const pending = () => new Promise(() => {});
const keyOf = (call) => call?.[2]?.headers?.["Idempotency-Key"];

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.clearAllMocks();
  server.snapshot = null;
  cache.snapshot = null;
  ops.clear();
  api.get.mockImplementation(statusGet);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const wait = (ms) => act(() => vi.advanceTimersByTimeAsync(ms));

// =============================================================================
// 1. A 202 IS A WAIT — never « Game Plan generated »
// =============================================================================

describe("T1 — a 202 (the same generation already running)", () => {
  it("shows the wait, polls the operation, then the plan", async () => {
    const id = newId();
    api.post.mockResolvedValue({ success: true, data: { __is202: true, status: "running", poll_url: "/x/" } });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    await wait(50);

    // Before T1: « Game Plan generated » on the 202 itself.
    expect(displaySuccessSnackbar).not.toHaveBeenCalled();
    expect(screen.getByText(GENERATING)).toBeInTheDocument();

    // The server finishes: the operation answers its 201.
    const key = keyOf(api.post.mock.calls[0]);
    opAnswers(key, () => { server.snapshot = PLAN_V1("Plan after the 202."); return succeeded({ success: true, data: { run: {}, snapshot: {} } }); });
    await wait(LONG);

    await waitFor(() => expect(screen.getByText("Plan after the 202.")).toBeInTheDocument());
    expect(displaySuccessSnackbar).toHaveBeenCalledWith("Game Plan generated");
    expect(screen.queryByText(GENERATING)).not.toBeInTheDocument();
  });
});

// =============================================================================
// 2. A CLIENT TIMEOUT — polled, the plan appears without a reload
// =============================================================================

describe("T1 — after a client timeout", () => {
  it("the wait (not an error), then the plan appears without a reload", async () => {
    const id = newId();
    api.post.mockResolvedValue({ success: false, isTimeout: true, status: 0, error: "Request timeout" });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    await wait(50);

    // Before T1: the timeout was a red error, nothing polled.
    expect(displayErrorSnackbar).not.toHaveBeenCalled();
    expect(document.querySelector(".MuiAlert-standardError")).toBeNull();
    expect(screen.getByText(GENERATING)).toBeInTheDocument();

    const key = keyOf(api.post.mock.calls[0]);
    expect(key).toBeTruthy();
    opAnswers(key, () => { server.snapshot = PLAN_V1("Plan after the timeout."); return succeeded({ success: true, data: { run: {}, snapshot: {} } }); });
    await wait(LONG);

    await waitFor(() => expect(screen.getByText("Plan after the timeout.")).toBeInTheDocument());
    expect(displaySuccessSnackbar).toHaveBeenCalledWith("Game Plan generated");
    expect(displayErrorSnackbar).not.toHaveBeenCalled();
  });

  it("the polling window exhausted: a blue INFO « still running, it will appear here »", async () => {
    const id = newId();
    api.post.mockResolvedValue({ success: false, isTimeout: true, status: 0, error: "Request timeout" });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    await wait(LONG);

    const notice = await screen.findByText(/still running.*will appear here/i);
    expect(notice).toBeInTheDocument();
    expect(document.querySelector(".MuiAlert-standardError")).toBeNull();
    expect(displayErrorSnackbar).not.toHaveBeenCalled();
    expect(runButton()).toBeEnabled();
  });
});

// =============================================================================
// 3. ONE GENERATION — a deterministic key, the run outlives the tab
// =============================================================================

describe("T1 — one generation, whatever the clicks", () => {
  it("a re-click after leaving the tab and coming back sends no second POST", async () => {
    const id = newId();
    api.post.mockImplementation(pending);
    const first = renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    first.unmount();

    renderTab(id);
    fireEvent.click(runButton());
    await wait(100);

    expect(api.post).toHaveBeenCalledTimes(1);
  });

  it("two triggers in the same tick start ONE run (hooks/useLongRun.js)", async () => {
    const { result } = renderHook(() => useLongRun(`game-plan:${newId()}`));
    const operation = vi.fn(() => new Promise((resolve) => setTimeout(() => resolve({ status: "succeeded" }), 10)));

    await act(async () => {
      await Promise.all([result.current.start(operation), result.current.start(operation)]);
    });

    expect(operation).toHaveBeenCalledTimes(1);
  });

  it("the key is deterministic: the activity and the last snapshot", async () => {
    const id = newId();
    server.snapshot = PLAN_V1("Existing plan.");
    refreshCache();
    api.post.mockResolvedValue({ success: false, status: 400, error: "Bad request" });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(runButton()).toBeEnabled());
    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(2));

    const [a, b] = api.post.mock.calls;
    expect(a[0]).toBe(RUN_URL);
    expect(keyOf(a)).toBe(sha(`${id}::snap-Existing plan.`));
    expect(keyOf(b)).toBe(keyOf(a));
  });
});

// =============================================================================
// 4. RED FOR A GENUINE FAILURE ONLY — in the rendered component
// =============================================================================

describe("T1 — a genuine failure", () => {
  it("a Regenerate the server failed (502) is red in the tab", async () => {
    const id = newId();
    server.snapshot = PLAN_V1("Existing plan.");
    refreshCache();
    api.post.mockResolvedValue({ success: false, status: 502, error: "Bad gateway" });
    renderTab(id);

    fireEvent.click(screen.getByRole("button", { name: /regenerate/i }));

    await waitFor(() => expect(document.querySelector(".MuiAlert-standardError")).not.toBeNull());
    expect(screen.getByText("Existing plan.")).toBeInTheDocument();
    expect(displayInfoSnackbar).not.toHaveBeenCalled();
  });

  it("a failure found by the polling (after a timeout) is red in the tab", async () => {
    const id = newId();
    api.post.mockResolvedValue({ success: false, isTimeout: true, status: 0, error: "Request timeout" });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    opAnswers(keyOf(api.post.mock.calls[0]), { success: true, data: { status: "failed", error: "hard crash" } });
    await wait(LONG);

    await waitFor(() => expect(document.querySelector(".MuiAlert-standardError")).not.toBeNull());
    expect(screen.queryByText(GENERATING)).not.toBeInTheDocument();
  });
});

describe("T1 — the answer replayed by the polling", () => {
  it("a 502 replayed by the operation status is a failure, red", async () => {
    const id = newId();
    api.post.mockResolvedValue({ success: true, data: { __is202: true, status: "running" } });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    opAnswers(keyOf(api.post.mock.calls[0]), succeeded({ success: false, error: "provider_error" }, 502));
    await wait(LONG);

    await waitFor(() => expect(document.querySelector(".MuiAlert-standardError")).not.toBeNull());
    expect(displaySuccessSnackbar).not.toHaveBeenCalled();
  });

  it("an INFO replayed by the operation status stays an INFO", async () => {
    const id = newId();
    api.post.mockResolvedValue({ success: true, data: { __is202: true, status: "running" } });
    renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    opAnswers(keyOf(api.post.mock.calls[0]),
      succeeded({ success: true, code: "PREP_CALL_NOTHING_NEW", data: { last_generated_at: "2026-11-20T10:00:00Z" } }, 200));
    await wait(LONG);

    await waitFor(() => expect(displayInfoSnackbar).toHaveBeenCalledWith("Nothing new since the last Game Plan (Nov 20, 2026)."));
    expect(displaySuccessSnackbar).not.toHaveBeenCalled();
    expect(document.querySelector(".MuiAlert-standardError")).toBeNull();
  });
});

// =============================================================================
// 5. THE INDICATOR OUTLIVES THE TAB
// =============================================================================

describe("T1 — leaving the tab during the wait", () => {
  it("the indicator is still there when the tab is reopened, the button disabled", async () => {
    const id = newId();
    api.post.mockImplementation(pending);
    const first = renderTab(id);

    fireEvent.click(runButton());
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1));
    first.unmount();

    renderTab(id);

    // Before T1: the running state was the component's (lost with the tab).
    expect(runButton()).toBeDisabled();
    expect(screen.getByText(GENERATING)).toBeInTheDocument();
  });
});
