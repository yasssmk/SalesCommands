// frontend/src/sections/activities/workspace/ActivityTabs.test.jsx
//
// Unit tests for getVisibleTabs — the conditional tab visibility helper.
//
// PO decision (1-bis): the "Next Steps" TAB is ALWAYS visible (campaign
// AND decision-cycle contexts) — a rep can always create a next step
// manually. The DC-only rule applies to the AI SUGGESTIONS block INSIDE
// the tab, not to the tab itself (see ActivityNextStepsTab tests).

import { describe, it, expect } from "vitest";

import { getVisibleTabs, ACTIVITY_TABS } from "./ActivityTabs";

const idsOf = (tabs) => tabs.map((t) => t.id);

describe("getVisibleTabs — Next Steps tab is always visible", () => {
  it("SHOWS 'next-steps' for a MEETING activity", () => {
    expect(idsOf(getVisibleTabs("MEETING"))).toContain("next-steps");
  });

  it("SHOWS 'next-steps' for an EMAIL activity (campaign-style)", () => {
    expect(idsOf(getVisibleTabs("EMAIL"))).toContain("next-steps");
  });
});

describe("getVisibleTabs — existing preparation eligibility (non-regression)", () => {
  it("keeps 'preparation' for CALL/MEETING/DEMO", () => {
    expect(idsOf(getVisibleTabs("CALL"))).toContain("preparation");
  });

  // U2 (sprint 2 Game Plan): EMAIL / LINKEDIN are eligible (the AI email
  // generation) — the non-eligible example is now TASK.
  it("drops 'preparation' for non-eligible types (e.g. TASK)", () => {
    expect(idsOf(getVisibleTabs("TASK"))).not.toContain("preparation");
  });

  it("keeps 'preparation' for EMAIL / LINKEDIN (U2)", () => {
    expect(idsOf(getVisibleTabs("EMAIL"))).toContain("preparation");
    expect(idsOf(getVisibleTabs("LINKEDIN"))).toContain("preparation");
  });

  it("always exposes the unconditional tabs", () => {
    const ids = idsOf(getVisibleTabs("TASK"));
    expect(ids).toEqual(expect.arrayContaining(["overview", "notes", "signals"]));
  });

  it("ACTIVITY_TABS declares the next-steps tab", () => {
    expect(ACTIVITY_TABS.map((t) => t.id)).toContain("next-steps");
  });
});
