# app_modules/ai_pipelines/prompts/prep_call/system_v3_2.py
"""
System prompt v3.2 of the Game Plan (the PLAN only) — refonte v3, R3c (PO,
after the real v3.1 relaunch). system_v3_1 is kept, unchanged: it documents
what produced the v3.1 runs.

v3.1, with (services/prep_call/rhetoric_guide.py):
  * readability_rule_v3_2 — the action verb back on every action item, the
    close's agreement included; ONLY a discovery question and an
    expectation are exempt (v3.1's exemption had reached the agreement:
    « Raj validates the business case… », a statement, not what to get);
  * AGREEMENT_RULE_V3_2 — the close's agreement is what the rep must GET;
  * signature_discovery_rule_v3_2 — at a quote or closing meeting, only the
    questions that unlock the signature (usually 3 to 5).
"""

from app_modules.ai_pipelines.constants import (
    PREP_CALL_DISCOVERY_SIGNATURE_RANGE,
    PREP_CALL_LINE_MAX_WORDS,
)
from app_modules.ai_pipelines.services.prep_call.rhetoric_guide import (
    AGREEMENT_RULE_V3_2,
    readability_rule_v3_1,
    readability_rule_v3_2,
    signature_discovery_rule_v3_2,
)

from ..output_language import OUTPUT_LANGUAGE_RULE
from .system_v2 import _PLAN_INTRO, _system_prompt
from .system_v2_3 import REASONING_FRAME
from .system_v3_1 import _PLAN_RULES_V3_1


__all__ = ['SYSTEM_PROMPT', 'SYSTEM_PROMPT_VERSION']

SYSTEM_PROMPT_VERSION = 'v3.2'

_V3_1_READABILITY = readability_rule_v3_1(PREP_CALL_LINE_MAX_WORDS)

_PLAN_RULES_V3_2 = (
    *(readability_rule_v3_2(PREP_CALL_LINE_MAX_WORDS) if rule == _V3_1_READABILITY else rule
      for rule in _PLAN_RULES_V3_1),
    AGREEMENT_RULE_V3_2,
    signature_discovery_rule_v3_2(*PREP_CALL_DISCOVERY_SIGNATURE_RANGE),
)

SYSTEM_PROMPT = _system_prompt(_PLAN_INTRO, OUTPUT_LANGUAGE_RULE, _PLAN_RULES_V3_2, REASONING_FRAME)
