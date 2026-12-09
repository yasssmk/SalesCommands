// frontend/src/sections/activities/workspace/gamePlan/GamePlanView.jsx
'use client';

import PropTypes from 'prop-types';
import { useMemo, useState } from 'react';

// MUI
import { useTheme } from '@mui/material/styles';
import Box from '@mui/material/Box';
import Stack from '@mui/material/Stack';
import Typography from '@mui/material/Typography';

// Project imports
import ClickablePill from 'components/chips/ClickablePill';
import StatusPill from 'components/chips/StatusPill';
import LabeledValue from 'components/display/LabeledValue';
import Surface from 'components/display/Surface';
import {
  GAME_PLAN_BRING_BACK_ROLES,
  GAME_PLAN_CLOSE_ROLES,
  GAME_PLAN_LABELS as L,
  GAME_PLAN_PLAN_ROLES,
} from 'api/aiPipelines/prepCall';

// Section imports
import GamePlanSection, {
  GamePlanFold,
  GamePlanKeyLine,
} from 'sections/activities/workspace/gamePlan/GamePlanSection';

// ==============================|| GAME PLAN v3 — THE PLAN ||============================== //
//
// Refonte v3, R5 — the Game Plan v3 (schema_version 3; mock-up B4 / B5
// validated by the PO), read before then in the middle of a meeting: two
// blocks seen as such — « Before the meeting » (① Context, ② Objective,
// ③ Expectations), « In the meeting » (④ Opening, ⑤ Discovery, ⑥ Arguments)
// —, each section collapsing from its header (GamePlanSection), all open.
// A line's weight carries its role: what matters in the theme's bold body,
// its detail in the muted caption below (no label repeating the title).
// The plan comes with its homonyms already shown by name
// (gamePlanDisplayBrief, PrepCallBrief). `serves` / `basis` of the discovery
// and the refs of the close (PA1) stay server side.

// A strong line, and its finer lines below.
function Item({ children, details = [] }) {
  const aq = useTheme().aphoriQ;
  return (
    <Box>
      <Typography variant="body2" color="text.primary" fontWeight={600}>{children}</Typography>
      {details.filter(Boolean).map((detail, i) => (
        <Typography key={i} variant="caption" sx={{ color: aq.text.muted, display: 'block' }}>
          {detail}
        </Typography>
      ))}
    </Box>
  );
}

Item.propTypes = { children: PropTypes.node, details: PropTypes.arrayOf(PropTypes.node) };

// A pill (a role of the palette) before a line.
function PillLine({ label, role, children }) {
  return (
    <Stack direction="row" spacing={1} alignItems="baseline">
      <StatusPill label={label} colorText={`${role}.main`} colorBg={`${role}.lighter`} />
      <Box sx={{ minWidth: 0 }}>{children}</Box>
    </Stack>
  );
}

PillLine.propTypes = { label: PropTypes.node, role: PropTypes.string.isRequired, children: PropTypes.node };

// A sub-heading inside a section (« Bring back », « Close »).
function SubHeading({ children }) {
  const aq = useTheme().aphoriQ;
  return (
    <Typography variant="caption" sx={{ color: aq.text.muted, fontWeight: 600, display: 'block' }}>
      {children}
    </Typography>
  );
}

SubHeading.propTypes = { children: PropTypes.node };

// One of the two blocks.
function Block({ testId, title, children }) {
  return (
    <Surface level="level1" p={2} data-testid={testId}>
      <Stack spacing={2}>
        <Typography variant="subtitle1" fontWeight={600}>{title}</Typography>
        {children}
      </Stack>
    </Surface>
  );
}

Block.propTypes = { testId: PropTypes.string.isRequired, title: PropTypes.node, children: PropTypes.node };

function Context({ context, diagnostic }) {
  return (
    <>
      <LabeledValue label={L.DEAL_STAKE} value={context?.deal_stake} dense />
      <LabeledValue label={L.STEP_STAKE} value={context?.step_stake} dense />
      <LabeledValue label={L.TO_VALIDATE} value={context?.to_validate} dense />
      {/* The campaign diagnostic — a campaign activity only, when it exists */}
      {diagnostic && (
        <Surface level="level2" p={1.5} data-testid="game-plan-campaign-diagnostic">
          <Stack spacing={1}>
            <LabeledValue label={L.CAMPAIGN_DIAGNOSTIC} value={diagnostic.reading} dense />
            <LabeledValue label={L.NEXT_MOVE} value={diagnostic.next_move} dense />
          </Stack>
        </Surface>
      )}
    </>
  );
}

Context.propTypes = { context: PropTypes.object, diagnostic: PropTypes.object };

function Objective({ objective }) {
  const aq = useTheme().aphoriQ;
  const plans = objective?.plans || [];
  const bringBack = objective?.bring_back || [];
  const close = objective?.close || {};
  const planned = close.planned || [];
  return (
    <>
      {plans.map((p) => (
        <PillLine key={p.label} label={p.label} role={GAME_PLAN_PLAN_ROLES[p.label] || 'secondary'}>
          <Item details={[p.success]}>{p.goal}</Item>
        </PillLine>
      ))}
      {bringBack.length > 0 && (
        <Stack spacing={0.75} data-testid="game-plan-bring-back">
          <SubHeading>{L.BRING_BACK}</SubHeading>
          {bringBack.map((b, i) => (
            <PillLine
              key={i}
              label={L.BRING_BACK_KIND[b.kind] || b.kind}
              role={GAME_PLAN_BRING_BACK_ROLES[b.kind] || 'secondary'}
            >
              <Typography variant="body2" color="text.primary">{b.item}</Typography>
            </PillLine>
          ))}
        </Stack>
      )}
      <Stack spacing={0.75} data-testid="game-plan-close">
        <SubHeading>{L.CLOSE}</SubHeading>
        {/* The agreement to get, highlighted by the accent */}
        {close.agreement && (
          <Surface
            level="level2"
            p={1.25}
            sx={{ borderLeftStyle: 'solid', borderLeftWidth: aq.border.width.thick, borderLeftColor: aq.accent }}
            data-testid="game-plan-close-agreement"
          >
            <Typography variant="body2" color="text.primary" fontWeight={600}>{close.agreement}</Typography>
          </Surface>
        )}
        {planned.map((entry, i) => (
          <PillLine
            key={i}
            label={L.CLOSE_ACTION[entry.action] || entry.action}
            role={GAME_PLAN_CLOSE_ROLES[entry.action] || 'secondary'}
          >
            <Typography variant="body2" color="text.primary">{entry.line}</Typography>
          </PillLine>
        ))}
      </Stack>
    </>
  );
}

Objective.propTypes = { objective: PropTypes.object };

function Opening({ opening }) {
  const aq = useTheme().aphoriQ;
  return L.OPENING_STEPS.map(([key, label], i) => (
    <Stack
      key={key}
      direction="row"
      spacing={1}
      alignItems="baseline"
      data-testid={`game-plan-opening-step-${i + 1}`}
    >
      <Typography variant="caption" sx={{ color: aq.text.muted, fontWeight: 600, flexShrink: 0 }}>
        {`${i + 1}.`}
      </Typography>
      <Item details={[label]}>{opening?.[key]}</Item>
    </Stack>
  ));
}

Opening.propTypes = { opening: PropTypes.object };

// The people of ⑥: the participants' angles and the arguments, merged by ref
// (the participants' order first).
function peopleOf(plan) {
  const byRef = new Map();
  const person = (ref) => {
    if (!byRef.has(ref)) byRef.set(ref, { ref, angle: null, arguments: [] });
    return byRef.get(ref);
  };
  (plan.participants || []).forEach((p) => { person(p.ref).angle = p.angle; });
  (plan.argumentation || []).forEach((a) => { person(a.ref).arguments.push(...(a.arguments || [])); });
  return [...byRef.values()];
}

function Person({ person, unfolded }) {
  const aq = useTheme().aphoriQ;
  return (
    <Stack spacing={0.5}>
      <Typography variant="body2" fontWeight={600}>{person.ref}</Typography>
      {person.angle && <GamePlanKeyLine verb={L.ANGLE}>{person.angle}</GamePlanKeyLine>}
      {person.arguments.map((arg, i) => (
        <Box key={i}>
          <Stack direction="row" spacing={1} alignItems="baseline">
            <Typography variant="caption" sx={{ color: aq.text.muted, fontWeight: 600 }}>
              {i + 1}.
            </Typography>
            <Typography variant="body2" color="text.primary">{arg.benefit}</Typography>
          </Stack>
          {(arg.advantage || arg.feature) && (
            <GamePlanFold label={L.WHY} forceOpen={unfolded}>
              <Stack spacing={0.5} sx={{ pl: 2 }}>
                <LabeledValue label={L.ADVANTAGE} value={arg.advantage} dense />
                <LabeledValue label={L.FEATURE} value={arg.feature} dense />
              </Stack>
            </GamePlanFold>
          )}
        </Box>
      ))}
    </Stack>
  );
}

Person.propTypes = { person: PropTypes.object.isRequired, unfolded: PropTypes.bool };

function Arguments({ plan }) {
  const people = useMemo(() => peopleOf(plan), [plan]);
  // The participant filter (PO decision 2: ⑥ only); null = All.
  const [selected, setSelected] = useState(null);
  const shown = selected ? people.filter((p) => p.ref === selected) : people;
  const pitches = plan.product_pitch || [];

  return (
    <>
      {people.length > 1 && (
        <Stack direction="row" spacing={0.75} useFlexGap flexWrap="wrap">
          <ClickablePill
            label={L.ALL}
            active={selected === null}
            pressed={selected === null}
            onClick={() => setSelected(null)}
          />
          {people.map((p) => (
            <ClickablePill
              key={p.ref}
              label={p.ref}
              active={selected === p.ref}
              pressed={selected === p.ref}
              onClick={() => setSelected(p.ref)}
            />
          ))}
        </Stack>
      )}
      <Stack spacing={1.5}>
        {shown.map((p) => <Person key={p.ref} person={p} unfolded={selected !== null} />)}
      </Stack>
      {pitches.length > 0 && (
        <GamePlanFold label={L.PRODUCT_PITCH}>
          <Stack spacing={1}>
            {pitches.map((p, i) => (
              <LabeledValue key={i} label={p.product} value={p.pitch} dense />
            ))}
          </Stack>
        </GamePlanFold>
      )}
    </>
  );
}

Arguments.propTypes = { plan: PropTypes.object.isRequired };

export default function GamePlanView({ plan }) {
  return (
    <Stack spacing={2}>
      <Block testId="game-plan-block-before" title={L.BLOCK_BEFORE}>
        <GamePlanSection index={1} title={L.SECTION_CONTEXT}>
          <Context context={plan.context} diagnostic={plan.campaign_diagnostic} />
        </GamePlanSection>
        <GamePlanSection index={2} title={L.SECTION_OBJECTIVE}>
          <Objective objective={plan.objective} />
        </GamePlanSection>
        <GamePlanSection index={3} title={L.SECTION_EXPECTATIONS}>
          {(plan.expectations || []).map((e, i) => (
            <Item key={i} details={[e.how, e.why]}>{e.point}</Item>
          ))}
        </GamePlanSection>
      </Block>

      <Block testId="game-plan-block-meeting" title={L.BLOCK_MEETING}>
        <GamePlanSection index={4} title={L.SECTION_OPENING}>
          <Opening opening={plan.opening} />
        </GamePlanSection>
        <GamePlanSection index={5} title={L.SECTION_DISCOVERY}>
          {(plan.discovery || []).map((q, i) => (
            <Item key={i} details={[q.question]}>{q.info}</Item>
          ))}
        </GamePlanSection>
        {/* ⑥ Arguments — per participant, filtered by the pills (unchanged) */}
        <GamePlanSection index={6} title={L.SECTION_ARGUMENTS}>
          <Arguments plan={plan} />
        </GamePlanSection>
      </Block>
    </Stack>
  );
}

GamePlanView.propTypes = {
  /** The snapshot's brief: a Game Plan v3 (schema_version 3), its homonyms
   *  already shown by name (gamePlanDisplayBrief). */
  plan: PropTypes.shape({
    context: PropTypes.shape({
      deal_stake: PropTypes.string,
      step_stake: PropTypes.string,
      to_validate: PropTypes.string,
    }),
    campaign_diagnostic: PropTypes.object,
    objective: PropTypes.shape({
      plans: PropTypes.array,
      bring_back: PropTypes.array,
      close: PropTypes.object,
    }),
    expectations: PropTypes.array,
    opening: PropTypes.object,
    discovery: PropTypes.array,
    argumentation: PropTypes.array,
    participants: PropTypes.array,
    product_pitch: PropTypes.array,
  }).isRequired,
};
