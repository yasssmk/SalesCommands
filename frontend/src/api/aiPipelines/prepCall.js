// frontend/src/api/aiPipelines/prepCall.js
/**
 * API mutation and SWR hooks for the Prep Call tactical brief pipeline.
 *
 * Backend: app_modules/ai_pipelines/views/prep_call_view.py
 * Endpoints:
 *   POST /module-ai-pipelines/prep-call/run/
 *   GET  /module-ai-pipelines/prep-call/by-activity/<uuid>/
 *
 * Runs a single LLM call to produce the Game Plan (a plan, or the AI
 * messages of an email / a LinkedIn message). Returns a PrepCallSnapshot.
 *
 * The run is a long run (homogenisation T1): api/_longRun.js
 * runLongOperation — a deterministic key, the operation polled after a 202
 * or a client timeout — and its state shared by hooks/useLongRun.js.
 *
 * Return value (runPrepCall): a long-run result
 *   { status: 'succeeded', data: { run, snapshot } }
 *   { status: 'info', code, data }     → a business rule (GAME_PLAN_INFO_CODES)
 *   { status: 'failed', error, httpStatus }
 *   { status: 'still_running' }        → the polling window is over
 */

import useSWR from "swr";
import { useMemo } from "react";
import { format, parseISO } from "date-fns";
import { useAuth } from "hooks/useAuth";
import { api } from "utils/axiosClient";
import { tenantKey } from "api/_swr";
import { isValidUUID } from "utils/validators";
import { LONG_RUN_STATUS, runLongOperation } from "api/_longRun";

// ==============================|| GAME PLAN — UI CONSTANTS ||============================== //

// Sprint 2 Game Plan — the Game Plan's states (empty state, not available):
// U1 put their icon on a theme token; U3 renders them with the shared
// EmptyState (components/display/EmptyState.jsx:19 — icon in the theme's
// muted token), at U1's rendering: a 48 px icon (theme.iconSizes.display), an
// h5 title, a 400 px description (maxWidth in spacing units).
export const GAME_PLAN_STATE_ICON = {
  SIZE: "display",
  TITLE_VARIANT: "h5",
  MAX_WIDTH: 50,
};

// U2 — THE activity types a Game Plan is generated for (the ONE constant, read
// by ActivityTabs and ActivityPreparationTab): a PLAN for a conversation, an AI
// MESSAGE for an email / a LinkedIn message (backend ai_pipelines/constants.py
// PREP_CALL_PLAN_TYPES / PREP_CALL_MESSAGE_TYPES).
export const GAME_PLAN_MESSAGE_TYPES = ["EMAIL", "LINKEDIN"];
export const GAME_PLAN_ELIGIBLE_TYPES = ["CALL", "MEETING", "DEMO", ...GAME_PLAN_MESSAGE_TYPES];

export const GAME_PLAN_LABELS = {
  PLAN_TITLE: "Game Plan",
  MESSAGE_TITLE: "AI Email generation by Game Plan",
  PLAN_EMPTY_TITLE: "Prepare this conversation",
  MESSAGE_EMPTY_TITLE: "Prepare this message",
  PLAN_EMPTY_BODY:
    "Generate the Game Plan from the validated signals, the deal health and the context of the deal.",
  MESSAGE_EMPTY_BODY:
    "Generate one message per recipient, in their language, from the context of the deal.",
  GENERATE: "Generate",
  GENERATING: "Generating…",
  REGENERATE: "Regenerate",
  REGENERATING: "Regenerating…",
  // T1 — the wait of a generation (a 202, a client timeout): not an error.
  RUNNING: "Generating your Game Plan… this can take up to a minute",
  // T1 — the polling window over, the server still working: an INFO.
  STILL_RUNNING: "Still running: your Game Plan will appear here once it is ready.",
  PLAN_GENERATED: "Game Plan generated",
  MESSAGE_GENERATED: "Messages generated",
  GENERATE_FAILED: "Failed to generate the Game Plan",
  LOAD_FAILED: "Failed to load the Game Plan",
  NOT_AVAILABLE_TITLE: "Not available",
  NOT_AVAILABLE_BODY:
    "A Game Plan is prepared for a call, a meeting, a demo, an email or a LinkedIn message.",
  // can_run_game_plan false (backend services/game_plan_access.py).
  NOT_ALLOWED:
    "Only an admin, a manager or the owner of this activity or of its deal can generate its Game Plan.",
  // Refonte v3, R5 — the Game Plan v3 (mock-up B4 / B5): two blocks, six
  // sections in the meeting's order, each one collapsing from its header.
  BLOCK_BEFORE: "Before the meeting",
  BLOCK_MEETING: "In the meeting",
  SECTION_CONTEXT: "Context",
  SECTION_OBJECTIVE: "Objective",
  SECTION_EXPECTATIONS: "Expectations",
  SECTION_OPENING: "Opening",
  SECTION_DISCOVERY: "Discovery",
  SECTION_ARGUMENTS: "Arguments",
  // ① the context's three lines.
  DEAL_STAKE: "Deal stake",
  STEP_STAKE: "Step stake",
  TO_VALIDATE: "To validate",
  // ② the objective: what to bring back (each with its kind), the close.
  BRING_BACK: "Bring back",
  BRING_BACK_KIND: { INFO: "Info", AGREEMENT: "Agreement" },
  CLOSE: "Close",
  CLOSE_ACTION: { CONFIRM: "Confirm", SCHEDULE: "Schedule" },
  // ④ the opening's four steps, in order.
  OPENING_STEPS: [
    ["purpose", "Purpose"],
    ["context", "Context"],
    ["time", "Time"],
    ["hook", "Hook"],
  ],
  // ⑥ the arguments (unchanged since U3).
  ANGLE: "ANGLE",
  WHY: "why",
  PRODUCT_PITCH: "Product pitch",
  ALL: "All",
  ADVANTAGE: "Advantage",
  FEATURE: "What makes it possible",
  // The campaign diagnostic (a campaign activity only).
  CAMPAIGN_DIAGNOSTIC: "Sequence reading",
  NEXT_MOVE: "Next move",
  // The band's meta (U3, PO decision 3).
  GENERATED_ON: (date) => `Generated ${date}`,
  // R5 — a Game Plan v2 (schema_version 2): its view is retired, an INFO.
  OLDER_FORMAT: "This Game Plan uses an older format: regenerate it.",
};

// The plans A / B / C of the objective (StatusPill roles).
export const GAME_PLAN_PLAN_ROLES = { A: "primary", B: "secondary", C: "secondary" };
// R5 — the kind of a « bring back » item, the action of a close line (StatusPill roles).
export const GAME_PLAN_BRING_BACK_ROLES = { INFO: "info", AGREEMENT: "success" };
export const GAME_PLAN_CLOSE_ROLES = { CONFIRM: "success", SCHEDULE: "primary" };

// The Game Plan v3's schema version (refonte v3) — mirrors the backend's
// ai_pipelines/constants.py PREP_CALL_SCHEMA_V3.
export const GAME_PLAN_SCHEMA_V3 = 3;

/**
 * A Game Plan snapshot of schema v2 (G10): since R5 an INFO « older format:
 * regenerate it » (its view is retired); otherwise the v1 brief rendering.
 */
export function isGamePlanV2Plan(snapshot) {
  return snapshot?.schema_version === 2 && snapshot?.output_kind === "PLAN";
}

/**
 * A Game Plan snapshot of schema v3 (refonte v3): GamePlanView (R5) — never
 * the v1 view (it would crash on its context, an object).
 */
export function isGamePlanV3Plan(snapshot) {
  return snapshot?.schema_version === GAME_PLAN_SCHEMA_V3 && snapshot?.output_kind === "PLAN";
}

// The characters a name is made of: a label is replaced as a WHOLE word
// (« P1 Marc » never inside « P1 Marcel » nor « XP1 Marc »).
const NAME_CHAR = "[\\p{L}\\p{N}_]";

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Refonte v3, R5 — THE one place a Game Plan's homonym labels become their
 * names on screen (PO: « P1 Marc » -> « Marc (IT) », P1 / P2 stay internal).
 * The table is the snapshot's display_names, computed by the prompt's roster
 * at generation (backend LLMPeopleRoster.display_names): every string of the
 * brief, at any depth, has each label replaced — the longest first, as a
 * whole word. A new object: the stored brief is never changed.
 * @param {*} brief - the snapshot's brief.
 * @param {Object<string, string>} [displayNames] - label -> display name.
 * @returns {*} the brief to show (the same object without a table).
 */
export function gamePlanDisplayBrief(brief, displayNames) {
  const labels = Object.keys(displayNames || {}).sort((a, b) => b.length - a.length);
  if (labels.length === 0) return brief;
  const pattern = new RegExp(
    `(?<!${NAME_CHAR})(?:${labels.map(escapeRegExp).join("|")})(?!${NAME_CHAR})`,
    "gu",
  );
  const show = (value) => {
    if (typeof value === "string") return value.replace(pattern, (label) => displayNames[label]);
    if (Array.isArray(value)) return value.map(show);
    if (value && typeof value === "object") {
      return Object.fromEntries(Object.entries(value).map(([key, v]) => [key, show(v)]));
    }
    return value;
  };
  return show(brief);
}

/**
 * The band's meta: when the Game Plan was generated (U3, PO decision 3).
 * @param {string} [createdAt] - the snapshot's created_at (ISO).
 * @returns {string|null}
 */
export function gamePlanGeneratedMeta(createdAt) {
  return createdAt
    ? GAME_PLAN_LABELS.GENERATED_ON(format(parseISO(createdAt), LAST_GAME_PLAN_DATE_FORMAT))
    : null;
}

// The INFO codes of the run endpoint — business rules answered 200, never red
// (backend ai_pipelines/constants.py PREP_CALL_*_CODE; G3 / G9 / G11).
export const GAME_PLAN_INFO_CODES = {
  TYPE_NOT_ELIGIBLE: "PREP_CALL_TYPE_NOT_ELIGIBLE",
  ACTIVITY_CLOSED: "PREP_CALL_ACTIVITY_CLOSED",
  NO_CAMPAIGN_NO_DC: "PREP_CALL_NO_CAMPAIGN_NO_DC",
  NOTHING_NEW: "PREP_CALL_NOTHING_NEW",
  NO_RECIPIENT: "PREP_CALL_NO_RECIPIENT",
};

// The date of the last Game Plan in the « nothing new » INFO (the deal
// health's own format, dealHealth.js).
const LAST_GAME_PLAN_DATE_FORMAT = "MMM d, yyyy";

// The texts of the INFO codes (backend core/error_messages.py
// AIPipelineErrorMessages.PREP_CALL_*).
const GAME_PLAN_INFO_LABELS = {
  [GAME_PLAN_INFO_CODES.TYPE_NOT_ELIGIBLE]: () =>
    "No Game Plan for this type of activity: it is prepared for a call, a meeting, a demo, an email or a LinkedIn message.",
  [GAME_PLAN_INFO_CODES.ACTIVITY_CLOSED]: () =>
    "This activity is over: its Game Plan stays readable, no new one is generated.",
  [GAME_PLAN_INFO_CODES.NO_CAMPAIGN_NO_DC]: () =>
    "No Game Plan for an activity outside a campaign and a decision cycle: link it to one first.",
  [GAME_PLAN_INFO_CODES.NOTHING_NEW]: (data) =>
    `Nothing new since the last Game Plan (${
      data?.last_generated_at
        ? format(parseISO(data.last_generated_at), LAST_GAME_PLAN_DATE_FORMAT)
        : "—"
    }).`,
  [GAME_PLAN_INFO_CODES.NO_RECIPIENT]: () =>
    "No recipient for this message: add a contact to the activity first.",
};

/** True for an AI message (an email / a LinkedIn message), false for a plan. */
export function isGamePlanMessage(activityType) {
  return GAME_PLAN_MESSAGE_TYPES.includes(activityType);
}

/** The section's title for an activity type. */
export function gamePlanTitle(activityType) {
  return isGamePlanMessage(activityType) ? GAME_PLAN_LABELS.MESSAGE_TITLE : GAME_PLAN_LABELS.PLAN_TITLE;
}

/**
 * The text of an INFO code (a business rule, never red).
 * @param {string} code - GAME_PLAN_INFO_CODES value.
 * @param {Object} [data] - the INFO body's data ({ last_generated_at }).
 * @returns {string|null}
 */
export function gamePlanInfoMessage(code, data) {
  const label = GAME_PLAN_INFO_LABELS[code];
  return label ? label(data) : null;
}

/**
 * Why a Game Plan cannot be generated on this activity (an INFO text), or
 * null when it can: read only once over (isLocked), the business rule the
 * server reports (game_plan_blocked_reason), the missing right
 * (can_run_game_plan).
 */
export function gamePlanBlockedMessage(activity, isLocked) {
  if (activity?.game_plan_blocked_reason) {
    return gamePlanInfoMessage(activity.game_plan_blocked_reason);
  }
  if (isLocked) return gamePlanInfoMessage(GAME_PLAN_INFO_CODES.ACTIVITY_CLOSED);
  if (!activity?.can_run_game_plan) return GAME_PLAN_LABELS.NOT_ALLOWED;
  return null;
}

// ==============================|| ENDPOINTS ||============================== //

const endpoints = {
  prepCallRun: "/module-ai-pipelines/prep-call/run/",
  prepCallByActivity: (activityId) =>
    `/module-ai-pipelines/prep-call/by-activity/${activityId}/`,
};

// ==============================|| MUTATION ||============================== //

/**
 * The run key of an activity's Game Plan (hooks/useLongRun.js).
 * @param {string} activityId
 * @returns {string|null}
 */
export function gamePlanRunKey(activityId) {
  return activityId ? `game-plan:${activityId}` : null;
}

/**
 * The stable form of the languages chosen for an AI message (G11), part of
 * the key: sorted by recipient, so the same choice gives the same key.
 */
function languageOverridesKey(languageOverrides) {
  return JSON.stringify(
    [...languageOverrides]
      .map(({ ref, language }) => [ref, language])
      .sort(([a], [b]) => String(a).localeCompare(String(b))),
  );
}

/**
 * Generate the Game Plan of an activity — a long run (api/_longRun.js).
 *
 * POST /module-ai-pipelines/prep-call/run/ (bulk profile). The key is
 * deterministic (homogenisation T1): the activity, the id of its last Game
 * Plan and the languages chosen (if any) — a double click, a re-click during
 * the run are ONE generation; a new Game Plan written changes the key, so
 * the next generation is a new one. After a 202 or a client timeout the
 * operation is polled; the snapshot caches are revalidated on every outcome.
 *
 * No contact is sent (sprint 2 Game Plan, S2 / U2): the people come from the
 * activity itself, server side.
 *
 * @param {string} activityId - UUID of the Activity.
 * @param {Object} [opts]
 * @param {string|null} [opts.previousSnapshotId] - the last Game Plan's id.
 * @param {Array<{ref: string, language: string}>} [opts.languageOverrides]
 * @returns {Promise<Object>} a long-run result (module docstring).
 */
export async function runPrepCall(activityId, { previousSnapshotId = null, languageOverrides = null } = {}) {
  if (!activityId || !isValidUUID(activityId)) {
    return { status: LONG_RUN_STATUS.FAILED, error: "Invalid activity ID format", httpStatus: 0 };
  }

  const body = { activity_id: activityId };
  const keyParts = [activityId, previousSnapshotId ?? ""];
  if (languageOverrides?.length) {
    body.language_overrides = languageOverrides;
    keyParts.push(languageOverridesKey(languageOverrides));
  }

  return runLongOperation({
    url: endpoints.prepCallRun,
    body,
    keyParts,
    infoCodes: Object.values(GAME_PLAN_INFO_CODES),
    revalidate: [endpoints.prepCallByActivity(activityId)],
  });
}

// ==============================|| SWR HOOKS ||============================== //

/**
 * GET latest prep-call snapshot for an activity.
 *
 * GET /module-ai-pipelines/prep-call/by-activity/{activityId}/
 *
 * Backend returns { success: true, data: <snapshot|null> }.
 * When no snapshot exists, data is null — this is NOT an error.
 *
 * @param {string} activityId - UUID of the Activity.
 * @returns {Object} { snapshot, snapshotLoading, snapshotError, mutateSnapshot }
 */
export function useGetPrepCallSnapshot(activityId) {
  const { tenantId } = useAuth();

  const swrKey = useMemo(() => {
    if (!activityId || !isValidUUID(activityId)) return null;
    return tenantKey(endpoints.prepCallByActivity(activityId), tenantId);
  }, [activityId, tenantId]);

  const { data, isLoading, error, mutate } = useSWR(swrKey, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
    shouldRetryOnError: true,
  });

  return useMemo(
    () => ({
      snapshot: data?.data ?? null,
      snapshotLoading: isLoading,
      snapshotError: error,
      mutateSnapshot: mutate,
    }),
    [data, isLoading, error, mutate],
  );
}
