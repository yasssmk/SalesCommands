// frontend/src/sections/activities/workspace/PrepCallEmptyState.jsx
'use client';

import PropTypes from 'prop-types';

// MUI
import Alert from '@mui/material/Alert';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

// Icons
import { BulbOutlined } from '@ant-design/icons';

// Project imports
import EmptyState from 'components/display/EmptyState';
import { GAME_PLAN_LABELS, GAME_PLAN_STATE_ICON } from 'api/aiPipelines/prepCall';

// ==============================|| GAME PLAN — EMPTY STATE ||============================== //
//
// Sprint 2 Game Plan, U2 — no Game Plan yet. The generate button only when
// the activity allows it (canGenerate); otherwise the reason as an INFO (the
// theme's info Alert — a business rule, never red). Red is for a technical
// error of the generation only (`error`).
// U3 — the shared EmptyState (components/display/EmptyState.jsx:19), the
// rendering of U1: the icon at theme.iconSizes.display (48 px), in the theme's
// muted token; the title in h5.

export default function PrepCallEmptyState({
  title, isMessage = false, onGenerate, isGenerating, canGenerate = true, blockedMessage, error,
}) {
  return (
    <EmptyState
      icon={BulbOutlined}
      iconSize={GAME_PLAN_STATE_ICON.SIZE}
      title={title}
      titleVariant={GAME_PLAN_STATE_ICON.TITLE_VARIANT}
      description={isMessage ? GAME_PLAN_LABELS.MESSAGE_EMPTY_BODY : GAME_PLAN_LABELS.PLAN_EMPTY_BODY}
      maxWidth={GAME_PLAN_STATE_ICON.MAX_WIDTH}
      action={
        <Stack spacing={2} alignItems="center">
          {error && (
            <Typography variant="body2" color="error">
              {error}
            </Typography>
          )}
          {canGenerate ? (
            <Button
              variant="contained"
              onClick={onGenerate}
              disabled={isGenerating}
              startIcon={isGenerating ? <CircularProgress size={16} color="inherit" /> : null}
            >
              {isGenerating ? GAME_PLAN_LABELS.GENERATING : GAME_PLAN_LABELS.GENERATE}
            </Button>
          ) : (
            <Alert severity="info" sx={{ maxWidth: 480, textAlign: 'left' }}>
              {blockedMessage}
            </Alert>
          )}
        </Stack>
      }
    />
  );
}

PrepCallEmptyState.propTypes = {
  /** « Game Plan » or « AI Email generation by Game Plan ». */
  title: PropTypes.string.isRequired,
  isMessage: PropTypes.bool,
  onGenerate: PropTypes.func.isRequired,
  isGenerating: PropTypes.bool.isRequired,
  /** The activity allows a generation (else blockedMessage is shown). */
  canGenerate: PropTypes.bool,
  /** Why not — an INFO text. */
  blockedMessage: PropTypes.string,
  /** A technical error of the generation (red). */
  error: PropTypes.string,
};
