# app_modules/ai_pipelines/prompts/prep_call/game_plan_v3.py
"""
The strict response schema of the Game Plan v3 — refonte v3, R2 (PO
proposal B2, validated WITHOUT the `ask` field).

  context              {deal_stake, step_stake, to_validate}
  campaign_diagnostic  {reading, next_move} | null
  objective            {plans [{label, goal, success}],
                        bring_back [{item, kind INFO|AGREEMENT}],
                        close {agreement, planned [{activity, action CONFIRM|SCHEDULE, line}]}}
  expectations         [{point, how, why}]
  opening              {purpose, context, time, hook}
  discovery            [{info, question, kind OPEN|CLOSED|REVALIDATE,
                         serves WIN_DEAL|VALIDATE_STEP|NEXT_STEPS, basis}]
  argumentation / participants / product_pitch — the v2 ones, unchanged.

The PO rules are carried by the fields' descriptions (the LLM reads them
with the schema); the request layer (R3) repeats them. `serves` and `basis`
are server side: in the snapshot, read by the evaluation, not shown.

Validated server side by services/prep_call/plan_validator.py
validate_plan_v3. The pipeline sends it from R3 (the prompts v3); until then
it still sends PREP_CALL_OUTLINE_SCHEMA (v2.1), and the v2 schema stays to
read the v2 snapshots.
"""

from app_modules.ai_pipelines.constants import (
    PREP_CALL_BRING_BACK_KINDS,
    PREP_CALL_CLOSE_ACTIONS,
    PREP_CALL_CLOSE_PLANNED_MAX,
    PREP_CALL_DISCOVERY_KINDS,
    PREP_CALL_DISCOVERY_MAX,
    PREP_CALL_DISCOVERY_SERVES,
    PREP_CALL_EXPECTATIONS_MAX,
    PREP_CALL_LINE_MAX_WORDS,
    PREP_CALL_PLAN_LABELS,
    PREP_CALL_PLANNED_REF_FORMAT,
)

from ..deal_health.diagnostic_v2 import _arr, _obj  # the strict-schema helpers
from .outline_v2 import PREP_CALL_OUTLINE_SCHEMA as _V2_SCHEMA


__all__ = [
    'PREP_CALL_GAME_PLAN_V3_SCHEMA',
    'planned_activity_refs',
]

_LINE = f'One short line, at most {PREP_CALL_LINE_MAX_WORDS} words.'


def _text(description):
    return {'type': 'string', 'description': description}


def _enum(values, description):
    return {'type': 'string', 'enum': list(values), 'description': description}


def _described(schema, description):
    return {**schema, 'description': description}


def _nullable_text(description):
    return {'anyOf': [{'type': 'string'}, {'type': 'null'}], 'description': description}


def planned_activity_refs(planned_activities):
    """
    The ref of each planned activity of the pack, in the pack's order (the
    nearest first): {'PA1': entry, 'PA2': entry, ...}
    (PREP_CALL_PLANNED_REF_FORMAT). The prompt shows the ref (R3); the
    validator resolves close.planned.activity against it.

    Args:
        planned_activities: the pack's planned_activities (R1).

    Returns:
        dict ref -> the pack's entry.
    """
    return {
        PREP_CALL_PLANNED_REF_FORMAT.format(index=index): entry
        for index, entry in enumerate(planned_activities or [], start=1)
    }


_V2 = _V2_SCHEMA['schema']['properties']

_SERVES_ORDER = ', then '.join(PREP_CALL_DISCOVERY_SERVES)

PREP_CALL_GAME_PLAN_V3_SCHEMA = {
    'name': 'prep_call_game_plan_v3',
    'schema': _obj({
        'context': _obj({
            'deal_stake': _text(f'What winning this deal changes for them. {_LINE}'),
            'step_stake': _text(f'What the current step of their buying process must settle. {_LINE}'),
            'to_validate': _text(f'What must be validated in this conversation, and by whom. {_LINE}'),
        }),
        'campaign_diagnostic': _V2['campaign_diagnostic'],
        'objective': _obj({
            'plans': _arr(_obj({
                'label': {'type': 'string', 'enum': list(PREP_CALL_PLAN_LABELS)},
                'goal': _text(f'What to OBTAIN in this conversation. {_LINE}'),
                'success': _text(
                    'A verifiable fact that proves the goal is reached (e.g. "Marc names who runs '
                    'the security review"), never a vague state (e.g. "Scope agreed"). '
                    f'{_LINE}'
                ),
            })),
            'bring_back': _arr(_obj({
                'item': _text(f'What the rep leaves the conversation with. {_LINE}'),
                'kind': _enum(PREP_CALL_BRING_BACK_KINDS,
                              'INFO: a piece of information to get; AGREEMENT: a point of agreement.'),
            })),
            'close': _described(_obj({
                'agreement': _text(
                    'The agreement to get on the next step of their buying process: what must be '
                    f'validated, and by whom. {_LINE}'
                ),
                'planned': _described(
                    _arr(_obj({
                        'activity': _nullable_text(
                            'CONFIRM: the ref of the planned activity, exactly as given in PLANNED '
                            'ACTIVITIES (PA1, PA2...). SCHEDULE: null. Never invented.'
                        ),
                        'action': _enum(
                            PREP_CALL_CLOSE_ACTIONS,
                            'CONFIRM a meeting already planned; SCHEDULE the next one when none is.',
                        ),
                        'line': _text(
                            'What to say to confirm it or to book the meeting ("Book the meeting with '
                            'Marc"). Never the type nor the content of the meeting. '
                            f'{_LINE}'
                        ),
                    })),
                    'The next meeting to lock in before the end of the conversation: CONFIRM each '
                    'activity of PLANNED ACTIVITIES that still holds, else SCHEDULE one, starting from '
                    'the next step of their buying process. '
                    f'At most {PREP_CALL_CLOSE_PLANNED_MAX}.',
                ),
            }), (
                'The close ALWAYS pushes toward a next meeting: CONFIRM the one already planned, '
                'else SCHEDULE one, from the next step of their buying process. It may say "book '
                'the meeting"; never its type nor its content.'
            )),
        }),
        'expectations': _described(
            _arr(_obj({
                'point': _text(f'What they expect. {_LINE}'),
                'how': _text(f'How the rep answers it in this conversation. {_LINE}'),
                'why': _text(f'Why they expect it, from the input. {_LINE}'),
            })),
            'What the PROSPECT expects from this conversation — their side, never ours. '
            f'[] if nothing in the input says it. At most {PREP_CALL_EXPECTATIONS_MAX}.',
        ),
        'opening': _obj({
            'purpose': _text(f'The purpose of the conversation, announced. {_LINE}'),
            'context': _text(f'Where things stand since the last exchange. {_LINE}'),
            'time': _text(f'Confirm the time the person has. No invented duration. {_LINE}'),
            'hook': _text(
                'The opening hook. No figure nor duration that is not in the input. '
                f'{_LINE}'
            ),
        }),
        'discovery': _described(
            _arr(_obj({
                'info': _text(f'The information to get. {_LINE}'),
                'question': _text(f'The exact question to ask. {_LINE}'),
                'kind': _enum(
                    PREP_CALL_DISCOVERY_KINDS,
                    'OPEN: an open question; CLOSED: a yes / no or a choice; REVALIDATE: '
                    'reconfirm something already known.',
                ),
                'serves': _enum(
                    PREP_CALL_DISCOVERY_SERVES,
                    'The objective the question serves: win the deal, validate the current step, '
                    'set the next steps.',
                ),
                'basis': _text(
                    'What in the input justifies the question: a gap of the deal health, a '
                    "criterion of the step, a next step."
                ),
            })),
            f'At most {PREP_CALL_DISCOVERY_MAX} questions: as many as THIS meeting and THIS step '
            'need — relevance first, never filler. In the order of the objectives they serve: '
            f'{_SERVES_ORDER}.',
        ),
        # Unchanged (B2): the v2 sections, as is.
        'argumentation': _V2['argumentation'],
        'participants': _V2['participants'],
        'product_pitch': _V2['product_pitch'],
    }),
}
