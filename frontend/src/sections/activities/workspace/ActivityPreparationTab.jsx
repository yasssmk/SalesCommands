// frontend/src/sections/activities/workspace/ActivityPreparationTab.jsx
'use client';

import PropTypes from 'prop-types';
import { useState, useCallback } from 'react';

// MUI
import Box from '@mui/material/Box';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

// Icons
import { StopOutlined } from '@ant-design/icons';

// Project imports
import {
  GAME_PLAN_ELIGIBLE_TYPES,
  GAME_PLAN_LABELS,
  GAME_PLAN_STATE_ICON_COLOR,
  gamePlanBlockedMessage,
  gamePlanInfoMessage,
  gamePlanTitle,
  isGamePlanMessage,
  runPrepCall,
  useGetPrepCallSnapshot,
} from 'api/aiPipelines/prepCall';
import {
  displayErrorSnackbar,
  displayInfoSnackbar,
  displaySuccessSnackbar,
} from 'utils/displayError';

// Section imports
import PrepCallEmptyState from 'sections/activities/workspace/PrepCallEmptyState';
import PrepCallBrief from 'sections/activities/workspace/PrepCallBrief';

// ==============================|| GAME PLAN SECTION ||============================== //
//
// Sprint 2 Game Plan, U2 — the Game Plan of an activity: a PLAN for a call /
// a meeting / a demo, the AI MESSAGES for an email / a LinkedIn message (THE
// eligible types: GAME_PLAN_ELIGIBLE_TYPES). Read only once the activity is
// over (isLocked); the generate button follows can_run_game_plan and the
// business rule the server reports (game_plan_blocked_reason) — the reason is
// an INFO, never red. An INFO answer of the run is an info snackbar; red is
// for a technical error only. The v2 content's rendering comes with U3.

export default function ActivityPreparationTab({ activity, isLocked = false }) {
  const activityId = activity?.id;
  const activityType = activity?.activity_type;
  const isMessage = isGamePlanMessage(activityType);

  const { snapshot, snapshotLoading, snapshotError, mutateSnapshot } =
    useGetPrepCallSnapshot(activityId);

  const [isGenerating, setIsGenerating] = useState(false);
  const [generateError, setGenerateError] = useState(null);

  const blockedMessage = gamePlanBlockedMessage(activity, isLocked);
  const canGenerate = !blockedMessage;

  const handleGenerate = useCallback(async () => {
    setIsGenerating(true);
    setGenerateError(null);
    try {
      const result = await runPrepCall(activityId);
      if (result.success && result.code) {
        displayInfoSnackbar(gamePlanInfoMessage(result.code, result.data));
      } else if (result.success) {
        displaySuccessSnackbar(isMessage ? GAME_PLAN_LABELS.MESSAGE_GENERATED : GAME_PLAN_LABELS.PLAN_GENERATED);
        mutateSnapshot();
      } else {
        setGenerateError(result.error || GAME_PLAN_LABELS.GENERATE_FAILED);
        displayErrorSnackbar(result);
      }
    } catch {
      setGenerateError(GAME_PLAN_LABELS.GENERATE_FAILED);
    } finally {
      setIsGenerating(false);
    }
  }, [activityId, isMessage, mutateSnapshot]);

  // A type without Game Plan
  if (!GAME_PLAN_ELIGIBLE_TYPES.includes(activityType)) {
    return (
      <Box
        display="flex"
        justifyContent="center"
        alignItems="center"
        minHeight="300px"
      >
        <Stack spacing={2} alignItems="center" textAlign="center">
          <Box sx={{ display: 'flex', color: GAME_PLAN_STATE_ICON_COLOR }}>
            <StopOutlined style={{ fontSize: 48 }} />
          </Box>
          <Typography variant="h5" color="text.secondary">
            {GAME_PLAN_LABELS.NOT_AVAILABLE_TITLE}
          </Typography>
          <Typography variant="body2" color="text.secondary" maxWidth={400}>
            {GAME_PLAN_LABELS.NOT_AVAILABLE_BODY}
          </Typography>
        </Stack>
      </Box>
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
      <PrepCallEmptyState
        title={gamePlanTitle(activityType)}
        isMessage={isMessage}
        onGenerate={handleGenerate}
        isGenerating={isGenerating}
        canGenerate={canGenerate}
        blockedMessage={blockedMessage}
        error={generateError}
      />
    );
  }

  // A Game Plan exists — its display (the v2 rendering comes with U3)
  return (
    <PrepCallBrief
      snapshot={snapshot}
      title={gamePlanTitle(activityType)}
      onRegenerate={handleGenerate}
      isRegenerating={isGenerating}
      canRegenerate={canGenerate}
      blockedMessage={blockedMessage}
    />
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
