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
// Refonte v3, R5: the v2 view is retired (a v2 Game Plan is now an INFO to
// regenerate it, R5GamePlanV3View.test.jsx); its tests went with it. The v1
// non-regression below stays, unchanged, with its DOM snapshot.
//
// Real path: PrepCallBrief rendered (Testing Library), in the project theme.

import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";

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

function renderBrief(snapshot) {
  return render(
    <AphoriqTheme>
      <PrepCallBrief snapshot={snapshot} title="Game Plan" onRegenerate={() => {}}
                     isRegenerating={false} />
    </AphoriqTheme>,
  );
}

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
