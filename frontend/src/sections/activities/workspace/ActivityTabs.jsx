"use client";

import { GAME_PLAN_ELIGIBLE_TYPES } from "api/aiPipelines/prepCall";

// ==============================|| ELIGIBILITY ||============================== //

// THE eligible types of the Game Plan section (U2: the one constant —
// api/aiPipelines/prepCall.js — EMAIL / LINKEDIN included).
const PREP_ELIGIBLE_TYPES = new Set(GAME_PLAN_ELIGIBLE_TYPES);

// ==============================|| TAB CONFIGURATION ||============================== //

export const ACTIVITY_TABS = [
  { id: "overview", label: "Overview" },
  { id: "preparation", label: "Preparation", eligibleTypes: PREP_ELIGIBLE_TYPES },
  { id: "notes", label: "Notes" },
  { id: "signals", label: "Signals" },
  // The Next Steps tab is ALWAYS visible: in a campaign context (no
  // decision_cycle) the rep can still create a next step manually. The
  // DC-only rule applies to the AI suggestions block inside the tab
  // (see ActivityNextStepsTab), not to the tab itself.
  { id: "next-steps", label: "Next Steps" },
];

export const DEFAULT_TAB = "overview";

export function getVisibleTabs(activityType) {
  return ACTIVITY_TABS.filter(
    (tab) => !tab.eligibleTypes || tab.eligibleTypes.has(activityType),
  );
}
