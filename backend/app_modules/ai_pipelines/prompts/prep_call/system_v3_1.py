# app_modules/ai_pipelines/prompts/prep_call/system_v3_1.py
"""
System prompt v3.1 of the Game Plan (the PLAN only) — refonte v3, R3b (PO,
after the real v3 matrix). system_v3 is kept, unchanged: it documents what
produced the v3 runs.

v3, with the wording of three sections and the optional fourth rule
(services/prep_call/rhetoric_guide.py):
  * SUCCESS_RULE_V3_1 — a plan's success is the observable PROOF that its
    goal is reached, adding information; never the goal's words;
  * QUESTION_RULE_V3_1 — a discovery question is written exactly as the rep
    says it: no prefix, no form wording;
  * EXPECTATION_RULE_V3_1 — an expectation is the client's, from their point
    of view, never an action of ours;
  * PLANS_NOT_CLOSE_RULE_V3_1 — no plan repeats the close;
and v3's readability rule without its forced action verb on a question or an
expectation (readability_rule_v3_1): it invited « Ask: … », « Review … ».
"""

from app_modules.ai_pipelines.constants import PREP_CALL_LINE_MAX_WORDS
from app_modules.ai_pipelines.services.prep_call.rhetoric_guide import (
    EXPECTATION_RULE_V3_1,
    PLANS_NOT_CLOSE_RULE_V3_1,
    QUESTION_RULE_V3_1,
    SUCCESS_RULE_V3_1,
    readability_rule_v3,
    readability_rule_v3_1,
)

from ..output_language import OUTPUT_LANGUAGE_RULE
from .system_v2 import _PLAN_INTRO, _system_prompt
from .system_v2_3 import REASONING_FRAME
from .system_v3 import _PLAN_RULES_V3


__all__ = ['SYSTEM_PROMPT', 'SYSTEM_PROMPT_VERSION']

SYSTEM_PROMPT_VERSION = 'v3.1'

_V3_READABILITY = readability_rule_v3(PREP_CALL_LINE_MAX_WORDS)

_PLAN_RULES_V3_1 = (
    *(readability_rule_v3_1(PREP_CALL_LINE_MAX_WORDS) if rule == _V3_READABILITY else rule
      for rule in _PLAN_RULES_V3),
    SUCCESS_RULE_V3_1,
    QUESTION_RULE_V3_1,
    EXPECTATION_RULE_V3_1,
    PLANS_NOT_CLOSE_RULE_V3_1,
)

SYSTEM_PROMPT = _system_prompt(_PLAN_INTRO, OUTPUT_LANGUAGE_RULE, _PLAN_RULES_V3_1, REASONING_FRAME)
