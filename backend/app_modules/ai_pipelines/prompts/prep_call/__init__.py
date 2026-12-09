# app_modules/ai_pipelines/prompts/prep_call/__init__.py
"""
Prompt package of the Game Plan (prep call).

v2 (sprint 2 Game Plan, G10) — what the pipeline sends:
  * system_v2_1 (G13d; v2 kept in system_v2) — the account executive's
    posture, the hard rules (v2.1: no invented slot, no claimed action), the
    deal health v2's output-language rule;
  * context_v2 — the input pack v2, section by section;
  * outline_v2 — the task, the field rules, the strict schema
    PREP_CALL_OUTLINE_SCHEMA;
  * message_v2 (G11) — the AI message: one per recipient, in its language,
    the strict schema PREP_CALL_MESSAGE_SCHEMA (with MESSAGE_SYSTEM_PROMPT).

v1 (system.py, context.py, brief_v1.py, guide_v1.py) is kept, frozen: it
documents what produced the v1 snapshots (schema_version 1), which stay
readable. The pipeline no longer imports it.

Versioning: each layer carries its own version constant, captured in
AIPipelineRun.prompt_versions.

v3 (refonte v3, R3) — what the pipeline sends for a PLAN: system_v3 (the
v2.3 frame, the close of B2), context_v3 (v2 + the PLANNED ACTIVITIES by
their refs PA1..PAn), outline_v3 with the strict schema
PREP_CALL_GAME_PLAN_V3_SCHEMA (game_plan_v3.py). The AI message stays on
system_v2_3 / context_v2 / message_v2. The v2 plan modules are kept to
document (and read) the schema_version 2 snapshots.

v3.1 (refonte v3, R3b) — the wording of the PLAN: system_v3_1 and
outline_v3_1 (a success is the PROOF adding to its goal, a discovery
question is said as is, an expectation is the client's, no plan repeats the
close). system_v3 / outline_v3 are kept, unchanged; the context and the
schema stay v3.

v3.2 (refonte v3, R3c) — system_v3_2 and outline_v3_2: the close's
agreement is what the rep must GET (the action verb back on it; only a
discovery question and an expectation are exempt), and at a quote or
closing meeting the discovery keeps only what unlocks the signature
(usually 3 to 5). system_v3_1 / outline_v3_1 are kept, unchanged.
"""

# G13g: the system v2.3 (v2 / v2.1 / v2.2 kept, unchanged); G13f: the outline v2.1.
from .system_v2_3 import MESSAGE_SYSTEM_PROMPT, SYSTEM_PROMPT, SYSTEM_PROMPT_VERSION
from .message_v2 import (
    MESSAGE_PROMPT_VERSION,
    PREP_CALL_MESSAGE_SCHEMA,
    build_message_request,
)
from .context_v2 import build_context_layer, CONTEXT_VERSION
from .outline_v2_1 import (
    OUTLINE_PROMPT_VERSION,
    PREP_CALL_OUTLINE_SCHEMA,
    build_outline_request,
)
from . import context_v3, outline_v3, outline_v3_1, outline_v3_2, system_v3, system_v3_1, system_v3_2
from .game_plan_v3 import PREP_CALL_GAME_PLAN_V3_SCHEMA


__all__ = [
    'SYSTEM_PROMPT',
    'SYSTEM_PROMPT_VERSION',
    'build_context_layer',
    'CONTEXT_VERSION',
    'build_outline_request',
    'OUTLINE_PROMPT_VERSION',
    'PREP_CALL_OUTLINE_SCHEMA',
    'MESSAGE_SYSTEM_PROMPT',
    'build_message_request',
    'MESSAGE_PROMPT_VERSION',
    'PREP_CALL_MESSAGE_SCHEMA',
    'PREP_CALL_GAME_PLAN_V3_SCHEMA',
    'context_v3',
    'outline_v3',
    'outline_v3_1',
    'outline_v3_2',
    'system_v3',
    'system_v3_1',
    'system_v3_2',
]
