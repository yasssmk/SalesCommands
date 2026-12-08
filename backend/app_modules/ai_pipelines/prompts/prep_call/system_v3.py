# app_modules/ai_pipelines/prompts/prep_call/system_v3.py
"""
System prompt v3 of the Game Plan (the PLAN only) — refonte v3, R3.

Built on the v2.3 frame (system_v2_3.py, unchanged): the same intro, the
same INTERNAL reasoning frame (REASONING_FRAME), the same hard rules, with:
  * the close of B2 (CLOSE_RULE_V3) in place of v2.2's next-step rule: it
    ALWAYS pushes toward a next meeting — CONFIRM a planned one, else
    SCHEDULE one, from the next step of their buying process; never the
    type nor the content of the meeting;
  * the readability rule of v3: every item one short line (the context is
    three lines in v3, no longer 2 to 3 sentences).

The AI message keeps the v2.3 system prompt (MESSAGE_SYSTEM_PROMPT there).
"""

from app_modules.ai_pipelines.constants import PREP_CALL_LINE_MAX_WORDS
from app_modules.ai_pipelines.services.prep_call.rhetoric_guide import (
    CLOSE_RULE_V3,
    NEXT_STEP_RULE,
    OPENING_TIME_RULE,
    PLAIN_LANGUAGE_RULE,
    readability_rule_v3,
)

from ..output_language import OUTPUT_LANGUAGE_RULE
from .system_v2 import _PLAN_INTRO, _system_prompt
from .system_v2_2 import _COMMON
from .system_v2_3 import REASONING_FRAME


__all__ = ['SYSTEM_PROMPT', 'SYSTEM_PROMPT_VERSION']

SYSTEM_PROMPT_VERSION = 'v3'

_PLAN_RULES_V3 = (
    *(CLOSE_RULE_V3 if rule is NEXT_STEP_RULE else rule for rule in _COMMON),
    OPENING_TIME_RULE,
    readability_rule_v3(PREP_CALL_LINE_MAX_WORDS),
    PLAIN_LANGUAGE_RULE,
)

SYSTEM_PROMPT = _system_prompt(_PLAN_INTRO, OUTPUT_LANGUAGE_RULE, _PLAN_RULES_V3, REASONING_FRAME)
