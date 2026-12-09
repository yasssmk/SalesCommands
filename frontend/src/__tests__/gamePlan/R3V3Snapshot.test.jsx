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
// Refonte v3, R5: the v3 view is there (R5GamePlanV3View.test.jsx); in the
// tab, a v3 shows it and a v2 becomes an INFO to regenerate it.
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

describe("R3 / R5 — a Game Plan v3 snapshot in the tab", () => {
  it("R5: its view, in the tab — no INFO, Regenerate stays", () => {
    snapshotState.snapshot = {
      id: "s3", schema_version: GAME_PLAN_SCHEMA_V3, output_kind: "PLAN",
      created_at: "2026-12-08T10:00:00Z", brief: V3_BRIEF, display_names: {},
    };

    renderTab();

    expect(screen.getByTestId("game-plan-block-before")).toBeInTheDocument();
    expect(screen.getByText(V3_BRIEF.context.deal_stake)).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /regenerat/i })).toBeEnabled();
    // An INFO-free view, never red; nothing of the v1 view (its mode chip).
    expect(document.querySelector('[class*="MuiAlert-standardError"]')).toBeNull();
    expect(screen.queryByText("DISCOVERY")).not.toBeInTheDocument();
  });

  it("the schema version mirrors the backend's PREP_CALL_SCHEMA_V3", () => {
    expect(GAME_PLAN_SCHEMA_V3).toBe(3);
  });

  it("R5: a v2 PLAN in the tab is an INFO to regenerate it, no crash", () => {
    snapshotState.snapshot = {
      id: "s2", schema_version: 2, output_kind: "PLAN", created_at: "2026-11-20T10:00:00Z",
      brief: { context: "Second call.", objective: { plans: [] }, closing: {} },
    };

    renderTab();

    expect(screen.getByRole("status")).toHaveTextContent(GAME_PLAN_LABELS.OLDER_FORMAT);
    expect(screen.getByRole("button", { name: /regenerat/i })).toBeEnabled();
    expect(screen.queryByText("Second call.")).not.toBeInTheDocument();
  });
});
