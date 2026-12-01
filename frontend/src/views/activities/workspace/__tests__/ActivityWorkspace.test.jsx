// frontend/src/views/activities/workspace/__tests__/ActivityWorkspace.test.jsx
//
// UX Activity S1 — the Activity workspace is a TAB-LESS stacked body:
//   [Context fixed] · Preparation? · Source · Signals · Next step
// The four lower sections are CollapsibleStrip bands (interim content = the
// former tab components). Preparation is conditional on activity_type; default
// open state is a SPOTLIGHT driven by analysis (Boolean(lastRun)).

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup } from "@testing-library/react";
import { useRouter, useSearchParams, useParams } from "next/navigation";

// ==============================|| MOCKS ||============================== //

vi.mock("next/font/google", () => ({
  Public_Sans: () => ({ className: "mock-public-sans", style: { fontFamily: "mock" } }),
}));

// emotionCache uses next/navigation's useServerInsertedHTML — stub to passthrough
// so the page can render under the REAL ThemeCustomization (needed for the
// aphoriQ tokens the CollapsibleStrip bands consume).
vi.mock("themes/emotionCache", () => ({
  NextAppDirEmotionCacheProvider: ({ children }) => children,
}));

// The real module's other exports (ACTIVITY_STATUSES, read at load time by
// utils/activitySignalsLock — the page's Next steps band predicate, 5.12 B).
vi.mock("api/accounts/activities", async (importOriginal) => ({
  ...(await importOriginal()),
  useGetActivity: vi.fn(),
  updateActivity: vi.fn(),
  ACTIVITY_TYPE_LABELS: { CALL: "Phone Call" },
  ACTIVITY_STATUS_LABELS: { PLANNED: "Planned" },
  ACTIVITY_STATUS_COLORS: { PLANNED: "default" },
  ACTIVITY_OUTCOME_LABELS: {},
  ACTIVITY_OUTCOME_COLORS: {},
}));

// ActivityHeader hook — returns the shape consumed by WorkspaceLayout.
vi.mock("sections/activities/workspace/ActivityHeader", () => ({
  default: vi.fn(() => ({
    avatar: null,
    title: "Test Activity",
    onTitleSave: undefined,
    titleDisabled: false,
    headerActions: null,
    chips: [],
    infoItems: [],
    modals: null,
  })),
}));

vi.mock("components/WorkspaceBreadcrumb", () => ({
  __esModule: true,
  default: () => null,
  buildActivityBreadcrumbs: () => [],
}));

vi.mock("utils/displayError", () => ({
  displaySuccessSnackbar: vi.fn(),
  displayErrorSnackbar: vi.fn(),
}));

// U3 — the band's meta reads the Game Plan's date (the snapshot shared by SWR
// with the band's body).
vi.mock("api/aiPipelines/prepCall", async (importOriginal) => ({
  ...(await importOriginal()),
  useGetPrepCallSnapshot: vi.fn(),
}));

vi.mock("api/aiPipelines/lastRun", () => ({
  useGetLastExtractionRun: vi.fn(() => ({
    lastRun: null,
    latestRun: null,
    runsByPipeline: { TRANSCRIPT_SIGNALS: null, NEXT_STEPS: null },
    mutateLastRun: vi.fn(),
  })),
}));

vi.mock("api/signals/signalCounts", () => ({
  useActivitySignalCounts: vi.fn(() => ({
    counts: null,
    countsLoading: false,
    countsError: null,
    mutateCounts: vi.fn(),
  })),
}));

// The Signals-band halo reads the complete aggregate at the page level.
vi.mock("api/signals/aggregatedSignals", () => ({
  default: vi.fn(() => ({ signals: [] })),
}));

vi.mock("hooks/usePipelineRunner", () => ({
  default: vi.fn(() => ({
    run: vi.fn(),
    state: "idle",
    result: null,
    error: null,
    reset: vi.fn(),
  })),
  PIPELINE_STATE: {
    IDLE: "idle",
    RUNNING: "running",
    SUCCESS: "success",
    PARTIAL: "partial",
    ERROR: "error",
  },
}));

// Interim section components — marker divs so we can assert which band body is
// mounted (a CollapsibleStrip unmounts its body while collapsed).
// S2a: the Context block renders ActivityContextSection (read-only).
vi.mock("sections/activities/workspace/ActivityContextSection", () => ({
  default: () => <div data-testid="body-context">Context Content</div>,
}));
vi.mock("sections/activities/workspace/ActivityPreparationTab", () => ({
  default: () => <div data-testid="body-preparation">Preparation Content</div>,
}));
vi.mock("sections/activities/workspace/ActivityNotesTab", () => ({
  default: () => <div data-testid="body-source">Source Content</div>,
}));
vi.mock("sections/activities/workspace/ActivitySignalsTab", () => ({
  default: () => <div data-testid="body-signals">Signals Content</div>,
  ACTIVITY_FLAT_TYPES: [
    "pain",
    "objective",
    "impact",
    "tech-stack",
    "blockers",
    "constraints",
    "competitors",
    "people",
  ],
}));
vi.mock("sections/activities/workspace/ActivityNextStepsTab", () => ({
  default: () => <div data-testid="body-next-steps">Next Steps Content</div>,
}));

// ==============================|| IMPORTS (after mocks) ||============================== //

import { useGetActivity } from "api/accounts/activities";
import { useGetLastExtractionRun } from "api/aiPipelines/lastRun";
import { useGetPrepCallSnapshot } from "api/aiPipelines/prepCall";
import useAggregatedSignals from "api/signals/aggregatedSignals";
import ThemeCustomization from "themes/index";
import ActivityWorkspacePage from "views/activities/workspace";

// The page consumes theme.aphoriQ (via CollapsibleStrip) → render under the
// real theme provider.
function renderPage() {
  return render(
    <ThemeCustomization>
      <ActivityWorkspacePage />
    </ThemeCustomization>,
  );
}

// ==============================|| TEST DATA ||============================== //

const mockActivity = {
  id: "act-123",
  title: "Discovery Call",
  status: "PLANNED",
  activity_type: "CALL",
  account: "acc-456",
  account_detail: { id: "acc-456", company_name: "Acme Corp" },
  decision_cycle: null,
  decision_step: null,
  decision_cycle_detail: null,
  decision_step_detail: null,
  campaign_detail: null,
  transcript: null,
  description: null,
  call_to_action: null,
  outcome: null,
  outcome_notes: null,
  owner_detail: null,
  invited_users_detail: [],
  contacts_detail: [],
  sequence_context: null,
};

// ==============================|| HELPERS ||============================== //

const mockPush = vi.fn();

function setupRouter() {
  vi.mocked(useParams).mockReturnValue({ id: "act-123" });
  vi.mocked(useRouter).mockReturnValue({
    push: mockPush,
    replace: vi.fn(),
    back: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    prefetch: vi.fn(),
  });
  vi.mocked(useSearchParams).mockReturnValue(new URLSearchParams(""));
}

function setupActivity(overrides = {}) {
  vi.mocked(useGetActivity).mockReturnValue({
    activity: mockActivity,
    activityLoading: false,
    activityError: null,
    activityValidating: false,
    mutateActivity: vi.fn(),
    ...overrides,
  });
}

function setActivityType(activity_type, over = {}) {
  setupActivity({ activity: { ...mockActivity, activity_type, ...over } });
}

// Sprint 2 Game Plan, U2 — the band's title per activity type
// (api/aiPipelines/prepCall.js GAME_PLAN_LABELS; was « Preparation »).
const GAME_PLAN = "Game Plan";
const AI_EMAIL = "AI Email generation by Game Plan";

// 5.12 B — the Next steps band is rendered only when it has something to show:
// a DC activity (or a campaign conversion). The band tests use a DC activity.
const IN_DC = { decision_cycle: "dc-1" };

function setAnalyzed(isAnalyzed) {
  vi.mocked(useGetLastExtractionRun).mockReturnValue({
    lastRun: isAnalyzed
      ? { last_run_at: "2026-06-03T14:32:00Z", status: "SUCCESS" }
      : null,
    latestRun: null,
    runsByPipeline: { TRANSCRIPT_SIGNALS: null, NEXT_STEPS: null },
    mutateLastRun: vi.fn(),
  });
}

// Ordered list of the visible band header titles (the strip headers are the
// only role="button" nodes once the tab bar is gone and the header is stubbed).
function bandTitlesInOrder() {
  return screen
    .getAllByRole("button")
    // The strip title (5.12e: the Next steps header also holds its pill).
    .map((b) => (b.querySelector("p") ?? b).textContent.trim())
    .filter((t) => [GAME_PLAN, AI_EMAIL, "Source", "Signals", "Next steps"].includes(t));
}

// ==============================|| TESTS ||============================== //

beforeEach(() => {
  vi.clearAllMocks();
  // Default: no signals → no halo. Halo tests override this.
  vi.mocked(useAggregatedSignals).mockReturnValue({ signals: [] });
  setGamePlan(null);
});

function setGamePlan(snapshot) {
  vi.mocked(useGetPrepCallSnapshot).mockReturnValue({
    snapshot, snapshotLoading: false, snapshotError: null, mutateSnapshot: vi.fn(),
  });
}

function setBandSignals(signals) {
  vi.mocked(useAggregatedSignals).mockReturnValue({ signals });
}

afterEach(() => {
  cleanup();
});

describe("ActivityWorkspacePage — tab-less stacked body", () => {
  it("renders NO tab bar", () => {
    setupRouter();
    setupActivity();
    renderPage();
    expect(screen.queryAllByRole("tablist")).toHaveLength(0);
  });

  it("always renders the fixed Context block", () => {
    setupRouter();
    setupActivity();
    renderPage();
    expect(screen.getByTestId("body-context")).toBeInTheDocument();
  });

  it("renders the four bands in fixed order for an eligible type (CALL)", () => {
    setupRouter();
    setActivityType("CALL", IN_DC);
    renderPage();
    expect(bandTitlesInOrder()).toEqual([
      GAME_PLAN,
      "Source",
      "Signals",
      "Next steps",
    ]);
  });

  it("U2: opens the band on an EMAIL / a LINKEDIN — « AI Email generation by Game Plan »", () => {
    setupRouter();
    setActivityType("EMAIL", IN_DC);
    const { unmount } = renderPage();
    expect(bandTitlesInOrder()).toEqual([AI_EMAIL, "Source", "Signals", "Next steps"]);
    unmount();

    setActivityType("LINKEDIN", IN_DC);
    renderPage();
    expect(bandTitlesInOrder()).toEqual([AI_EMAIL, "Source", "Signals", "Next steps"]);
  });

  it("U2: omits the band for a type without Game Plan (TASK)", () => {
    setupRouter();
    setActivityType("TASK", IN_DC);
    renderPage();
    expect(bandTitlesInOrder()).toEqual(["Source", "Signals", "Next steps"]);
  });

  it("5.12 B: a free activity (no DC, no conversion) — no Next steps band", () => {
    setupRouter();
    setActivityType("CALL");
    renderPage();
    expect(bandTitlesInOrder()).toEqual([GAME_PLAN, "Source", "Signals"]);
  });

  it("U3: the Game Plan band's meta gives its generation date (PO decision 3)", () => {
    setupRouter();
    setActivityType("CALL");
    setGamePlan({ schema_version: 2, output_kind: "PLAN", created_at: "2026-11-30T10:12:00Z",
                  brief: {} });
    renderPage();

    const header = screen.getByText(GAME_PLAN).closest("[aria-expanded]");
    expect(header).toHaveTextContent("Generated Nov 30, 2026");
  });

  it("U3: no Game Plan yet — no date in the band's meta", () => {
    setupRouter();
    setActivityType("CALL");
    renderPage();

    const header = screen.getByText(GAME_PLAN).closest("[aria-expanded]");
    expect(header).not.toHaveTextContent("Generated");
  });

  it("keeps the Preparation band for MEETING and DEMO", () => {
    setupRouter();
    setActivityType("MEETING");
    const { unmount } = renderPage();
    expect(screen.getByText(GAME_PLAN)).toBeInTheDocument();
    unmount();

    setActivityType("DEMO");
    renderPage();
    expect(screen.getByText(GAME_PLAN)).toBeInTheDocument();
  });

  // « Source / Notes » 2.4 — the Source band keeps its body MOUNTED while
  // folded (disableUnmount: a note being typed survives a fold): « closed »
  // = its header aria-expanded false and its body inside a hidden Collapse.
  const expectSourceClosed = () => {
    const header = screen.getByText("Source").closest("[aria-expanded]");
    expect(header).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByTestId("body-source").closest(".MuiCollapse-hidden")).not.toBeNull();
  };

  it("NOT analysed (no lastRun): Preparation open; Source/Signals/Next step closed", () => {
    setupRouter();
    setActivityType("CALL", IN_DC);
    setAnalyzed(false);
    renderPage();

    expect(screen.getByTestId("body-preparation")).toBeInTheDocument();
    expectSourceClosed();
    expect(screen.queryByTestId("body-signals")).not.toBeInTheDocument();
    expect(screen.queryByTestId("body-next-steps")).not.toBeInTheDocument();
  });

  it("analysed (lastRun present): Signals + Next step open; Preparation/Source closed", () => {
    setupRouter();
    setActivityType("CALL", IN_DC);
    setAnalyzed(true);
    renderPage();

    expect(screen.getByTestId("body-signals")).toBeInTheDocument();
    expect(screen.getByTestId("body-next-steps")).toBeInTheDocument();
    expect(screen.queryByTestId("body-preparation")).not.toBeInTheDocument();
    expectSourceClosed();
  });

  // --- Signals band halo (SIG-HALO) ---

  it("wraps the Signals band in a halo with a coloured glow while pending remain — EVEN COLLAPSED", () => {
    setupRouter();
    setActivityType("CALL");
    setAnalyzed(false); // Signals band is collapsed in the not-analysed state
    setBandSignals([
      { id: "p1", status: "PENDING", _signalType: "pain" },
      { id: "v1", status: "VALIDATED", _signalType: "objective" },
    ]);
    renderPage();

    // Band collapsed → its body is unmounted…
    expect(screen.queryByTestId("body-signals")).not.toBeInTheDocument();
    // …but the halo wrapper is present and carries a (non-none) glow.
    expect(screen.getByTestId("signals-halo")).not.toHaveStyle({ boxShadow: "none" });
  });

  it("shows NO halo (box-shadow none) when the activity has no signals", () => {
    setupRouter();
    setActivityType("CALL");
    setBandSignals([]);
    renderPage();
    expect(screen.getByTestId("signals-halo")).toHaveStyle({ boxShadow: "none" });
  });

  // --- states unrelated to tabs, preserved ---

  it("shows loading spinner when activity is loading", () => {
    setupRouter();
    setupActivity({ activity: null, activityLoading: true });
    renderPage();
    expect(screen.getByRole("progressbar")).toBeInTheDocument();
  });

  it("shows 404 error with Activity not found message", () => {
    setupRouter();
    setupActivity({ activity: null, activityError: { response: { status: 404 } } });
    renderPage();
    // TD-15: exactly ONE message (getByText throws on 0 or several).
    expect(screen.getByText("Activity not found")).toBeInTheDocument();
  });
});
