// frontend/src/sections/activities/workspace/PrepCallEmptyState.jsx
'use client';

import PropTypes from 'prop-types';

// MUI
import Alert from '@mui/material/Alert';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import CircularProgress from '@mui/material/CircularProgress';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

// Icons
import { BulbOutlined } from '@ant-design/icons';

// Project imports
import { GAME_PLAN_LABELS, GAME_PLAN_STATE_ICON_COLOR } from 'api/aiPipelines/prepCall';

// ==============================|| GAME PLAN — EMPTY STATE ||============================== //
//
// Sprint 2 Game Plan, U2 — no Game Plan yet. The generate button only when
// the activity allows it (canGenerate); otherwise the reason as an INFO (the
// theme's info Alert — a business rule, never red). Red is for a technical
// error of the generation only (`error`).

export default function PrepCallEmptyState({
  title, isMessage = false, onGenerate, isGenerating, canGenerate = true, blockedMessage, error,
}) {
  return (
    <Box
      display="flex"
      justifyContent="center"
      alignItems="center"
      minHeight="300px"
    >
      <Stack spacing={2} alignItems="center" textAlign="center">
        <Box sx={{ display: 'flex', color: GAME_PLAN_STATE_ICON_COLOR }}>
          <BulbOutlined style={{ fontSize: 48 }} />
        </Box>
        <Typography variant="h5" color="text.secondary">
          {title}
        </Typography>
        <Typography variant="body2" color="text.secondary" maxWidth={400}>
          {isMessage ? GAME_PLAN_LABELS.MESSAGE_EMPTY_BODY : GAME_PLAN_LABELS.PLAN_EMPTY_BODY}
        </Typography>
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
    </Box>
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
