# backend/tests/ai_pipelines/test_prep_call_plan_v3.py
"""
Refonte v3, R2 — the Game Plan v3's strict schema (prep_call_game_plan_v3,
PO proposal B2 validated, WITHOUT `ask`) and its server-side validation
(services/prep_call/plan_validator.py validate_plan_v3).

  * context {deal_stake, step_stake, to_validate}; campaign_diagnostic;
    objective {plans, bring_back [{item, kind}], close {agreement, planned
    [{activity, action, line}]}}; expectations [{point, how, why}]; opening
    {purpose, context, time, hook}; discovery [{info, question, kind,
    serves, basis}]; argumentation / participants / product_pitch as in v2;
  * the PO rules live in the fields' descriptions (the close ALWAYS pushes
    toward a next meeting: CONFIRM / SCHEDULE, never its type nor content;
    success a verifiable fact; expectations the prospect's; a hook without a
    figure nor a duration outside the pack; discovery <= 12, relevance first,
    in the order of the 3 objectives);
  * the validator: the bounds (expectations, discovery, planned) REFUSED like
    the v2 bound (PromptParseError, nothing written); planned.activity must
    designate an activity of the pack's planned_activities (its ref P1..Pn)
    — never guessed: dropped and traced; the last names still refused.

Before R2: only the v2 schema and validate_plan existed — a v3 answer was a
PromptParseError (no `context` text), and nothing tied the closing to the
cycle's agenda.

The pipeline does NOT switch to v3 before R3 (the prompts): held below.
Real path: the validator as the pipeline calls it (the R3 wiring will add
the POST repro).
"""

import copy
import json

import pytest

from app_modules.ai_pipelines.prompts.base import PromptParseError


# =============================================================================
# FIXTURES — a roster stub (ActivityRoster.participant_for_label), a pack
# =============================================================================

class _People:
    """ActivityRoster's resolution: the exact label -> the participant."""

    def __init__(self, *labels):
        self._by_label = {label: {'label': label, 'identity': f'id:{label}'} for label in labels}

    def participant_for_label(self, label):
        return self._by_label.get(label)


PEOPLE = _People('Marc (CFO)', 'Lea (Controller)')

PLANNED = [   # the pack's planned_activities (R1), nearest first
    {'id': 'a-demo', 'status': 'PLANNED', 'type': 'DEMO', 'date': '2026-12-12',
     'step': 'Evaluation', 'description': 'The full demo.'},
    {'id': 'a-review', 'status': 'ON_HOLD', 'type': 'MEETING', 'date': '2026-12-20',
     'step': 'Evaluation', 'description': 'Security review.'},
]

_PLAN = {
    'context': {
        'deal_stake': 'Cut the month-end close from ten to five days.',
        'step_stake': 'Evaluation: prove the matching on their own data.',
        'to_validate': 'Marc validates the business case figures.',
    },
    'campaign_diagnostic': None,
    'objective': {
        'plans': [
            {'label': 'A', 'goal': 'Get the business case validated.',
             'success': 'Marc names the figures to present to the board.'},
            {'label': 'B', 'goal': 'Learn who signs.', 'success': 'The signer is named.'},
        ],
        'bring_back': [
            {'item': 'The board date.', 'kind': 'INFO'},
            {'item': 'The pilot scope.', 'kind': 'AGREEMENT'},
        ],
        'close': {
            'agreement': 'Agree that Marc validates the security review next.',
            'planned': [
                {'activity': 'PA1', 'action': 'CONFIRM', 'line': 'Confirm the demo still suits Marc.'},
            ],
        },
    },
    'expectations': [
        {'point': 'A clear cost of the close.', 'how': 'Show the five-day case.',
         'why': 'The board asked for it.'},
    ],
    'opening': {
        'purpose': 'Agree on the business case.',
        'context': 'Since the discovery call, Lea mapped the close.',
        'time': 'Confirm the time Marc has.',
        'hook': 'Ask what the board expects from the close.',
    },
    'discovery': [
        {'info': 'The signer', 'question': 'Who signs this?', 'kind': 'OPEN',
         'serves': 'WIN_DEAL', 'basis': 'The deal health misses the economic buyer.'},
    ],
    'argumentation': [
        {'ref': 'Marc (CFO)', 'arguments': [
            {'benefit': 'Less overtime.', 'advantage': 'Automated matching.',
             'feature': 'Reconciliation engine.'},
        ]},
    ],
    'product_pitch': [{'product': 'Close', 'pitch': 'Close in five days.'}],
    'participants': [{'ref': 'Marc (CFO)', 'angle': 'Numbers first.'}],
}


def _answer(**overrides):
    answer = copy.deepcopy(_PLAN)
    answer.update(copy.deepcopy(overrides))
    return answer


def _with(path, value):
    """The answer with ONE nested field replaced (path: 'a.b.c')."""
    answer = _answer()
    *parents, last = path.split('.')
    node = answer
    for key in parents:
        node = node[int(key)] if isinstance(node, list) else node[key]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value
    return answer


def _without(path):
    answer = _answer()
    *parents, last = path.split('.')
    node = answer
    for key in parents:
        node = node[int(key)] if isinstance(node, list) else node[key]
    del node[last]
    return answer


def _validate(answer, *, people=PEOPLE, last_names=frozenset(), has_campaign=False, planned=PLANNED):
    from app_modules.ai_pipelines.services.prep_call.plan_validator import validate_plan_v3
    return validate_plan_v3(
        answer, people=people, last_names=last_names,
        has_campaign=has_campaign, planned_activities=planned,
    )


# =============================================================================
# THE CONSTANTS and THE SCHEMA
# =============================================================================

def test_the_v3_constants():
    from app_modules.ai_pipelines import constants
    assert constants.PREP_CALL_SCHEMA_V3 == 3
    assert constants.PREP_CALL_SCHEMA_V2 == 2                    # kept: the v2 snapshots
    assert constants.PREP_CALL_DISCOVERY_MAX == 12
    assert constants.PREP_CALL_CLOSE_PLANNED_MAX == constants.PREP_CALL_PLANNED_ACTIVITIES_MAX
    assert constants.PREP_CALL_EXPECTATIONS_MAX >= 1


def _schema():
    from app_modules.ai_pipelines.prompts.prep_call.game_plan_v3 import PREP_CALL_GAME_PLAN_V3_SCHEMA
    return PREP_CALL_GAME_PLAN_V3_SCHEMA


def _props(*path):
    node = _schema()['schema']
    for key in path:
        node = node['items'] if key == '[]' else node['properties'][key]
    return node


def test_the_v3_schema_keys():
    schema = _schema()
    assert schema['name'] == 'prep_call_game_plan_v3'
    root = schema['schema']
    assert root['additionalProperties'] is False
    assert set(root['required']) == set(root['properties']) == {
        'context', 'campaign_diagnostic', 'objective', 'expectations', 'opening',
        'discovery', 'argumentation', 'participants', 'product_pitch',
    }
    assert set(_props('context')['required']) == {'deal_stake', 'step_stake', 'to_validate'}
    assert set(_props('objective')['required']) == {'plans', 'bring_back', 'close'}
    assert set(_props('objective', 'plans', '[]')['required']) == {'label', 'goal', 'success'}
    assert set(_props('objective', 'bring_back', '[]')['required']) == {'item', 'kind'}
    assert set(_props('objective', 'close')['required']) == {'agreement', 'planned'}
    assert set(_props('objective', 'close', 'planned', '[]')['required']) == {'activity', 'action', 'line'}
    assert set(_props('expectations', '[]')['required']) == {'point', 'how', 'why'}
    assert set(_props('opening')['required']) == {'purpose', 'context', 'time', 'hook'}
    assert set(_props('discovery', '[]')['required']) == {'info', 'question', 'kind', 'serves', 'basis'}


def test_no_ask_anywhere_in_the_schema():
    assert '"ask"' not in json.dumps(_schema())


def test_the_enums():
    assert _props('objective', 'bring_back', '[]', 'kind')['enum'] == ['INFO', 'AGREEMENT']
    assert _props('objective', 'close', 'planned', '[]', 'action')['enum'] == ['CONFIRM', 'SCHEDULE']
    assert _props('discovery', '[]', 'kind')['enum'] == ['OPEN', 'CLOSED', 'REVALIDATE']
    assert _props('discovery', '[]', 'serves')['enum'] == ['WIN_DEAL', 'VALIDATE_STEP', 'NEXT_STEPS']
    assert _props('objective', 'plans', '[]', 'label')['enum'] == ['A', 'B', 'C']


def test_the_unchanged_sections_are_the_v2_ones():
    from app_modules.ai_pipelines.prompts.prep_call import PREP_CALL_OUTLINE_SCHEMA
    v2 = PREP_CALL_OUTLINE_SCHEMA['schema']['properties']
    for key in ('argumentation', 'participants', 'product_pitch', 'campaign_diagnostic'):
        assert _props(key) == v2[key], key


def _description(*path):
    return _props(*path).get('description', '')


def test_the_po_rules_are_in_the_descriptions():
    close = _description('objective', 'close') + _description('objective', 'close', 'planned')
    for word in ('ALWAYS', 'next meeting', 'CONFIRM', 'SCHEDULE', 'next step of their',
                 'never its type'):
        assert word in close, word
    assert 'verifiable fact' in _description('objective', 'plans', '[]', 'success')
    assert 'PROSPECT' in _description('expectations')
    hook = _description('opening', 'hook')
    assert 'figure' in hook and 'duration' in hook
    discovery = _description('discovery')
    assert 'At most 12' in discovery and 'relevance first' in discovery
    assert discovery.index('WIN_DEAL') < discovery.index('VALIDATE_STEP') < discovery.index('NEXT_STEPS')
    assert 'PLANNED ACTIVITIES' in _description('objective', 'close', 'planned', '[]', 'activity')


def test_the_pipeline_stays_on_v2_until_r3():
    from app_modules.ai_pipelines.constants import PrepCallOutputKind
    from app_modules.ai_pipelines.pipelines.prep_call import _OUTPUTS
    from app_modules.ai_pipelines.prompts.prep_call import PREP_CALL_OUTLINE_SCHEMA
    assert _OUTPUTS[PrepCallOutputKind.PLAN]['schema'] is PREP_CALL_OUTLINE_SCHEMA


# =============================================================================
# THE REPRO — a valid v3 answer is accepted
# =============================================================================

def test_a_valid_v3_answer_is_accepted():
    plan, counts = _validate(_answer())

    assert plan['context'] == _PLAN['context']
    assert plan['objective']['close']['planned'] == [{
        'activity': 'PA1', 'activity_id': 'a-demo', 'action': 'CONFIRM',
        'line': 'Confirm the demo still suits Marc.',
    }]
    assert [p['ref'] for p in plan['participants']] == ['Marc (CFO)']
    assert all(not v for v in counts.values()), counts


def test_the_v2_validator_is_unchanged():
    from app_modules.ai_pipelines.services.prep_call.plan_validator import validate_plan
    with pytest.raises(PromptParseError):          # a v3 answer is not a v2 one
        validate_plan(_answer(), people=PEOPLE, last_names=frozenset(), has_campaign=False)


# =============================================================================
# THE STRUCTURE — refused (PromptParseError)
# =============================================================================

@pytest.mark.parametrize('answer', [
    _with('context', 'A text, the v2 shape.'),
    _without('context.to_validate'),
    _without('campaign_diagnostic'),
    _with('campaign_diagnostic', {'reading': 'x'}),
    _with('objective.plans', []),
    _with('objective.plans', [{'label': 'B', 'goal': 'x', 'success': 'y'}]),
    _without('objective.plans.0.success'),
    _with('objective.bring_back.0.kind', 'PROMISE'),
    _without('objective.close.agreement'),
    _with('objective.close.planned.0.action', 'BOOK'),
    _with('objective.close.planned.0.activity', 3),
    _without('objective.close.planned.0.activity'),
    _without('objective.close.planned.0.line'),
    _without('expectations.0.why'),
    _without('opening.hook'),
    _with('discovery.0.kind', 'LEADING'),
    _with('discovery.0.serves', 'RAPPORT'),
    _without('discovery.0.basis'),
    _with('discovery', {'missing_info': []}),          # the v2 shape
    _without('argumentation'),
    _with('argumentation.0.arguments', [{'benefit': 'x'}]),
    _without('participants.0.angle'),
    _without('product_pitch.0.pitch'),
])
def test_a_broken_structure_is_refused(answer):
    with pytest.raises(PromptParseError):
        _validate(answer)


# =============================================================================
# THE BOUNDS — expectations, discovery, planned: refused beyond, accepted at
# =============================================================================

def _question(n, serves='WIN_DEAL'):
    return {'info': f'Info {n}', 'question': f'Question {n}?', 'kind': 'OPEN',
            'serves': serves, 'basis': f'Basis {n}'}


def _expectation(n):
    return {'point': f'Point {n}', 'how': f'How {n}', 'why': f'Why {n}'}


def _schedule(n):
    return {'activity': None, 'action': 'SCHEDULE', 'line': f'Book meeting {n}.'}


def _bounds():
    from app_modules.ai_pipelines import constants
    return {
        'discovery': (constants.PREP_CALL_DISCOVERY_MAX, _question),
        'expectations': (constants.PREP_CALL_EXPECTATIONS_MAX, _expectation),
        'objective.close.planned': (constants.PREP_CALL_CLOSE_PLANNED_MAX, _schedule),
    }


@pytest.mark.parametrize('path', ['discovery', 'expectations', 'objective.close.planned'])
def test_a_bound_is_refused_beyond_accepted_at(path):
    bound, make = _bounds()[path]

    _validate(_with(path, [make(n) for n in range(bound)]))            # at: accepted
    with pytest.raises(PromptParseError, match=path.split('.')[-1]):
        _validate(_with(path, [make(n) for n in range(bound + 1)]))


# =============================================================================
# planned.activity — an activity of the pack, never guessed
# =============================================================================

def _planned(*entries):
    return _with('objective.close.planned', list(entries))


def _confirm(ref, line='Confirm it.'):
    return {'activity': ref, 'action': 'CONFIRM', 'line': line}


def test_an_activity_ref_can_never_be_a_roster_label():
    """The activities' refs and the people's labels live in the same prompt:
    a homonym is "P1 Marc (Finance)" / "P1 Marc" (LLM_PERSON_REF_FORMAT P),
    a step S{order}, a plan A / B / C — an activity ref is none of them
    (the S1/S2 collision of sprint 1)."""
    import re
    from app_modules.ai_pipelines.constants import (
        LLM_PERSON_REF_FORMAT,
        NEXT_STEPS_STEP_REF_FORMAT,
        PREP_CALL_PLAN_LABELS,
        PREP_CALL_PLANNED_ACTIVITIES_MAX,
    )
    from app_modules.ai_pipelines.prompts.prep_call.game_plan_v3 import planned_activity_refs
    from app_modules.ai_pipelines.services.llm_people import LLMPeopleRoster

    roster = LLMPeopleRoster()                 # homonyms, with and without a department
    for n in range(PREP_CALL_PLANNED_ACTIVITIES_MAX + 2):
        roster.add(f'Marc Person{n}', department='Finance' if n % 2 else None)
    roster.add('Lea Martin')
    labels = {label for _identity, label, _dept in roster.entries()}
    assert 'P1 Marc' in labels and 'P2 Marc (Finance)' in labels     # the homonym labels

    refs = set(planned_activity_refs([{'id': str(n)} for n in range(PREP_CALL_PLANNED_ACTIVITIES_MAX)]))

    assert len(refs) == PREP_CALL_PLANNED_ACTIVITIES_MAX
    assert refs.isdisjoint(labels)
    assert not any(label.split()[0] in refs for label in labels)     # nor a label's ref
    shapes = [LLM_PERSON_REF_FORMAT, NEXT_STEPS_STEP_REF_FORMAT]
    for ref in refs:
        for fmt in shapes:
            assert not re.fullmatch(re.escape(fmt).replace(r'\{index\}', r'\d+')
                                    .replace(r'\{order\}', r'\d+'), ref), (ref, fmt)
        assert ref not in PREP_CALL_PLAN_LABELS


def test_a_person_ref_never_designates_an_activity():
    plan, counts = _validate(_planned(_confirm('P1'), _confirm('PA2')))

    assert [p['activity_id'] for p in plan['objective']['close']['planned']] == ['a-review']
    assert counts['unknown_planned_refs'] == ['P1']


def test_each_planned_activity_has_its_ref_in_pack_order():
    from app_modules.ai_pipelines.prompts.prep_call.game_plan_v3 import planned_activity_refs
    assert {ref: a['id'] for ref, a in planned_activity_refs(PLANNED).items()} == {
        'PA1': 'a-demo', 'PA2': 'a-review',
    }


@pytest.mark.parametrize('ref', ['PA3', 'pa1', 'P1', 'a-demo', 'The demo', ''])
def test_an_unknown_activity_is_dropped_and_traced(ref):
    plan, counts = _validate(_planned(_confirm(ref), _confirm('PA2', 'Revalidate the review.')))

    assert [p['activity_id'] for p in plan['objective']['close']['planned']] == ['a-review']
    assert counts['unknown_planned_refs'] == [ref]


def test_no_planned_activity_in_the_pack_every_confirm_is_dropped():
    plan, counts = _validate(_answer(), planned=[])

    assert plan['objective']['close']['planned'] == []
    assert counts['unknown_planned_refs'] == ['PA1']


def test_a_confirm_without_activity_is_dropped_and_traced():
    plan, counts = _validate(_planned(_confirm(None), _schedule(1)))

    assert plan['objective']['close']['planned'] == [{**_schedule(1), 'activity_id': None}]
    assert counts['unknown_planned_refs'] == [None]


def test_a_schedule_naming_a_planned_activity_is_dropped_and_traced():
    entry = {'activity': 'PA1', 'action': 'SCHEDULE', 'line': 'Book the demo.'}
    plan, counts = _validate(_planned(entry, _confirm('PA2')))

    assert [p['activity'] for p in plan['objective']['close']['planned']] == ['PA2']
    assert counts['inconsistent_planned_refs'] == ['PA1']


def test_the_same_activity_twice_is_ambiguous_both_dropped():
    plan, counts = _validate(_planned(_confirm('PA1'), _confirm('PA1', 'Again.'), _confirm('PA2')))

    assert [p['activity'] for p in plan['objective']['close']['planned']] == ['PA2']
    assert counts['ambiguous_planned_refs'] == ['PA1', 'PA1']


# =============================================================================
# THE REFUSAL and THE REFS kept from v2
# =============================================================================

@pytest.mark.parametrize('path', [
    'context.deal_stake', 'objective.close.agreement', 'opening.hook', 'discovery.0.basis',
    'objective.close.planned.0.line', 'expectations.0.why',
])
def test_a_last_name_is_refused_anywhere(path):
    answer = _with(path, 'Ask Dupont for the figures.')

    with pytest.raises(PromptParseError, match='last name'):
        _validate(answer, last_names=frozenset({'dupont'}))


def test_an_unknown_participant_ref_is_dropped_and_traced():
    answer = _answer(participants=[{'ref': 'Marc (CFO)', 'angle': 'x'}, {'ref': 'Nadia', 'angle': 'y'}])

    plan, counts = _validate(answer)

    assert [p['ref'] for p in plan['participants']] == ['Marc (CFO)']
    assert counts['unknown_refs'] == ['Nadia']


def test_campaign_diagnostic_is_null_without_a_campaign():
    answer = _answer(campaign_diagnostic={'reading': 'Three touches, no reply.', 'next_move': 'Call.'})

    assert _validate(answer)[0]['campaign_diagnostic'] is None
    assert _validate(answer, has_campaign=True)[0]['campaign_diagnostic'] == answer['campaign_diagnostic']


def test_the_questions_are_ordered_by_the_objective_served():
    answer = _with('discovery', [
        _question(1, 'NEXT_STEPS'), _question(2, 'WIN_DEAL'),
        _question(3, 'VALIDATE_STEP'), _question(4, 'WIN_DEAL'),
    ])

    plan, _counts = _validate(answer)

    assert [q['info'] for q in plan['discovery']] == ['Info 2', 'Info 4', 'Info 3', 'Info 1']
