// frontend/src/sections/activities/workspace/ActivityPreparationTab.jsx
'use client';

import PropTypes from 'prop-types';
import { useCallback } from 'react';

// MUI
import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import CircularProgress from '@mui/material/CircularProgress';
import Typography from '@mui/material/Typography';

// Icons
import { StopOutlined } from '@ant-design/icons';

// Project imports
import EmptyState from 'components/display/EmptyState';
import {
  GAME_PLAN_ELIGIBLE_TYPES,
  GAME_PLAN_LABELS,
  GAME_PLAN_STATE_ICON,
  gamePlanBlockedMessage,
  gamePlanInfoMessage,
  gamePlanRunKey,
  gamePlanTitle,
  isGamePlanMessage,
  runPrepCall,
  useGetPrepCallSnapshot,
} from 'api/aiPipelines/prepCall';
import { LONG_RUN_STATUS } from 'api/_longRun';
import useLongRun from 'hooks/useLongRun';
import {
  displayErrorSnackbar,
  displayInfoSnackbar,
  displaySuccessSnackbar,
} from 'utils/displayError';

// Section imports
import PrepCallEmptyState from 'sections/activities/workspace/PrepCallEmptyState';
import PrepCallBrief from 'sections/activities/workspace/PrepCallBrief';
import GamePlanRunStatus from 'sections/activities/workspace/gamePlan/GamePlanRunStatus';

// ==============================|| GAME PLAN SECTION ||============================== //
//
// Sprint 2 Game Plan, U2 — the Game Plan of an activity: a PLAN for a call /
// a meeting / a demo, the AI MESSAGES for an email / a LinkedIn message (THE
// eligible types: GAME_PLAN_ELIGIBLE_TYPES). Read only once the activity is
// over (isLocked); the generate button follows can_run_game_plan and the
// business rule the server reports (game_plan_blocked_reason) — the reason is
// an INFO, never red. An INFO answer of the run is an info snackbar; red is
// for a technical error only. U3: a v2 PLAN is rendered by GamePlanView
// (through PrepCallBrief).
// Homogenisation T1: the generation is a long run (api/_longRun.js — a
// deterministic key, the operation polled after a 202 / a client timeout)
// whose state is shared (hooks/useLongRun.js): it outlives the tab — leave
// and come back, the wait is still shown and the button still disabled. Its
// state is shown by GamePlanRunStatus (the wait, the « still running » INFO,
// a genuine failure in red).

/** The snackbar of a generation's end (shown even if the tab is gone). */
function announceGeneration(result, isMessage) {
  if (result.status === LONG_RUN_STATUS.INFO) {
    displayInfoSnackbar(gamePlanInfoMessage(result.code, result.data));
  } else if (result.status === LONG_RUN_STATUS.SUCCEEDED) {
    displaySuccessSnackbar(isMessage ? GAME_PLAN_LABELS.MESSAGE_GENERATED : GAME_PLAN_LABELS.PLAN_GENERATED);
  } else if (result.status === LONG_RUN_STATUS.FAILED) {
    displayErrorSnackbar({
      success: false,
      error: result.error || GAME_PLAN_LABELS.GENERATE_FAILED,
      status: result.httpStatus || 500,
    });
  }
  // STILL_RUNNING: the tab's INFO (GamePlanRunStatus) — never an error.
}

export default function ActivityPreparationTab({ activity, isLocked = false }) {
  const activityId = activity?.id;
  const activityType = activity?.activity_type;
  const isMessage = isGamePlanMessage(activityType);

  const { snapshot, snapshotLoading, snapshotError } = useGetPrepCallSnapshot(activityId);

  const { running: isGenerating, outcome, start } = useLongRun(gamePlanRunKey(activityId));
  const previousSnapshotId = snapshot?.id ?? null;

  const blockedMessage = gamePlanBlockedMessage(activity, isLocked);
  const canGenerate = !blockedMessage;

  const handleGenerate = useCallback(
    () => start(
      () => runPrepCall(activityId, { previousSnapshotId }),
      (result) => announceGeneration(result, isMessage),
    ),
    [activityId, previousSnapshotId, isMessage, start],
  );

  const runStatus = <GamePlanRunStatus running={isGenerating} outcome={outcome} />;

  // A type without Game Plan — the shared EmptyState (U3, U1's rendering)
  if (!GAME_PLAN_ELIGIBLE_TYPES.includes(activityType)) {
    return (
      <EmptyState
        icon={StopOutlined}
        iconSize={GAME_PLAN_STATE_ICON.SIZE}
        title={GAME_PLAN_LABELS.NOT_AVAILABLE_TITLE}
        titleVariant={GAME_PLAN_STATE_ICON.TITLE_VARIANT}
        description={GAME_PLAN_LABELS.NOT_AVAILABLE_BODY}
        maxWidth={GAME_PLAN_STATE_ICON.MAX_WIDTH}
      />
    );
  }

  // Loading
  if (snapshotLoading) {
    return (
      <Box
        display="flex"
        justifyContent="center"
        alignItems="center"
        minHeight="300px"
      >
        <CircularProgress />
      </Box>
    );
  }

  // SWR error — a technical error: red
  if (snapshotError) {
    return (
      <Box
        display="flex"
        justifyContent="center"
        alignItems="center"
        minHeight="300px"
      >
        <Typography color="error">{GAME_PLAN_LABELS.LOAD_FAILED}</Typography>
      </Box>
    );
  }

  // No Game Plan yet — empty state
  if (!snapshot) {
    return (
      <Stack spacing={2}>
        {runStatus}
        <PrepCallEmptyState
          title={gamePlanTitle(activityType)}
          isMessage={isMessage}
          onGenerate={handleGenerate}
          isGenerating={isGenerating}
          canGenerate={canGenerate}
          blockedMessage={blockedMessage}
        />
      </Stack>
    );
  }

  // A Game Plan exists — its display (v1 brief, or the v2 plan — U3)
  return (
    <Stack spacing={2}>
      {runStatus}
      <PrepCallBrief
        snapshot={snapshot}
        title={gamePlanTitle(activityType)}
        onRegenerate={handleGenerate}
        isRegenerating={isGenerating}
        canRegenerate={canGenerate}
        blockedMessage={blockedMessage}
      />
    </Stack>
  );
}

ActivityPreparationTab.propTypes = {
  activity: PropTypes.shape({
    id: PropTypes.string,
    activity_type: PropTypes.string,
    can_run_game_plan: PropTypes.bool,
    game_plan_blocked_reason: PropTypes.string,
  }),
  /** The activity is over (COMPLETED / CANCELLED): read only. */
  isLocked: PropTypes.bool,
};
