// frontend/src/__tests__/gamePlan/U1ThemeTokens.test.jsx
//
// Sprint 2 Game Plan — U1: the Game Plan's muted state icons take a THEME
// token, never a hard-coded colour (the pattern of utils/activityTypes.js:43-47
// — a colour ROLE read by sx, re-tinted at branding).
//
// Before: <StopOutlined style={{ color: '#8c8c8c' }} /> (ActivityPreparationTab
// .jsx:74) and <BulbOutlined style={{ color: '#8c8c8c' }} /> (PrepCallEmptyState
// .jsx:27). Now: GAME_PLAN_STATE_ICON_COLOR ('text.secondary'), the role of the
// texts beside them.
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
// hard-coded colour on it; its colour comes from the theme role set on its
// wrapper (the ActivityMiniCard pattern, sx={{ color: ROLE }}).
function expectThemeRole(name) {
  const icon = screen.getByRole("img", { name });
  expect(icon.outerHTML).not.toMatch(HARD_CODED_GREY);
  expect(icon.parentElement).toHaveStyle({ color: testTheme.palette.text.secondary });
}

describe("U1 — the Game Plan state icons take a theme token", () => {
  it("the empty state's icon", () => {
    render(<AphoriqTheme><PrepCallEmptyState onGenerate={() => {}} isGenerating={false} /></AphoriqTheme>);

    expectThemeRole("bulb");
  });

  it("the « not available » state's icon", () => {
    render(
      <AphoriqTheme>
        <ActivityPreparationTab activity={{ id: "a1", activity_type: "TASK" }} />
      </AphoriqTheme>,
    );

    expectThemeRole("stop");
  });
});
