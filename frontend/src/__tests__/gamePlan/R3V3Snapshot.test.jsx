// frontend/src/__tests__/gamePlan/R3V3Snapshot.test.jsx
//
// Refonte v3, R3 — the backend writes the Game Plan v3 (schema_version 3); the
// front reads it from R5 on. Until then, the tab must not crash on a v3
// snapshot: an INFO (the shared InfoNotice, components/display/InfoNotice.jsx)
// says its view is coming, the Regenerate button stays.
//
// Before R3: a schema_version 3 snapshot is not « a v2 PLAN »
// (isGamePlanV2Plan), so PrepCallBrief rendered it as a v1 brief — and the v1
// view writes brief.context, an OBJECT in v3: « Objects are not valid as a
// React child », the tab crashed.
//
// Real path: ActivityPreparationTab rendered (Testing Library), its snapshot
// served by the mocked SWR, in the project theme.

import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";

import AphoriqTheme from "../_utils/aphoriqTheme";

const snapshotState = { snapshot: null };
vi.mock("hooks/useAuth", () => ({ useAuth: () => ({ tenantId: "t1" }) }));
vi.mock("utils/axiosClient", () => ({ api: { post: vi.fn() } }));
vi.mock("api/_swr", () => ({ tenantKey: (k) => k, revalidateMultiple: vi.fn() }));
vi.mock("swr", () => ({
  default: () => ({
    data: { data: snapshotState.snapshot }, isLoading: false, error: null, mutate: vi.fn(),
  }),
}));
vi.mock("utils/displayError", () => ({
  displaySuccessSnackbar: vi.fn(),
  displayErrorSnackbar: vi.fn(),
  displayInfoSnackbar: vi.fn(),
}));

import ActivityPreparationTab from "sections/activities/workspace/ActivityPreparationTab";
import { GAME_PLAN_LABELS, GAME_PLAN_SCHEMA_V3 } from "api/aiPipelines/prepCall";

const ID = "11111111-1111-4111-8111-111111111111";

const V3_BRIEF = {
  context: {
    deal_stake: "Cut the time lost on reporting.",
    step_stake: "Confirm the pain and who decides.",
    to_validate: "The operations lead confirms the pilot scope.",
  },
  campaign_diagnostic: null,
  objective: {
    plans: [{ label: "A", goal: "Agree on a pilot scope.", success: "A pilot scope is written down." }],
    bring_back: [{ item: "The budget owner.", kind: "INFO" }],
    close: {
      agreement: "Agree on who validates the pilot scope.",
      planned: [{ activity: "PA1", activity_id: "a1", action: "CONFIRM", line: "Confirm the demo holds." }],
    },
  },
  expectations: [{ point: "See the reporting.", how: "Walk their report.", why: "They asked." }],
  opening: { purpose: "Agree on the pilot.", context: "Since the first call.", time: "Confirm the time.",
             hook: "Ask what they want." },
  discovery: [{ info: "Budget owner", question: "Who owns the budget?", kind: "OPEN",
                serves: "WIN_DEAL", basis: "No economic buyer." }],
  argumentation: [],
  product_pitch: [],
  participants: [],
};

function renderTab() {
  return render(
    <AphoriqTheme>
      <ActivityPreparationTab
        activity={{ id: ID, activity_type: "MEETING", status: "PLANNED",
                    can_run_game_plan: true, game_plan_blocked_reason: null }}
        isLocked={false}
      />
    </AphoriqTheme>,
  );
}

beforeEach(() => {
  snapshotState.snapshot = null;
  vi.clearAllMocks();
});
afterEach(cleanup);

describe("R3 — a Game Plan v3 snapshot, before the v3 view (R5)", () => {
  it("does not crash: an INFO says its view is coming, Regenerate stays", () => {
    snapshotState.snapshot = {
      id: "s3", schema_version: GAME_PLAN_SCHEMA_V3, output_kind: "PLAN",
      created_at: "2026-12-08T10:00:00Z", brief: V3_BRIEF,
    };

    renderTab();

    const notice = screen.getByRole("status");
    expect(notice).toHaveTextContent(GAME_PLAN_LABELS.V3_VIEW_PENDING);
    expect(screen.getByRole("button", { name: /regenerat/i })).toBeEnabled();
    // An INFO, never red.
    expect(document.querySelector('[class*="MuiAlert-standardError"]')).toBeNull();
    // Nothing of the v1 view (its mode chip) nor of the v2 one (its sections).
    expect(screen.queryByText("DISCOVERY")).not.toBeInTheDocument();
    expect(screen.queryByText(GAME_PLAN_LABELS.SECTION_CLOSING)).not.toBeInTheDocument();
  });

  it("the schema version mirrors the backend's PREP_CALL_SCHEMA_V3", () => {
    expect(GAME_PLAN_SCHEMA_V3).toBe(3);
  });

  it("a v2 PLAN keeps its view (U3)", () => {
    snapshotState.snapshot = {
      id: "s2", schema_version: 2, output_kind: "PLAN", created_at: "2026-11-20T10:00:00Z",
      brief: { context: "Second call.", objective: { plans: [] }, closing: {} },
    };

    renderTab();

    expect(screen.getByText("Second call.")).toBeInTheDocument();
    expect(screen.queryByText(GAME_PLAN_LABELS.V3_VIEW_PENDING)).not.toBeInTheDocument();
  });
});
