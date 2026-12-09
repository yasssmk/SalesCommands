# app_modules/ai_pipelines/prompts/prep_call/outline_v3_2.py
"""
Request layer v3.2 of the Game Plan — refonte v3, R3c (PO, after the real
v3.1 relaunch). outline_v3_1 is kept, unchanged: it documents what produced
the v3.1 runs.

v3.1's field rules, with (the system v3.2 carries the same rules,
system_v3_2.py):
  * objective.close's agreement — what the rep must GET, opening on an
    action verb, never a statement of fact;
  * discovery — at a quote or closing meeting, only the questions that
    unlock the signature (usually 3 to 5).
The task (outline_v2.TASK_HEADER) and the strict response schema (v3,
PREP_CALL_GAME_PLAN_V3_SCHEMA) are unchanged.
"""

from app_modules.ai_pipelines.constants import (
    PREP_CALL_ARGUMENTS_MAX,
    PREP_CALL_CLOSE_PLANNED_MAX,
    PREP_CALL_DISCOVERY_MAX,
    PREP_CALL_DISCOVERY_SERVES,
    PREP_CALL_DISCOVERY_SIGNATURE_RANGE,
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

OUTLINE_PROMPT_VERSION = 'v3.2'

_SIGNATURE_LOW, _SIGNATURE_HIGH = PREP_CALL_DISCOVERY_SIGNATURE_RANGE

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
   {len(PREP_CALL_PLAN_LABELS)} at most, labels {" / ".join(PREP_CALL_PLAN_LABELS)} in that order. A plan never repeats the close
   (confirming or booking the next meeting is the close's job).
   Each success is the concrete, observable PROOF that its goal is reached —
   a verifiable fact that ADDS information to the goal (a written
   commitment, a date in a calendar, a document received, a name given),
   never the goal's words. Goal "Obtain Victor's acceptance of the quote" ->
   success "Victor confirms in writing who signs the order".
   objective.bring_back: what the rep leaves with — INFO (a piece of
   information to get) or AGREEMENT (a point of agreement).
   objective.close: the close ALWAYS pushes toward a next meeting.
   agreement — what the rep must GET, opening on an action verb ("Get
   Raj's agreement on who validates the business case"), never a statement
   of fact ("Raj validates the business case..."): the agreement on the
   next step of their buying process — what must be validated, and by whom. planned — at most
   {PREP_CALL_CLOSE_PLANNED_MAX}: CONFIRM each activity of PLANNED ACTIVITIES that still holds
   (activity = its ref, exactly as written there, e.g. {_REF}); when none is
   planned, SCHEDULE the next meeting (activity = null), starting from the
   next step of their buying process. The line may say "book the meeting";
   never the type of the meeting nor its content.

4. expectations: what the CLIENT wants to validate, from their point of view
   — the PROSPECT's side, never an action of ours ("They want to be sure the
   quote covers all five clinics", never "Review the quote"): the point, how
   you answer it, why they expect it (from the input). [] if nothing in the
   input says it. At most {PREP_CALL_EXPECTATIONS_MAX}.

5. opening: purpose — the purpose you announce; context — where things
   stand since the last exchange; time — confirm the time the person has
   (a duration only when the input gives one); hook — the opening hook,
   with no figure nor duration that is not in the input.

6. discovery: at most {PREP_CALL_DISCOVERY_MAX} questions — as many as THIS meeting and THIS
   step need, relevance first, never filler. At a quote or closing meeting
   (an advanced step: need, budget and decision maker already validated):
   ONLY the questions that unlock the signature, usually {_SIGNATURE_LOW} to {_SIGNATURE_HIGH} — never
   ask again what is validated. Each: the info to get, the
   question — written exactly as the rep SAYS it to the client, a real
   natural question, never a prefix ("Ask:", "Ask Sarah:", "Victor,") and
   never a form wording ("Tell me which...", "Confirm whether...", "Name
   who...", "Describe...") —, its kind (OPEN, CLOSED, REVALIDATE: reconfirm
   what is already known), the objective it serves, the input that
   justifies it (basis). In the order of the objectives: {", then ".join(PREP_CALL_DISCOVERY_SERVES)}.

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
    The request layer v3.2: the task, the field rules.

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
