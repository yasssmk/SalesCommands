// frontend/src/sections/activities/workspace/gamePlan/GamePlanSection.jsx
'use client';

import PropTypes from 'prop-types';
import { useState } from 'react';

// MUI
import { useTheme } from '@mui/material/styles';
import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Collapse from '@mui/material/Collapse';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

// Icons
import RightOutlined from '@ant-design/icons/RightOutlined';

// Project imports
import SectionHeader from 'components/display/SectionHeader';

// ==============================|| GAME PLAN — KEY LINE ||============================== //
//
// Sprint 2 Game Plan, U3 — a line of the plan with its verb in the muted
// caption of the theme, then the line. R5: only ⑥'s ANGLE (no label repeats
// its section's title any more).

export function GamePlanKeyLine({ verb, children }) {
  const aq = useTheme().aphoriQ;
  return (
    <Stack direction="row" spacing={1} alignItems="baseline">
      {verb && (
        <Typography
          variant="caption"
          sx={{ color: aq.text.muted, fontWeight: 600, flexShrink: 0, whiteSpace: 'nowrap' }}
        >
          {verb}
        </Typography>
      )}
      <Typography variant="body2" color="text.primary">
        {children}
      </Typography>
    </Stack>
  );
}

GamePlanKeyLine.propTypes = {
  verb: PropTypes.string,
  children: PropTypes.node,
};

// ==============================|| GAME PLAN — FOLD ||============================== //
//
// « ▸ why » / « ▸ Product pitch » (⑥, R5: the only folds left inside a
// section): the detail of a line, folded (unmounted while closed — what is
// folded is not read). `forceOpen`: opened by the caller (the participant
// filter of ⑥).

export function GamePlanFold({ label, forceOpen = false, children }) {
  const theme = useTheme();
  const aq = theme.aphoriQ;
  const [open, setOpen] = useState(false);
  const isOpen = forceOpen || open;

  return (
    <Box>
      {!forceOpen && (
        <Button
          size="small"
          variant="text"
          color="inherit"
          aria-expanded={isOpen}
          onClick={() => setOpen((v) => !v)}
          sx={{ color: aq.text.muted, textTransform: 'none', px: 0.5, minWidth: 0 }}
        >
          <Box component="span" aria-hidden sx={{ display: 'flex', mr: 0.5 }}>
            <RightOutlined
              style={{
                fontSize: theme.iconSizes.xs,
                transform: isOpen ? 'rotate(90deg)' : 'rotate(0deg)',
                transition: theme.transitions.create('transform', {
                  duration: theme.transitions.duration.shorter,
                }),
              }}
            />
          </Box>
          {label}
        </Button>
      )}
      <Collapse in={isOpen} unmountOnExit>
        <Box sx={{ pt: 0.5 }}>{children}</Box>
      </Collapse>
    </Box>
  );
}

GamePlanFold.propTypes = {
  label: PropTypes.node.isRequired,
  forceOpen: PropTypes.bool,
  children: PropTypes.node,
};

// ==============================|| GAME PLAN — SECTION ||============================== //
//
// A numbered section of the plan (SectionHeader, components/display/
// SectionHeader.jsx:21), in the meeting's order. Refonte v3, R5 (PO): it
// collapses AS A WHOLE from its header — the CollapsibleStrip pattern
// (components/display/CollapsibleStrip.jsx:76: role="button", tabIndex,
// aria-expanded, Enter / Space, the rotating arrow, MUI Collapse), open by
// default; its body unmounted while collapsed.

export default function GamePlanSection({ index, title, defaultExpanded = true, children }) {
  const theme = useTheme();
  const aq = theme.aphoriQ;
  const [expanded, setExpanded] = useState(defaultExpanded);
  const toggle = () => setExpanded((v) => !v);
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      toggle();
    }
  };

  return (
    <Box data-testid={`game-plan-section-${index}`}>
      <Stack
        direction="row"
        alignItems="center"
        spacing={1}
        onClick={toggle}
        onKeyDown={handleKeyDown}
        role="button"
        tabIndex={0}
        aria-expanded={expanded}
        sx={{ mb: 1, cursor: 'pointer', width: 'fit-content' }}
      >
        <Box component="span" aria-hidden sx={{ display: 'flex', color: aq.text.muted }}>
          <RightOutlined
            style={{
              fontSize: theme.iconSizes.xs,
              transform: expanded ? 'rotate(90deg)' : 'rotate(0deg)',
              transition: theme.transitions.create('transform', {
                duration: theme.transitions.duration.shorter,
              }),
            }}
          />
        </Box>
        <SectionHeader index={index} title={title} />
      </Stack>
      <Collapse in={expanded} timeout={theme.transitions.duration.standard} unmountOnExit>
        <Stack spacing={1} sx={{ pl: 4.5 }} data-testid={`game-plan-section-${index}-body`}>
          {children}
        </Stack>
      </Collapse>
    </Box>
  );
}

GamePlanSection.propTypes = {
  /** The section's number (1 → 6, the meeting's order). */
  index: PropTypes.number.isRequired,
  title: PropTypes.node.isRequired,
  /** Open when first shown (default: open — PO decision). */
  defaultExpanded: PropTypes.bool,
  children: PropTypes.node,
};
