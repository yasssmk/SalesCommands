// frontend/src/__tests__/gamePlan/U3GamePlanView.test.jsx
//
// Sprint 2 Game Plan — U3: the Game Plan v2 (a PLAN) rendered for the middle of
// a meeting (layout validated by the PO): the 7 sections in the meeting's
// order, numbered; each section's KEY line first (SAY / ASK / GET / THEY
// EXPECT), its detail folded (« ▸ n more », « ▸ detail »); the context and
// plans A / B / C and the closing always open; the arguments per participant
// filtered by pills (section ⑥ only, « All » back to the full view); the
// campaign diagnostic only when it exists.
// The v1 / v2 switch (schema_version): a v1 snapshot keeps its rendering
// unchanged (a DOM snapshot taken BEFORE U3); a v2 has no mode chip.
//
// Real path: PrepCallBrief rendered (Testing Library), in the project theme.

import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup, fireEvent, within } from "@testing-library/react";

import AphoriqTheme from "../_utils/aphoriqTheme";

vi.mock("utils/displayError", () => ({
  displaySuccessSnackbar: vi.fn(),
  displayErrorSnackbar: vi.fn(),
  displayInfoSnackbar: vi.fn(),
}));

import PrepCallBrief from "sections/activities/workspace/PrepCallBrief";

afterEach(cleanup);

const V1 = {
  schema_version: 1,
  output_kind: "PLAN",
  brief_mode: "CONVICTION",
  created_at: "2026-11-20T10:00:00Z",
  brief: {
    context: "Second call with the operations team.",
    objectives: [{ rank: "primary", summary: "Quantify the time lost.", nature: "VALUE",
                   success_criteria: "A weekly figure is stated." }],
    rhetoric: { register: "Lead with their numbers.", key_argument: "Reporting takes too long.",
                tangible_reformulation: "Ten hours a week.", proof: "Stated in the first call." },
    gaps: [{ topic: "Budget", strategy: "DIRECT", question: "Who owns the budget?" }],
    next_step: { what: "Book a demo.", with_whom: "The operations lead.", when: "Two dates." },
  },
};

const PLAN = {
  context: "Solution review with finance and IT. Nadia carries the need.",
  objective: { plans: [
    { label: "A", goal: "Get agreement on the pilot scope", success_criteria: "A scope written down" },
    { label: "B", goal: "Get the security review planned", success_criteria: "An owner named" },
    { label: "C", goal: "Learn who signs the pilot", success_criteria: "The signer named" },
  ] },
  client_expectations: ["A clear view of how the plan follows late trucks", "See the pilot steps"],
  opening: {
    objective: "Agree on what the pilot must prove",
    time: "Confirm the time they have",
    client_agenda: "Ask what they need to decide",
    our_agenda: "Their planning today, then the pilot",
    expected_outcome: "A pilot scope both sides accept",
  },
  discovery: {
    missing_info: [{ item: "The security review", question: "Who runs the security review, and when?" }],
    conviction: {
      needs_and_urgency: { reading: "The need is stated", question: "What if nothing changes?" },
      credibility: { reading: "Unknown", question: "What proof would you need?" },
      fit_and_value: { reading: "The planning engine fits", question: "Which step hurts most?" },
    },
  },
  argumentation: [
    { ref: "Nadia", arguments: [
      { benefit: "Fewer manual rebuilds when a truck is late", advantage: "No spreadsheet",
        feature: "The planning engine" },
      { benefit: "A plan the whole team trusts", advantage: "One source", feature: "Shared view" },
    ] },
    { ref: "P1 Marc (IT)", arguments: [
      { benefit: "A review your team runs on its own terms", advantage: "No go-live before sign-off",
        feature: "The review checklist" },
    ] },
  ],
  closing: {
    next_step: "Run the security review that validates technical fit",
    with_whom: "P1 Marc (IT), Nadia",
    when: "After the pilot recap",
    keep_control: "Get agreement on the security review and book it before hanging up",
  },
  product_pitch: [{ product: "Warehouse Planner", pitch: "Plans that follow the trucks" }],
  participants: [
    { ref: "Nadia", angle: "Her team's frustration with the spreadsheet" },
    { ref: "P1 Marc (IT)", angle: "Security first: the review before any pilot" },
  ],
  campaign_diagnostic: null,
};

function v2(brief = PLAN) {
  return { schema_version: 2, output_kind: "PLAN", brief_mode: null,
           created_at: "2026-11-30T10:12:00Z", brief };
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

// =============================================================================
// v1 — unchanged (non-regression: the DOM taken before U3)
// =============================================================================

describe("U3 — a v1 snapshot keeps its rendering", () => {
  it("renders exactly as before U3", () => {
    const { container } = renderBrief(V1);

    expect(container.innerHTML).toMatchSnapshot();
    expect(screen.getByText("CONVICTION")).toBeInTheDocument();      // the v1 mode chip stays
  });
});

// =============================================================================
// v2 — the 7 sections, no mode chip
// =============================================================================

describe("U3 — a v2 plan: the 7 sections in the meeting's order", () => {
  it("renders the 7 numbered sections in order, and no mode chip", () => {
    renderBrief(v2());

    const sections = screen.getAllByTestId(/^game-plan-section-\d$/);
    expect(sections.map((s) => s.dataset.testid)).toEqual(
      [1, 2, 3, 4, 5, 6, 7].map((n) => `game-plan-section-${n}`),
    );
    expect(screen.queryByText("DISCOVERY")).not.toBeInTheDocument();
    expect(screen.queryByText("CONVICTION")).not.toBeInTheDocument();
    expect(screen.getByText("Game Plan")).toBeInTheDocument();
  });

  it("the context and the plans A / B / C are open at the top", () => {
    renderBrief(v2());

    expect(within(section(1)).getByText(PLAN.context)).toBeInTheDocument();
    for (const plan of PLAN.objective.plans) {
      expect(within(section(2)).getByText(plan.label)).toBeInTheDocument();
      expect(within(section(2)).getByText(plan.goal)).toBeInTheDocument();
    }
  });

  it("each section shows its key line first, its detail folded", () => {
    renderBrief(v2());

    expect(within(section(3)).getByText("THEY EXPECT")).toBeInTheDocument();
    expect(within(section(3)).getByText(PLAN.client_expectations[0])).toBeInTheDocument();
    expect(within(section(3)).queryByText(PLAN.client_expectations[1])).not.toBeInTheDocument();

    expect(within(section(4)).getByText("SAY")).toBeInTheDocument();
    expect(within(section(4)).getByText(PLAN.opening.objective)).toBeInTheDocument();
    expect(within(section(4)).queryByText(PLAN.opening.client_agenda)).not.toBeInTheDocument();
    fireEvent.click(within(section(4)).getByRole("button", { name: /detail/i }));
    expect(within(section(4)).getByText(PLAN.opening.client_agenda)).toBeInTheDocument();

    expect(within(section(5)).getByText("ASK")).toBeInTheDocument();
    expect(within(section(5)).getByText(PLAN.discovery.missing_info[0].question)).toBeInTheDocument();
    expect(within(section(5)).queryByText("What proof would you need?")).not.toBeInTheDocument();
  });

  it("« ▸ n more » counts the folded items and opens them", () => {
    renderBrief(v2());

    const more = within(section(3)).getByRole("button", { name: "1 more" });
    fireEvent.click(more);
    expect(within(section(3)).getByText(PLAN.client_expectations[1])).toBeInTheDocument();
  });

  it("a single item shows no « ▸ n more »", () => {
    renderBrief(v2({ ...PLAN, client_expectations: ["Only one expectation"] }));

    expect(within(section(3)).getByText("Only one expectation")).toBeInTheDocument();
    expect(within(section(3)).queryByRole("button")).not.toBeInTheDocument();
  });

  it("the closing is always open: GET, next step, with whom, when", () => {
    renderBrief(v2());

    const closing = section(7);
    expect(within(closing).getByText("GET")).toBeInTheDocument();
    expect(within(closing).getByText(PLAN.closing.keep_control)).toBeInTheDocument();
    expect(within(closing).getByText(PLAN.closing.next_step)).toBeInTheDocument();
    expect(within(closing).getByText(PLAN.closing.with_whom)).toBeInTheDocument();
    expect(within(closing).getByText(PLAN.closing.when)).toBeInTheDocument();
    expect(within(closing).queryByRole("button")).not.toBeInTheDocument();
  });
});

// =============================================================================
// ⑥ — the participants' pills filter the arguments (and only them)
// =============================================================================

describe("U3 — « what do I say to Marc (IT)? »", () => {
  it("each participant's angle and arguments are in ⑥", () => {
    renderBrief(v2());

    const args = section(6);
    expect(within(args).getByText(PLAN.participants[0].angle)).toBeInTheDocument();
    expect(within(args).getByText(PLAN.participants[1].angle)).toBeInTheDocument();
    expect(within(args).getByText(PLAN.argumentation[0].arguments[0].benefit)).toBeInTheDocument();
  });

  it("a pill filters ⑥ on that person, its arguments unfolded; « All » goes back", () => {
    renderBrief(v2());

    fireEvent.click(screen.getByRole("button", { name: "P1 Marc (IT)" }));

    const args = section(6);
    expect(within(args).getByText(PLAN.participants[1].angle)).toBeInTheDocument();
    expect(within(args).queryByText(PLAN.participants[0].angle)).not.toBeInTheDocument();
    expect(within(args).getByText("The review checklist")).toBeInTheDocument();   // unfolded
    // The other sections are not filtered.
    expect(within(section(7)).getByText(PLAN.closing.keep_control)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "P1 Marc (IT)" })).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByRole("button", { name: "All" }));

    expect(within(section(6)).getByText(PLAN.participants[0].angle)).toBeInTheDocument();
    expect(within(section(6)).getByText(PLAN.participants[1].angle)).toBeInTheDocument();
  });

  it("the product pitch is folded at the bottom of ⑥", () => {
    renderBrief(v2());

    expect(within(section(6)).queryByText("Plans that follow the trucks")).not.toBeInTheDocument();
    fireEvent.click(within(section(6)).getByRole("button", { name: /product pitch/i }));
    expect(within(section(6)).getByText("Plans that follow the trucks")).toBeInTheDocument();
  });
});

// =============================================================================
// The campaign diagnostic — only when it exists
// =============================================================================

describe("U3 — the campaign diagnostic", () => {
  it("is shown when it exists", () => {
    renderBrief(v2({ ...PLAN, campaign_diagnostic: { reading: "Two calls unanswered.",
                                                      next_move: "Leave a short voicemail." } }));

    const block = screen.getByTestId("game-plan-campaign-diagnostic");
    expect(within(block).getByText("Two calls unanswered.")).toBeInTheDocument();
    expect(within(block).getByText("Leave a short voicemail.")).toBeInTheDocument();
  });

  it("is absent otherwise", () => {
    renderBrief(v2());

    expect(screen.queryByTestId("game-plan-campaign-diagnostic")).not.toBeInTheDocument();
  });
});
