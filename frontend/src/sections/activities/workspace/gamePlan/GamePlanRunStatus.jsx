// frontend/src/sections/activities/workspace/gamePlan/GamePlanRunStatus.jsx
'use client';

import PropTypes from 'prop-types';

// MUI
import Alert from '@mui/material/Alert';
import CircularProgress from '@mui/material/CircularProgress';
import { useTheme } from '@mui/material/styles';

// Project imports
import InfoNotice from 'components/display/InfoNotice';
import { LONG_RUN_STATUS } from 'api/_longRun';
import { GAME_PLAN_LABELS } from 'api/aiPipelines/prepCall';

// ==============================|| GAME PLAN — THE RUN'S STATE ||============================== //
//
// Homogenisation T1 (PO requirement) — the state of a Game Plan generation
// (hooks/useLongRun.js), shown in the tab:
//   * running (the POST, a 202, the wait after a client timeout): an
//     indicator + GAME_PLAN_LABELS.RUNNING — information, NOT an error (the
//     shared InfoNotice, components/display/InfoNotice.jsx, its ⓘ replaced by
//     the indicator);
//   * the polling window over, the server still working: a blue INFO
//     (InfoNotice, GAME_PLAN_LABELS.STILL_RUNNING);
//   * a genuine failure: red (the theme's error Alert) — the only red.
// Nothing for an idle run, a success or an INFO answer (its snackbar).

export default function GamePlanRunStatus({ running, outcome }) {
  const theme = useTheme();

  if (running) {
    return (
      <InfoNotice
        role="status"
        icon={<CircularProgress size={theme.iconSizes.md} color="inherit" sx={{ mt: 0.25, flexShrink: 0 }} />}
      >
        {GAME_PLAN_LABELS.RUNNING}
      </InfoNotice>
    );
  }
  if (outcome?.status === LONG_RUN_STATUS.STILL_RUNNING) {
    return <InfoNotice role="status">{GAME_PLAN_LABELS.STILL_RUNNING}</InfoNotice>;
  }
  if (outcome?.status === LONG_RUN_STATUS.FAILED) {
    return <Alert severity="error">{outcome.error || GAME_PLAN_LABELS.GENERATE_FAILED}</Alert>;
  }
  return null;
}

GamePlanRunStatus.propTypes = {
  /** A generation is going on (useLongRun). */
  running: PropTypes.bool.isRequired,
  /** The last generation's long-run result (useLongRun), or null. */
  outcome: PropTypes.shape({ status: PropTypes.string, error: PropTypes.string }),
};
