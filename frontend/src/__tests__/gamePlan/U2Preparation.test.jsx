// frontend/src/__tests__/gamePlan/U2Preparation.test.jsx
//
// Sprint 2 Game Plan — U2: the Game Plan section of an activity, rendered.
//
//   * ONE constant of the eligible types (api/aiPipelines/prepCall.js
//     GAME_PLAN_ELIGIBLE_TYPES — was ActivityTabs.jsx:5 and
//     ActivityPreparationTab.jsx:29): the section opens on an EMAIL / a
//     LINKEDIN too, titled « AI Email generation by Game Plan »;
//   * read only on a COMPLETED / CANCELLED activity (isLocked, passed by the
//     workspace and ignored until now): no generate / regenerate button;
//   * the button follows the activity's can_run_game_plan, and the reason
//     (game_plan_blocked_reason, or the missing right) is shown as an INFO —
//     the theme's info Alert, never red;
//   * an INFO answer of the POST (G3, G9 « nothing new », G11 « no recipient »)
//     is an info snackbar, not « Brief generated »;
//   * runPrepCall no longer sends the dead contact_id;
//   * the deal health's freshness reasons mirror STAKEHOLDERS_CHANGED (S7).
//
// The v2 content's rendering stays today's (U3).
//
// Real path: the components rendered (Testing Library), the API module mocked
// at its edge (axios client), the snackbars spied.

import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import { render, screen, cleanup, fireEvent, waitFor } from "@testing-library/react";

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

import { api } from "utils/axiosClient";
import {
  displayErrorSnackbar,
  displayInfoSnackbar,
  displaySuccessSnackbar,
} from "utils/displayError";
import ActivityPreparationTab from "sections/activities/workspace/ActivityPreparationTab";
import { runPrepCall } from "api/aiPipelines/prepCall";
import { DEAL_HEALTH_FRESHNESS_REASONS } from "api/aiPipelines/dealHealth";

const ID = "11111111-1111-4111-8111-111111111111";

function activity(over = {}) {
  return {
    id: ID, activity_type: "MEETING", status: "PLANNED",
    can_run_game_plan: true, game_plan_blocked_reason: null, ...over,
  };
}

function renderTab(act, { isLocked = false } = {}) {
  return render(
    <AphoriqTheme>
      <ActivityPreparationTab activity={act} isLocked={isLocked} />
    </AphoriqTheme>,
  );
}

const generateButton = () => screen.queryByRole("button", { name: /generate/i });

// An INFO is the theme's info Alert, never red (never an error Alert, never
// an error-coloured text).
function expectInfo(text) {
  const alert = screen.getByRole("alert");
  expect(alert).toHaveTextContent(text);
  expect(alert.className).toMatch(/MuiAlert-(standard|outlined|filled)Info/);
  expect(document.querySelector('[class*="MuiAlert-standardError"], .MuiTypography-colorError')).toBeNull();
}

beforeEach(() => {
  snapshotState.snapshot = null;
  vi.clearAllMocks();
});
afterEach(cleanup);

// =============================================================================
// EMAIL / LINKEDIN — the section opens, as an AI email
// =============================================================================

describe("U2 — an EMAIL / a LINKEDIN activity", () => {
  it.each(["EMAIL", "LINKEDIN"])("%s: the section offers the AI email generation", (type) => {
    renderTab(activity({ activity_type: type }));

    expect(screen.queryByText("Not available")).not.toBeInTheDocument();
    expect(screen.getByText("AI Email generation by Game Plan")).toBeInTheDocument();
    expect(generateButton()).toBeEnabled();
  });

  it("a CALL / MEETING / DEMO: « Game Plan »", () => {
    renderTab(activity({ activity_type: "CALL" }));

    expect(screen.getByText("Game Plan")).toBeInTheDocument();
    expect(generateButton()).toBeEnabled();
  });
});

// =============================================================================
// READ ONLY on a COMPLETED / CANCELLED activity
// =============================================================================

describe("U2 — read only once the activity is over", () => {
  it.each(["COMPLETED", "CANCELLED"])("%s: no generate button, the reason as an INFO", (status) => {
    renderTab(activity({ status, game_plan_blocked_reason: "PREP_CALL_ACTIVITY_CLOSED" }),
      { isLocked: true });

    expect(generateButton()).not.toBeInTheDocument();
    expectInfo("This activity is over");
  });

  it("isLocked alone (the workspace's lock) makes it read only", () => {
    renderTab(activity({ status: "COMPLETED" }), { isLocked: true });

    expect(generateButton()).not.toBeInTheDocument();
    expectInfo("This activity is over");
  });

  it("an existing Game Plan stays readable, without regenerate", () => {
    snapshotState.snapshot = { brief: { context: "Second call." }, created_at: "2026-11-20T10:00:00Z" };
    renderTab(activity({ status: "COMPLETED", game_plan_blocked_reason: "PREP_CALL_ACTIVITY_CLOSED" }),
      { isLocked: true });

    expect(screen.getByText("Second call.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /regenerat/i })).not.toBeInTheDocument();
  });
});

// =============================================================================
// THE RIGHT and THE BUSINESS RULE — the button and its reason, as an INFO
// =============================================================================

describe("U2 — who may generate, and why not", () => {
  it("without the right: no button, the reason as an INFO", () => {
    renderTab(activity({ can_run_game_plan: false }));

    expect(generateButton()).not.toBeInTheDocument();
    expectInfo("Only an admin, a manager or the owner");
  });

  it("a business rule (no campaign, no cycle): no button, its reason as an INFO", () => {
    renderTab(activity({ game_plan_blocked_reason: "PREP_CALL_NO_CAMPAIGN_NO_DC" }));

    expect(generateButton()).not.toBeInTheDocument();
    expectInfo("link it to one first");
  });
});

// =============================================================================
// THE INFO ANSWERS of the POST — an info snackbar, never « Brief generated »
// =============================================================================

describe("U2 — an INFO answer of the generation", () => {
  it.each([
    [{ code: "PREP_CALL_NOTHING_NEW", data: { last_generated_at: "2026-11-20T10:00:00Z" } },
     "Nothing new since the last Game Plan (Nov 20, 2026)."],
    [{ code: "PREP_CALL_NO_RECIPIENT", data: {} },
     "No recipient for this message: add a contact to the activity first."],
    [{ code: "PREP_CALL_ACTIVITY_CLOSED", data: {} },
     "This activity is over: its Game Plan stays readable, no new one is generated."],
  ])("%o -> an info snackbar", async (body, text) => {
    api.post.mockResolvedValue({ success: true, data: { success: true, message: "server text", ...body } });
    renderTab(activity());

    fireEvent.click(generateButton());

    await waitFor(() => expect(displayInfoSnackbar).toHaveBeenCalledWith(text));
    expect(displaySuccessSnackbar).not.toHaveBeenCalled();
    expect(displayErrorSnackbar).not.toHaveBeenCalled();
  });

  it("a generated Game Plan: the success snackbar names it", async () => {
    api.post.mockResolvedValue({ success: true, data: { success: true, data: { run: {}, snapshot: {} } } });
    renderTab(activity());

    fireEvent.click(generateButton());

    await waitFor(() => expect(displaySuccessSnackbar).toHaveBeenCalledWith("Game Plan generated"));
    expect(displayInfoSnackbar).not.toHaveBeenCalled();
  });

  it("a technical error stays red (the error snackbar)", async () => {
    api.post.mockResolvedValue({ success: false, error: "Bad gateway", status: 502 });
    renderTab(activity());

    fireEvent.click(generateButton());

    await waitFor(() => expect(displayErrorSnackbar).toHaveBeenCalled());
    expect(displayInfoSnackbar).not.toHaveBeenCalled();
  });
});

// =============================================================================
// THE API — no dead contact_id; the freshness mirror
// =============================================================================

describe("U2 — the API module", () => {
  it("runPrepCall sends the activity only (no dead contact_id)", async () => {
    api.post.mockResolvedValue({ success: true, data: { success: true, data: {} } });

    await runPrepCall(ID);

    // T1: the config carries the deterministic Idempotency-Key too.
    expect(api.post).toHaveBeenCalledWith(
      "/module-ai-pipelines/prep-call/run/", { activity_id: ID },
      expect.objectContaining({ profile: "bulk" }),
    );
    expect(runPrepCall.length).toBe(1);
  });

  it("the deal health freshness reasons mirror STAKEHOLDERS_CHANGED (S7)", () => {
    expect(DEAL_HEALTH_FRESHNESS_REASONS.STAKEHOLDERS_CHANGED).toBe("STAKEHOLDERS_CHANGED");
  });
});
