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
 * Return value:
 *   { success: true, data: { run, snapshot } }   → pipeline succeeded
 *   { success: true, code, data }                → an INFO (a business rule:
 *                                                  GAME_PLAN_INFO_CODES), nothing run
 *   { success: false, error, status, response }   → generic error
 */

import useSWR from "swr";
import { useMemo } from "react";
import { format, parseISO } from "date-fns";
import { useAuth } from "hooks/useAuth";
import { api } from "utils/axiosClient";
import { tenantKey, revalidateMultiple } from "api/_swr";
import { isValidUUID } from "utils/validators";

// ==============================|| GAME PLAN — UI CONSTANTS ||============================== //

// Sprint 2 Game Plan, U1 — the colour ROLE of the Game Plan's muted state icons
// (empty state, not available): a theme role read by sx, never a hard-coded
// colour (the pattern of utils/activityTypes.js ACTIVITY_TYPE_ICON_COLOR).
export const GAME_PLAN_STATE_ICON_COLOR = "text.secondary";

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
};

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
 * Run prep-call brief pipeline on an activity.
 *
 * Triggers POST /module-ai-pipelines/prep-call/run/ with bulk profile
 * (60s timeout). The backend performs a single LLM call and persists a
 * PrepCallSnapshot atomically.
 *
 * On any outcome (success or error), snapshot caches are revalidated so
 * that a server-side snapshot created before a client timeout is picked up.
 *
 * No contact is sent (sprint 2 Game Plan, S2 / U2): the people come from the
 * activity itself, server side.
 *
 * @param {string} activityId - UUID of the Activity.
 * @returns {Promise<Object>} { success, data } | { success, code, data } | { success, error, status, response }
 */
export async function runPrepCall(activityId) {
  if (!activityId || !isValidUUID(activityId)) {
    return {
      success: false,
      error: "Invalid activity ID format",
      status: 0,
    };
  }

  const snapshotPrefix = `/module-ai-pipelines/prep-call/by-activity/${activityId}/`;

  let result;
  try {
    result = await api.post(
      endpoints.prepCallRun,
      { activity_id: activityId },
      { profile: "bulk" },
    );
  } finally {
    revalidateMultiple([snapshotPrefix]);
  }

  if (result.success) {
    const body = result.data || {};
    // U2 — an INFO (a business rule, 200): its code, never a « generated ».
    if (Object.values(GAME_PLAN_INFO_CODES).includes(body.code)) {
      return { success: true, code: body.code, data: body.data || null };
    }
    const data = result.data?.data || result.data;
    return { success: true, data };
  }

  return {
    success: false,
    error: result.error,
    status: result.status || 0,
    response: result.response || null,
  };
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
