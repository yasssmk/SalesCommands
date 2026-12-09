// frontend/src/__tests__/gamePlan/R5GamePlanV3View.test.jsx
//
// Refonte v3, R5 — the Game Plan v3 view (mock-up B4 / B5 validated, PO
// decisions):
//   * two blocks seen as such: « Before the meeting » (① Context, ② Objective,
//     ③ Expectations) then « In the meeting » (④ Opening, ⑤ Discovery,
//     ⑥ Arguments) — labels in GAME_PLAN_LABELS;
//   * EVERY section collapses as a whole from its header (the CollapsibleStrip
//     pattern: role="button", aria-expanded, the arrow, Collapse), all open by
//     default; no « ▸ n more » any more, no label repeating the title (SAY /
//     ASK / GET / THEY EXPECT);
//   * ① the 3 lines, the campaign diagnostic below only when it exists; ② the
//     plans (goal bold, success finer below), « Bring back » with each item's
//     kind, « Close » with the agreement highlighted then the CONFIRM /
//     SCHEDULE lines; ③ point bold, how and why finer; ④ the 4 numbered steps;
//     ⑤ the info bold, the question finer below — serves and basis hidden;
//     ⑥ unchanged (the pills, « why » folded, the product pitch folded);
//   * the homonyms: « P1 Marc (IT) » / « P1 Marc » shown « Marc (IT) » in
//     EVERY text of the plan — the snapshot's display_names, applied in ONE
//     place (gamePlanDisplayBrief);
//   * versions: v3 -> this view (R3's provisional INFO gone); v2 -> an INFO
//     « older format: regenerate it » + Regenerate, no crash; v1 unchanged.
//
// Before R5: a v3 snapshot showed the INFO « new format coming soon », nothing
// of its content; a v2 kept the U3 view; « P1 Marc » was shown as such.
//
// Real path: PrepCallBrief rendered (Testing Library), in the project theme;
// the v2 INFO through ActivityPreparationTab (its SWR mocked).

import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup, fireEvent, within, waitFor } from "@testing-library/react";

import AphoriqTheme from "../_utils/aphoriqTheme";

vi.mock("utils/displayError", () => ({
  displaySuccessSnackbar: vi.fn(),
  displayErrorSnackbar: vi.fn(),
  displayInfoSnackbar: vi.fn(),
}));

import PrepCallBrief from "sections/activities/workspace/PrepCallBrief";
import {
  GAME_PLAN_LABELS as L,
  GAME_PLAN_SCHEMA_V3,
  gamePlanDisplayBrief,
} from "api/aiPipelines/prepCall";

afterEach(cleanup);

const BRIEF = {
  context: {
    deal_stake: "Cut the time lost rebuilding plans when a truck is late.",
    step_stake: "Confirm the pilot can pass P1 Marc's security review.",
    to_validate: "P1 Marc (IT) validates the review checklist.",
  },
  campaign_diagnostic: null,
  objective: {
    plans: [
      { label: "A", goal: "Agree on the pilot scope with Nadia.", success: "Nadia sends the signed scope." },
      { label: "B", goal: "Get the security review planned.", success: "The review date is in P1 Marc's calendar." },
    ],
    bring_back: [
      { item: "Who signs the pilot order.", kind: "INFO" },
      { item: "Agreement on the review checklist.", kind: "AGREEMENT" },
    ],
    close: {
      agreement: "Get P1 Marc (IT)'s agreement on who validates the review.",
      planned: [
        { activity: "PA1", activity_id: "a1", action: "CONFIRM", line: "Confirm the demo of Thursday still holds." },
        { activity: null, activity_id: null, action: "SCHEDULE", line: "Book the next meeting with Nadia." },
      ],
    },
  },
  expectations: [
    { point: "They want to be sure the pilot covers the late trucks.", how: "Show the replanning on their data.",
      why: "Nadia raised it twice." },
  ],
  opening: {
    purpose: "Agree on what the pilot must prove.",
    context: "Since the first call, P1 Marc joined.",
    time: "Confirm they still have 45 minutes.",
    hook: "Start from last week's late truck.",
  },
  discovery: [
    { info: "The pilot signer", question: "Who signs the pilot order, and how does it work on your side?",
      kind: "OPEN", serves: "WIN_DEAL", basis: "No economic buyer in the deal health." },
    { info: "The review owner", question: "Who runs the security review with you, P1 Marc?",
      kind: "CLOSED", serves: "VALIDATE_STEP", basis: "Security review pending." },
  ],
  argumentation: [
    { ref: "Nadia", arguments: [
      { benefit: "Fewer manual rebuilds when a truck is late", advantage: "No spreadsheet",
        feature: "The planning engine" },
    ] },
    { ref: "P1 Marc (IT)", arguments: [
      { benefit: "A review your team runs on its own terms", advantage: "No go-live before sign-off",
        feature: "The review checklist" },
    ] },
  ],
  participants: [
    { ref: "Nadia", angle: "Her team's frustration with the spreadsheet" },
    { ref: "P1 Marc (IT)", angle: "Security first: the review before any pilot" },
  ],
  product_pitch: [{ product: "Warehouse Planner", pitch: "Plans that follow the trucks" }],
};

const DISPLAY_NAMES = {
  "P1 Marc (IT)": "Marc (IT)", "P1 Marc": "Marc (IT)",
  "P2 Marc (Finance)": "Marc (Finance)", "P2 Marc": "Marc (Finance)",
};

function v3(brief = BRIEF, displayNames = DISPLAY_NAMES) {
  return { schema_version: GAME_PLAN_SCHEMA_V3, output_kind: "PLAN", brief_mode: null,
           created_at: "2026-12-09T10:00:00Z", brief, display_names: displayNames };
}

function renderBrief(snapshot) {
  return render(
    <AphoriqTheme>
      <PrepCallBrief snapshot={snapshot} title="Game Plan" onRegenerate={() => {}}
                     isRegenerating={false} />
    </AphoriqTheme>,
  );
}

const section = (n) => screen.getByTestId(`game-plan-section-${n}`);
const header = (n) => within(section(n)).getAllByRole("button")[0];

// =============================================================================
// A full v3 snapshot: its 6 sections, in two blocks
// =============================================================================

describe("R5 — a Game Plan v3 in its two blocks and 6 sections", () => {
  it("shows the two blocks, the 6 numbered sections in order, no provisional INFO", () => {
    renderBrief(v3());

    const before = screen.getByTestId("game-plan-block-before");
    const meeting = screen.getByTestId("game-plan-block-meeting");
    expect(within(before).getByText(L.BLOCK_BEFORE)).toBeInTheDocument();
    expect(within(meeting).getByText(L.BLOCK_MEETING)).toBeInTheDocument();
    expect(within(before).getAllByTestId(/^game-plan-section-\d$/).map((s) => s.dataset.testid))
      .toEqual(["game-plan-section-1", "game-plan-section-2", "game-plan-section-3"]);
    expect(within(meeting).getAllByTestId(/^game-plan-section-\d$/).map((s) => s.dataset.testid))
      .toEqual(["game-plan-section-4", "game-plan-section-5", "game-plan-section-6"]);
    [L.SECTION_CONTEXT, L.SECTION_OBJECTIVE, L.SECTION_EXPECTATIONS,
     L.SECTION_OPENING, L.SECTION_DISCOVERY, L.SECTION_ARGUMENTS].forEach((title, i) => {
      expect(within(header(i + 1)).getByText(title)).toBeInTheDocument();
      expect(within(header(i + 1)).getByText(String(i + 1))).toBeInTheDocument();   // its number
    });
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByText(/coming soon/i)).not.toBeInTheDocument();
  });

  it("① Context: the 3 lines; no campaign diagnostic without one", () => {
    renderBrief(v3());

    expect(within(section(1)).getByText(BRIEF.context.deal_stake)).toBeInTheDocument();
    expect(within(section(1)).getByText(/Confirm the pilot can pass Marc \(IT\)'s security review/))
      .toBeInTheDocument();
    expect(within(section(1)).getByText("Marc (IT) validates the review checklist.")).toBeInTheDocument();
    expect(screen.queryByTestId("game-plan-campaign-diagnostic")).not.toBeInTheDocument();
  });

  it("① the campaign diagnostic below the 3 lines when it exists", () => {
    renderBrief(v3({ ...BRIEF, campaign_diagnostic: { reading: "Two calls unanswered.",
                                                      next_move: "Leave a short voicemail." } }));

    const block = within(section(1)).getByTestId("game-plan-campaign-diagnostic");
    expect(within(block).getByText("Two calls unanswered.")).toBeInTheDocument();
    expect(within(block).getByText("Leave a short voicemail.")).toBeInTheDocument();
  });

  it("② the plans: goal bold, success finer below", () => {
    renderBrief(v3());

    const goal = within(section(2)).getByText(BRIEF.objective.plans[0].goal);
    const success = within(section(2)).getByText(BRIEF.objective.plans[0].success);
    expect(within(section(2)).getByText("A")).toBeInTheDocument();
    expect(goal.className).toMatch(/MuiTypography-body2/);
    expect(getComputedStyle(goal).fontWeight).toBe("600");
    expect(success.className).toMatch(/MuiTypography-caption/);
    expect(goal.compareDocumentPosition(success) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("② « Bring back »: each item with its kind", () => {
    renderBrief(v3());

    const bring = within(section(2)).getByTestId("game-plan-bring-back");
    expect(within(bring).getByText(L.BRING_BACK)).toBeInTheDocument();
    expect(within(bring).getByText(BRIEF.objective.bring_back[0].item)).toBeInTheDocument();
    expect(within(bring).getByText(L.BRING_BACK_KIND.INFO)).toBeInTheDocument();
    expect(within(bring).getByText(L.BRING_BACK_KIND.AGREEMENT)).toBeInTheDocument();
  });

  it("② « Close »: the agreement highlighted, then the CONFIRM / SCHEDULE lines", () => {
    renderBrief(v3());

    const close = within(section(2)).getByTestId("game-plan-close");
    expect(within(close).getByText(L.CLOSE)).toBeInTheDocument();
    const agreement = within(close).getByTestId("game-plan-close-agreement");
    expect(agreement).toHaveTextContent("Get Marc (IT)'s agreement on who validates the review.");
    expect(within(close).getByText(L.CLOSE_ACTION.CONFIRM)).toBeInTheDocument();
    expect(within(close).getByText(L.CLOSE_ACTION.SCHEDULE)).toBeInTheDocument();
    const confirm = within(close).getByText(BRIEF.objective.close.planned[0].line);
    expect(agreement.compareDocumentPosition(confirm) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(close).queryByText("PA1")).not.toBeInTheDocument();         // the ref stays internal
  });

  it("③ Expectations: point bold, how and why finer", () => {
    renderBrief(v3());

    const [entry] = BRIEF.expectations;
    const point = within(section(3)).getByText(entry.point);
    expect(getComputedStyle(point).fontWeight).toBe("600");
    expect(within(section(3)).getByText(entry.how).className).toMatch(/MuiTypography-caption/);
    expect(within(section(3)).getByText(entry.why).className).toMatch(/MuiTypography-caption/);
  });

  it("④ Opening: the 4 numbered steps, in order", () => {
    renderBrief(v3());

    const steps = within(section(4)).getAllByTestId(/^game-plan-opening-step-\d$/);
    expect(steps.map((s) => s.dataset.testid)).toEqual(
      [1, 2, 3, 4].map((n) => `game-plan-opening-step-${n}`));
    expect(steps[0]).toHaveTextContent("1.");
    expect(steps[0]).toHaveTextContent(BRIEF.opening.purpose);
    expect(steps[1]).toHaveTextContent("Since the first call, Marc (IT) joined.");
    expect(steps[2]).toHaveTextContent(BRIEF.opening.time);
    expect(steps[3]).toHaveTextContent(BRIEF.opening.hook);
  });

  it("⑤ Discovery: the info bold, the question finer below; serves, basis, kind hidden", () => {
    renderBrief(v3());

    const info = within(section(5)).getByText(BRIEF.discovery[0].info);
    const question = within(section(5)).getByText(BRIEF.discovery[0].question);
    expect(getComputedStyle(info).fontWeight).toBe("600");
    expect(question.className).toMatch(/MuiTypography-caption/);
    expect(info.compareDocumentPosition(question) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(section(5)).getByText("Who runs the security review with you, Marc (IT)?"))
      .toBeInTheDocument();
    for (const hidden of ["WIN_DEAL", "VALIDATE_STEP", BRIEF.discovery[0].basis, "OPEN", "CLOSED"]) {
      expect(within(section(5)).queryByText(hidden)).not.toBeInTheDocument();
    }
  });

  it("⑥ Arguments unchanged: pills per participant, « why » folded, the product pitch folded", () => {
    renderBrief(v3());

    expect(within(section(6)).getByText(BRIEF.participants[1].angle)).toBeInTheDocument();
    expect(within(section(6)).queryByText("The review checklist")).not.toBeInTheDocument();
    fireEvent.click(within(section(6)).getByRole("button", { name: "Marc (IT)" }));
    expect(within(section(6)).getByText("The review checklist")).toBeInTheDocument();
    expect(within(section(6)).queryByText(BRIEF.participants[0].angle)).not.toBeInTheDocument();
    fireEvent.click(within(section(6)).getByRole("button", { name: L.ALL }));
    expect(within(section(6)).queryByText("Plans that follow the trucks")).not.toBeInTheDocument();
    fireEvent.click(within(section(6)).getByRole("button", { name: /product pitch/i }));
    expect(within(section(6)).getByText("Plans that follow the trucks")).toBeInTheDocument();
  });

  it("no « ▸ n more » and no label repeating its title (SAY / ASK / GET / THEY EXPECT)", () => {
    renderBrief(v3());

    expect(screen.queryByText(/\d+ more$/)).not.toBeInTheDocument();
    for (const verb of ["SAY", "ASK", "GET", "THEY EXPECT"]) {
      expect(screen.queryByText(verb)).not.toBeInTheDocument();
    }
  });
});

// =============================================================================
// Each section collapses as a whole, from its header
// =============================================================================

describe("R5 — each section collapses from its header", () => {
  it.each([1, 2, 3, 4, 5, 6])("section %i: open by default, collapsed then reopened", async (n) => {
    renderBrief(v3());

    const toggle = header(n);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(within(section(n)).getByTestId(`game-plan-section-${n}-body`)).toBeInTheDocument();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await waitFor(() =>      // unmounted at the end of the theme's transition
      expect(within(section(n)).queryByTestId(`game-plan-section-${n}-body`)).not.toBeInTheDocument());

    fireEvent.keyDown(toggle, { key: "Enter" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(within(section(n)).getByTestId(`game-plan-section-${n}-body`)).toBeInTheDocument();
  });

  it("collapsing one section leaves the others open", () => {
    renderBrief(v3());

    fireEvent.click(header(2));
    expect(within(section(1)).getByText(BRIEF.context.deal_stake)).toBeInTheDocument();
    expect(within(section(3)).getByText(BRIEF.expectations[0].point)).toBeInTheDocument();
  });
});

// =============================================================================
// The homonyms: « P1 Marc » shown « Marc (IT) », everywhere, from one place
// =============================================================================

describe("R5 — « P1 Marc » is shown « Marc (IT) » in every text of the plan", () => {
  it("no P1 / P2 anywhere on screen", () => {
    const { container } = renderBrief(v3());

    expect(container.textContent).not.toMatch(/\bP[12] Marc/);
    expect(screen.getByRole("button", { name: "Marc (IT)" })).toBeInTheDocument();     // the pill
  });

  it("gamePlanDisplayBrief: the full label and its short form, whole words only", () => {
    const shown = gamePlanDisplayBrief({
      a: "P1 Marc (IT) and P1 Marc, then P2 Marc's call",
      b: ["P1 Marcel stays", "XP1 Marc stays"],
      c: { ref: "P2 Marc (Finance)", n: 3, none: null },
    }, DISPLAY_NAMES);

    expect(shown).toEqual({
      a: "Marc (IT) and Marc (IT), then Marc (Finance)'s call",
      b: ["P1 Marcel stays", "XP1 Marc stays"],
      c: { ref: "Marc (Finance)", n: 3, none: null },
    });
  });

  it("without a table (a snapshot before R5), the brief is shown as written", () => {
    const brief = { a: "P1 Marc (IT)" };
    expect(gamePlanDisplayBrief(brief, {})).toBe(brief);
    expect(gamePlanDisplayBrief(brief, undefined)).toBe(brief);
  });

  it("the stored brief is never changed", () => {
    const snapshot = v3();
    renderBrief(snapshot);
    expect(snapshot.brief.participants[1].ref).toBe("P1 Marc (IT)");
  });
});

// =============================================================================
// Versions: v2 -> an INFO to regenerate; v1 unchanged (U3's DOM snapshot)
// =============================================================================

describe("R5 — a v2 Game Plan: an INFO to regenerate, no crash", () => {
  it("shows the older-format INFO and Regenerate, nothing of the v2 view", () => {
    renderBrief({ schema_version: 2, output_kind: "PLAN", created_at: "2026-11-30T10:12:00Z",
                  brief: { context: "Second call.", objective: { plans: [] }, closing: {} } });

    expect(screen.getByRole("status")).toHaveTextContent(L.OLDER_FORMAT);
    expect(screen.getByRole("button", { name: /regenerate/i })).toBeEnabled();
    expect(screen.queryByText("Second call.")).not.toBeInTheDocument();
    expect(screen.queryByTestId(/^game-plan-section-/)).not.toBeInTheDocument();
    expect(document.querySelector('[class*="MuiAlert-standardError"]')).toBeNull();
  });
});
