# app_modules/ai_pipelines/prompts/prep_call/outline_v3.py
"""
Request layer v3 of the Game Plan — refonte v3, R3 (PO proposal B2 and
decisions).

The task (outline_v2.TASK_HEADER, the same: the provider's stage marker),
the field rules of the v3 sections. The schema itself is sent as the strict
response schema (game_plan_v3.PREP_CALL_GAME_PLAN_V3_SCHEMA), its
descriptions carry the same rules.
"""

from app_modules.ai_pipelines.constants import (
    PREP_CALL_ARGUMENTS_MAX,
    PREP_CALL_CLOSE_PLANNED_MAX,
    PREP_CALL_DISCOVERY_MAX,
    PREP_CALL_DISCOVERY_SERVES,
    PREP_CALL_EXPECTATIONS_MAX,
    PREP_CALL_LINE_MAX_WORDS,
    PREP_CALL_PLAN_LABELS,
    PREP_CALL_PLANNED_REF_FORMAT,
)

from .game_plan_v3 import PREP_CALL_GAME_PLAN_V3_SCHEMA
from .outline_v2 import TASK_HEADER


__all__ = [
    'OUTLINE_PROMPT_VERSION',
    'PREP_CALL_GAME_PLAN_V3_SCHEMA',
    'TASK_HEADER',
    'build_outline_request',
]

OUTLINE_PROMPT_VERSION = 'v3'

_REF = PREP_CALL_PLANNED_REF_FORMAT.format(index=1)

_FIELD_RULES = f"""\
FIELD RULES (every item is ONE short line, at most {PREP_CALL_LINE_MAX_WORDS} words — the rep reads
it in the middle of the meeting):

1. context: deal_stake — what winning this deal changes for them;
   step_stake — what the current step of their buying process must settle;
   to_validate — what must be validated in this conversation, and by whom.

2. campaign_diagnostic: ONLY when a CAMPAIGN block is given — your reading
   of the sequence so far and the next move. Otherwise null.

3. objective.plans: plan A (what to OBTAIN), then B and C as fallbacks —
   {len(PREP_CALL_PLAN_LABELS)} at most, labels {" / ".join(PREP_CALL_PLAN_LABELS)} in that order. Each success is a
   verifiable fact ("Marc names who runs the security review"), never a
   vague state ("Scope agreed").
   objective.bring_back: what the rep leaves with — INFO (a piece of
   information to get) or AGREEMENT (a point of agreement).
   objective.close: the close ALWAYS pushes toward a next meeting.
   agreement — the agreement to get on the next step of their buying
   process: what must be validated, and by whom. planned — at most
   {PREP_CALL_CLOSE_PLANNED_MAX}: CONFIRM each activity of PLANNED ACTIVITIES that still holds
   (activity = its ref, exactly as written there, e.g. {_REF}); when none is
   planned, SCHEDULE the next meeting (activity = null), starting from the
   next step of their buying process. The line may say "book the meeting";
   never the type of the meeting nor its content.

4. expectations: what the PROSPECT expects from this conversation — their
   side, never ours: the point, how you answer it, why they expect it (from
   the input). [] if nothing in the input says it. At most {PREP_CALL_EXPECTATIONS_MAX}.

5. opening: purpose — the purpose you announce; context — where things
   stand since the last exchange; time — confirm the time the person has
   (a duration only when the input gives one); hook — the opening hook,
   with no figure nor duration that is not in the input.

6. discovery: at most {PREP_CALL_DISCOVERY_MAX} questions — as many as THIS meeting and THIS
   step need, relevance first, never filler. Each: the info to get, the
   exact question, its kind (OPEN, CLOSED, REVALIDATE: reconfirm what is
   already known), the objective it serves, the input that justifies it
   (basis). In the order of the objectives: {", then ".join(PREP_CALL_DISCOVERY_SERVES)}.

7. argumentation: for each participant (ref = their label, exactly as
   given in PARTICIPANTS), at most {PREP_CALL_ARGUMENTS_MAX} arguments, the strongest first:
   benefit (for them), advantage (versus their current way), feature (what
   makes it possible — only a capability the input gives).

8. participants: one entry per participant (ref = their label, exactly as
   given), with the angle to take with that person.

9. product_pitch: one short pitch per product of the deal, from its
   description and value proposition. [] without a product.
"""


def build_outline_request(input_pack):
    """
    The request layer v3: the task, the field rules.

    Args:
        input_pack: dict returned by PrepInputPackAssembler.build().

    Returns:
        str
    """
    sections = [TASK_HEADER]
    activity = input_pack.get('activity') or {}
    if activity.get('type'):
        sections.append(f"Conversation: {activity['type']} on {activity.get('date') or 'unscheduled'}.")
    sections.append(_FIELD_RULES)
    sections.append('Return ONLY the JSON object of the response schema.')
    return '\n\n'.join(sections)
