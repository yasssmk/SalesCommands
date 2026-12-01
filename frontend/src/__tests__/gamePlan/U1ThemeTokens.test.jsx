// frontend/src/__tests__/gamePlan/U1ThemeTokens.test.jsx
//
// Sprint 2 Game Plan — U1: the Game Plan's muted state icons take a THEME
// token, never a hard-coded colour (the pattern of utils/activityTypes.js:43-47
// — a colour ROLE read by sx, re-tinted at branding).
//
// Before: <StopOutlined style={{ color: '#8c8c8c' }} /> (ActivityPreparationTab
// .jsx:74) and <BulbOutlined style={{ color: '#8c8c8c' }} /> (PrepCallEmptyState
// .jsx:27). U1: GAME_PLAN_STATE_ICON_COLOR ('text.secondary') on a wrapper.
// U3: both states are the shared EmptyState (components/display/
// EmptyState.jsx:19), the same rendering — its icon in the theme's muted
// token (aphoriQ.text.muted), at the 48 px of U1 (theme.iconSizes.display),
// the title in h5.
//
// Real path: the components rendered (Testing Library), in the project theme.

import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";

import AphoriqTheme, { testTheme } from "../_utils/aphoriqTheme";

vi.mock("api/aiPipelines/prepCall", async (importOriginal) => ({
  ...(await importOriginal()),
  runPrepCall: vi.fn(),
  useGetPrepCallSnapshot: () => ({
    snapshot: null, snapshotLoading: false, snapshotError: null, mutateSnapshot: vi.fn(),
  }),
}));
vi.mock("utils/displayError", () => ({
  displaySuccessSnackbar: vi.fn(),
  displayErrorSnackbar: vi.fn(),
}));

import PrepCallEmptyState from "sections/activities/workspace/PrepCallEmptyState";
import ActivityPreparationTab from "sections/activities/workspace/ActivityPreparationTab";

afterEach(cleanup);

const HARD_CODED_GREY = /8c8c8c|rgb\(140, 140, 140\)/i;

// The icon as rendered (ant-design: <span role="img" aria-label="bulb">): no
// hard-coded colour on it; its colour is the theme's muted token, its size
// the 48 px of U1 — inside the shared EmptyState, title in h5.
function expectThemeRole(name, title) {
  const icon = screen.getByRole("img", { name });
  expect(icon.outerHTML).not.toMatch(HARD_CODED_GREY);
  expect(icon).toHaveStyle({ color: testTheme.aphoriQ.text.muted, fontSize: "48px" });
  const state = screen.getByTestId("empty-state");
  expect(state).toContainElement(icon);
  expect(screen.getByText(title).tagName).toBe("H5");
}

describe("U1 — the Game Plan state icons take a theme token", () => {
  it("the empty state's icon", () => {
    render(
      <AphoriqTheme>
        <PrepCallEmptyState title="Game Plan" onGenerate={() => {}} isGenerating={false} />
      </AphoriqTheme>,
    );

    expectThemeRole("bulb", "Game Plan");
  });

  it("the « not available » state's icon", () => {
    render(
      <AphoriqTheme>
        <ActivityPreparationTab activity={{ id: "a1", activity_type: "TASK" }} />
      </AphoriqTheme>,
    );

    expectThemeRole("stop", "Not available");
  });
});
