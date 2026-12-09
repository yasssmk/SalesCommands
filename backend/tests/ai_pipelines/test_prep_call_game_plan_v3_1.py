"""
Refonte v3, R3b — the Game Plan's wording, v3.1 (PO, after the real v3
matrix): the system and the outline v3.1 — the v3 ones kept, versioned —
with three rules (and the optional fourth):
  * a plan's success is the concrete, observable PROOF that its goal is
    reached, and it ADDS information to the goal — never the goal's words;
  * a discovery question is written exactly as the rep SAYS it — never a
    prefix (« Ask: », « Ask Sarah: », « Victor, »), never a form wording
    (« Tell me which… », « Confirm whether… », « Name who… », « Describe… »);
  * an expectation's point is what the CLIENT wants to validate, from their
    point of view — never an action of ours (« Review the quote… »);
  * a plan A / B / C does not repeat the close.
Nothing else changes: the context v3, the schema v3, schema_version 3, the
AI message.

Before R3b: the run recorded system v3 / outline v3, the prompts carried
none of these rules (« verifiable fact » only).

Real path: POST /module-ai-pipelines/prep-call/run/ (real view, pack,
pipeline and validator); the fake LLM provider records the call.

DB: Postgres.
"""

import pytest

from app_modules.ai_pipelines.constants import PREP_CALL_SCHEMA_V3
from app_modules.ai_pipelines.models import PrepCallSnapshot
from app_modules.ai_pipelines.services.prep_call import rhetoric_guide

from tests.ai_pipelines.conftest import fake_provider, patch_active_provider  # noqa: F401
from tests.ai_pipelines.test_prep_call_game_plan_v3_run import (  # noqa: F401
    _post,
    _run,
    agenda,
    provider,
)
from tests.ai_pipelines.test_prep_call_input_pack_v2 import scene  # noqa: F401
from tests.decision_cycles.conftest import (  # noqa: F401
    pytest_configure,
    _jwt_only_no_csrf,
    tenant_a_id,
    tenant_b_id,
    client_account_a,
    client_account_b,
    role_individual_a,
    role_individual_b,
    user_a,
    user_b,
    account,
    other_tenant_account,
    contact,
    api,
    authenticate,
    authed_api_a,
    authed_api_b,
    cache_invalidation_calls,
    five_steps,
    planned_activity_on_step,
    completed_activity_on_step,
)


pytestmark = pytest.mark.django_db

_NEW_RULES = ('SUCCESS_RULE_V3_1', 'QUESTION_RULE_V3_1', 'EXPECTATION_RULE_V3_1', 'PLANS_NOT_CLOSE_RULE_V3_1')


def _call(authed_api_a, scene, provider):
    resp = _post(authed_api_a, scene['meeting'])
    assert resp.status_code == 201, resp.content
    [call] = provider.calls_for('prep_call')
    return call


def test_the_run_records_the_v3_2_prompt_versions(authed_api_a, scene, provider, agenda):
    _call(authed_api_a, scene, provider)

    # R3c: the plan runs on v3.2, which keeps every v3.1 rule below.
    assert _run(scene['meeting']).prompt_versions == {'system': 'v3.2', 'context': 'v3', 'outline': 'v3.2'}


def test_the_system_v3_1_carries_the_wording_rules(authed_api_a, scene, provider, agenda):
    system = _call(authed_api_a, scene, provider)['system']

    for name in _NEW_RULES:
        assert getattr(rhetoric_guide, name) in system, name
    # The PO's examples, as given.
    assert 'Victor confirms in writing who signs the order' in system
    assert "The board date is in Sarah's calendar, with its approval criteria" in system
    assert 'They want to be sure the quote covers all five clinics' in system
    for banned in ('"Ask:"', '"Ask Sarah:"', '"Victor,"', '"Tell me which', '"Confirm whether',
                   '"Name who', '"Describe'):
        assert banned in system, banned


def test_the_system_v3_1_keeps_every_v3_rule(authed_api_a, scene, provider, agenda):
    from app_modules.ai_pipelines.prompts.prep_call import system_v3
    from app_modules.ai_pipelines.prompts.prep_call.system_v2_3 import REASONING_FRAME

    from app_modules.ai_pipelines.constants import PREP_CALL_LINE_MAX_WORDS

    system = _call(authed_api_a, scene, provider)['system']

    v3_readability = rhetoric_guide.readability_rule_v3(PREP_CALL_LINE_MAX_WORDS)
    for rule in system_v3._PLAN_RULES_V3:
        if rule != v3_readability:
            assert rule in system, rule[:60]
    assert REASONING_FRAME in system and rhetoric_guide.CLOSE_RULE_V3 in system
    # The readability rule stays, without its forced action verb on a
    # question or an expectation (it invited « Ask: … », « Review … »).
    assert v3_readability not in system
    # R3c: v3.1's readability rule itself replaced by v3.2's (the action
    # verb back on the close's agreement), still without « ask ».
    assert rhetoric_guide.readability_rule_v3_2(PREP_CALL_LINE_MAX_WORDS) in system
    assert f'at most {PREP_CALL_LINE_MAX_WORDS} words' in system
    assert 'opening on an action verb (ask, confirm, get, show)' not in system


def test_the_outline_v3_1_field_rules(authed_api_a, scene, provider, agenda):
    request = _call(authed_api_a, scene, provider)['user']

    # success: the proof, adding to the goal, never its words.
    assert 'ADDS information to the goal' in request and "never the goal's words" in request
    # the question: as the rep SAYS it.
    assert 'exactly as the rep SAYS it to the client' in request
    assert 'never a prefix' in request and 'never a form wording' in request
    # the expectation: the client's side.
    assert 'what the CLIENT wants to validate, from their point of view' in request
    # a plan does not repeat the close.
    assert 'never repeats the close' in request
    # The v3 rules stay: the close, its refs, the discovery's bounds.
    for kept in ('CONFIRM each activity of PLANNED ACTIVITIES', 'SCHEDULE the next meeting',
                 'e.g. PA1', 'at most 12 questions', 'PROSPECT'):
        assert kept in request, kept


def test_only_the_wording_changes_the_schema_and_the_snapshot_stay_v3(authed_api_a, scene, provider, agenda):
    call = _call(authed_api_a, scene, provider)

    assert call['extra']['response_schema']['name'] == 'prep_call_game_plan_v3'
    assert PrepCallSnapshot.objects.get(activity=scene['meeting']).schema_version == PREP_CALL_SCHEMA_V3
    assert 'PLANNED ACTIVITIES' in call['user'] and 'PA1' in call['user']        # the context v3


def test_the_v3_prompts_are_kept_unchanged():
    """v3 is versioned, not edited: it documents what produced the v3 runs."""
    from app_modules.ai_pipelines.prompts.prep_call import outline_v3, system_v3
    assert system_v3.SYSTEM_PROMPT_VERSION == 'v3' and outline_v3.OUTLINE_PROMPT_VERSION == 'v3'
    for name in _NEW_RULES:
        assert getattr(rhetoric_guide, name) not in system_v3.SYSTEM_PROMPT, name
    request = outline_v3.build_outline_request({})
    assert 'ADDS information to the goal' not in request and 'verifiable fact' in request
