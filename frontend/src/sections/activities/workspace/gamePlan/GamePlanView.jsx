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
  GAME_PLAN_CONVICTION_KEYS,
  GAME_PLAN_LABELS as L,
  GAME_PLAN_PLAN_ROLES,
} from 'api/aiPipelines/prepCall';

// Section imports
import GamePlanSection, {
  GamePlanFold,
  GamePlanKeyLine,
} from 'sections/activities/workspace/gamePlan/GamePlanSection';

// ==============================|| GAME PLAN v2 — THE PLAN ||============================== //
//
// Sprint 2 Game Plan, U3 — the Game Plan v2 (output_kind PLAN, outline v2 /
// v2.1) read in the middle of a meeting (layout validated by the PO): the 7
// sections in the meeting's order, each one's key line first and its detail
// folded; the context, the plans A / B / C and the closing always open; the
// campaign diagnostic only when it exists; the participants' pills filter the
// arguments (⑥ only). No mode label (a single Game Plan mode since G10).

const folded = (n) => (n > 0 ? L.MORE(n) : null);

function Expectations({ items }) {
  const [first, ...rest] = items;
  if (!first) return null;
  return (
    <>
      <GamePlanKeyLine verb={L.THEY_EXPECT}>{first}</GamePlanKeyLine>
      {rest.length > 0 && (
        <GamePlanFold label={folded(rest.length)}>
          <Stack spacing={0.75}>
            {rest.map((item, i) => (
              <GamePlanKeyLine key={i} verb={L.THEY_EXPECT}>{item}</GamePlanKeyLine>
            ))}
          </Stack>
        </GamePlanFold>
      )}
    </>
  );
}

Expectations.propTypes = { items: PropTypes.arrayOf(PropTypes.string).isRequired };

function Opening({ opening }) {
  const details = [
    [L.TIME, opening.time],
    [L.THEIR_AGENDA, opening.client_agenda],
    [L.OUR_AGENDA, opening.our_agenda],
    [L.EXPECTED_OUTCOME, opening.expected_outcome],
  ].filter(([, value]) => value);
  return (
    <>
      <GamePlanKeyLine verb={L.SAY}>{opening.objective}</GamePlanKeyLine>
      {details.length > 0 && (
        <GamePlanFold label={L.DETAIL}>
          <Stack spacing={1}>
            {details.map(([label, value]) => (
              <LabeledValue key={label} label={label} value={value} dense />
            ))}
          </Stack>
        </GamePlanFold>
      )}
    </>
  );
}

Opening.propTypes = { opening: PropTypes.object.isRequired };

// The questions to ask: the missing information first, then the conviction
// checks (their reading as the note).
function discoveryQuestions(discovery) {
  const missing = (discovery?.missing_info || []).map((m) => ({
    question: m.question, note: m.item,
  }));
  const conviction = GAME_PLAN_CONVICTION_KEYS
    .map(([key, labelKey]) => {
      const check = discovery?.conviction?.[key];
      return check?.question
        ? { question: check.question, note: `${L[labelKey]} — ${check.reading}` }
        : null;
    })
    .filter(Boolean);
  return [...missing, ...conviction];
}

function Question({ question, note }) {
  const aq = useTheme().aphoriQ;
  return (
    <Box>
      <GamePlanKeyLine verb={L.ASK}>{question}</GamePlanKeyLine>
      {note && (
        <Typography variant="caption" sx={{ color: aq.text.muted, display: 'block' }}>
          {note}
        </Typography>
      )}
    </Box>
  );
}

Question.propTypes = { question: PropTypes.string.isRequired, note: PropTypes.string };

function Discovery({ discovery }) {
  const [first, ...rest] = discoveryQuestions(discovery);
  if (!first) return null;
  return (
    <>
      <Question {...first} />
      {rest.length > 0 && (
        <GamePlanFold label={folded(rest.length)}>
          <Stack spacing={1}>
            {rest.map((q, i) => <Question key={i} {...q} />)}
          </Stack>
        </GamePlanFold>
      )}
    </>
  );
}

Discovery.propTypes = { discovery: PropTypes.object };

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
  const theme = useTheme();
  const aq = theme.aphoriQ;
  const plans = plan.objective?.plans || [];
  const diagnostic = plan.campaign_diagnostic;
  const closing = plan.closing || {};

  return (
    <Stack spacing={3}>
      {/* ① Context — always open */}
      <GamePlanSection index={1} title={L.SECTION_CONTEXT}>
        <Typography variant="body2" color="text.primary">{plan.context}</Typography>
      </GamePlanSection>

      {/* The campaign diagnostic — a campaign activity only, when it exists */}
      {diagnostic && (
        <Surface level="level1" p={1.5} data-testid="game-plan-campaign-diagnostic">
          <Stack spacing={1}>
            <LabeledValue label={L.CAMPAIGN_DIAGNOSTIC} value={diagnostic.reading} />
            <LabeledValue label={L.NEXT_MOVE} value={diagnostic.next_move} />
          </Stack>
        </Surface>
      )}

      {/* ② Objective — the plans A / B / C, always open */}
      <GamePlanSection index={2} title={L.SECTION_OBJECTIVE}>
        {plans.map((p) => (
          <Stack key={p.label} direction="row" spacing={1} alignItems="baseline">
            <StatusPill
              label={p.label}
              colorText={`${GAME_PLAN_PLAN_ROLES[p.label] || 'secondary'}.main`}
              colorBg={`${GAME_PLAN_PLAN_ROLES[p.label] || 'secondary'}.lighter`}
            />
            <Box>
              <Typography variant="body2" color="text.primary">{p.goal}</Typography>
              {p.success_criteria && (
                <Typography variant="caption" sx={{ color: aq.text.muted, display: 'block' }}>
                  {`${L.SUCCESS}: ${p.success_criteria}`}
                </Typography>
              )}
            </Box>
          </Stack>
        ))}
      </GamePlanSection>

      {/* ③ Their expectations */}
      <GamePlanSection index={3} title={L.SECTION_EXPECTATIONS}>
        <Expectations items={plan.client_expectations || []} />
      </GamePlanSection>

      {/* ④ Opening */}
      <GamePlanSection index={4} title={L.SECTION_OPENING}>
        {plan.opening && <Opening opening={plan.opening} />}
      </GamePlanSection>

      {/* ⑤ Discovery */}
      <GamePlanSection index={5} title={L.SECTION_DISCOVERY}>
        <Discovery discovery={plan.discovery} />
      </GamePlanSection>

      {/* ⑥ Arguments — per participant, filtered by the pills */}
      <GamePlanSection index={6} title={L.SECTION_ARGUMENTS}>
        <Arguments plan={plan} />
      </GamePlanSection>

      {/* ⑦ Closing — always open, marked by the accent */}
      <Surface
        level="level1"
        p={1.5}
        sx={{ borderLeftWidth: aq.border.width.thick, borderLeftColor: aq.accent }}
      >
        <GamePlanSection index={7} title={L.SECTION_CLOSING}>
          <GamePlanKeyLine verb={L.GET}>{closing.keep_control}</GamePlanKeyLine>
          <LabeledValue label={L.NEXT_STEP} value={closing.next_step} dense />
          <LabeledValue label={L.WITH_WHOM} value={closing.with_whom} dense />
          <LabeledValue label={L.WHEN} value={closing.when} dense />
        </GamePlanSection>
      </Surface>
    </Stack>
  );
}

GamePlanView.propTypes = {
  /** The snapshot's brief: a Game Plan v2 (outline v2 / v2.1). */
  plan: PropTypes.shape({
    context: PropTypes.string,
    objective: PropTypes.shape({ plans: PropTypes.array }),
    client_expectations: PropTypes.arrayOf(PropTypes.string),
    opening: PropTypes.object,
    discovery: PropTypes.object,
    argumentation: PropTypes.array,
    closing: PropTypes.object,
    product_pitch: PropTypes.array,
    participants: PropTypes.array,
    campaign_diagnostic: PropTypes.object,
  }).isRequired,
};
