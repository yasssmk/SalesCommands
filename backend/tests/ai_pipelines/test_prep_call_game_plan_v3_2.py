"""
Refonte v3, R3c — the Game Plan's wording, v3.2 (PO, after the real v3.1
relaunch): the system and the outline v3.2 — the v3.1 ones kept, versioned:
  * the close's agreement KEEPS the action verb: what the rep must GET
    (« Get Raj's agreement on who validates the business case »), never a
    statement (« Raj validates the business case… »). v3.1 exempted from the
    action verb a discovery question and an expectation ONLY — but its
    readability rule no longer named the agreement, and the relaunch wrote
    statements (closing sober 4/10, agreement = false);
  * at a quote or closing meeting (an advanced step: need, budget and
    decision maker validated), the discovery keeps only the questions that
    unlock the signature, usually 3 to 5 (6 and 7 on quote_meeting).
Nothing else changes: the context v3, the schema v3, schema_version 3, the
v3.1 rules, the AI message.

Before R3c: the run recorded system v3.1 / outline v3.1, and neither prompt
said what the agreement opens on, nor how few questions a quote meeting
needs.

Real path: POST /module-ai-pipelines/prep-call/run/ (real view, pack,
pipeline and validator); the fake LLM provider records the call.

DB: Postgres.
"""

import pytest

from app_modules.ai_pipelines.constants import (
    PREP_CALL_DISCOVERY_SIGNATURE_RANGE,
    PREP_CALL_LINE_MAX_WORDS,
    PREP_CALL_SCHEMA_V3,
)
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


def _call(authed_api_a, scene, provider):
    resp = _post(authed_api_a, scene['meeting'])
    assert resp.status_code == 201, resp.content
    [call] = provider.calls_for('prep_call')
    return call


def test_the_run_records_the_v3_2_prompt_versions(authed_api_a, scene, provider, agenda):
    _call(authed_api_a, scene, provider)

    assert _run(scene['meeting']).prompt_versions == {'system': 'v3.2', 'context': 'v3', 'outline': 'v3.2'}


def test_the_system_v3_2_makes_the_agreement_what_the_rep_must_get(authed_api_a, scene, provider, agenda):
    system = _call(authed_api_a, scene, provider)['system']

    assert rhetoric_guide.AGREEMENT_RULE_V3_2 in system
    # The PO's examples, as given.
    assert "Get Raj's agreement on who validates the business case" in system
    assert '"Raj validates the business case..."' in system
    # The readability rule: the action verb back on every action item, the
    # agreement named; the exemption is the question's and the expectation's only.
    readability = rhetoric_guide.readability_rule_v3_2(PREP_CALL_LINE_MAX_WORDS)
    assert readability in system
    assert "the close's agreement included — opens on an action verb" in readability
    assert 'Only a discovery question' in readability and 'and an expectation' in readability
    assert rhetoric_guide.readability_rule_v3_1(PREP_CALL_LINE_MAX_WORDS) not in system


def test_the_system_v3_2_keeps_the_discovery_of_a_quote_meeting_to_the_signature(
        authed_api_a, scene, provider, agenda):
    system = _call(authed_api_a, scene, provider)['system']

    low, high = PREP_CALL_DISCOVERY_SIGNATURE_RANGE
    assert (low, high) == (3, 5)                                       # PO: « en général 3 à 5 »
    assert rhetoric_guide.signature_discovery_rule_v3_2(low, high) in system
    assert 'ONLY WHAT UNLOCKS THE SIGNATURE' in system and 'usually 3 to 5' in system
    assert 'need, the budget and the decision maker are already validated' in system


def test_the_system_v3_2_keeps_every_v3_1_rule(authed_api_a, scene, provider, agenda):
    from app_modules.ai_pipelines.prompts.prep_call import system_v3_1

    system = _call(authed_api_a, scene, provider)['system']

    v3_1_readability = rhetoric_guide.readability_rule_v3_1(PREP_CALL_LINE_MAX_WORDS)
    for rule in system_v3_1._PLAN_RULES_V3_1:
        if rule != v3_1_readability:
            assert rule in system, rule[:60]
    for name in ('SUCCESS_RULE_V3_1', 'QUESTION_RULE_V3_1', 'EXPECTATION_RULE_V3_1', 'CLOSE_RULE_V3'):
        assert getattr(rhetoric_guide, name) in system, name
    assert 'opening on an action verb (ask, confirm, get, show)' not in system       # still no « ask »


def test_the_outline_v3_2_field_rules(authed_api_a, scene, provider, agenda):
    request = _call(authed_api_a, scene, provider)['user']

    # the agreement: what to GET, on an action verb, never a statement.
    assert 'what the rep must GET, opening on an action verb' in request
    assert "Raj's agreement on who validates the business case" in request
    assert 'never a statement' in request
    # a quote / closing meeting: only what unlocks the signature.
    assert 'ONLY the questions that unlock the signature, usually 3 to 5' in request
    # The v3.1 rules stay.
    for kept in ('ADDS information to the goal', 'exactly as the rep SAYS it to the client',
                 'what the CLIENT wants to validate, from their point of view', 'never repeats the close',
                 'CONFIRM each activity of PLANNED ACTIVITIES', 'SCHEDULE the next meeting',
                 'e.g. PA1', 'at most 12 questions'):
        assert kept in request, kept


def test_only_the_wording_changes_the_schema_and_the_snapshot_stay_v3(authed_api_a, scene, provider, agenda):
    call = _call(authed_api_a, scene, provider)

    assert call['extra']['response_schema']['name'] == 'prep_call_game_plan_v3'
    assert PrepCallSnapshot.objects.get(activity=scene['meeting']).schema_version == PREP_CALL_SCHEMA_V3


def test_the_v3_1_prompts_are_kept_unchanged():
    """v3.1 is versioned, not edited: it documents what produced the v3.1 runs."""
    from app_modules.ai_pipelines.prompts.prep_call import outline_v3_1, system_v3_1
    assert system_v3_1.SYSTEM_PROMPT_VERSION == 'v3.1' and outline_v3_1.OUTLINE_PROMPT_VERSION == 'v3.1'
    assert rhetoric_guide.AGREEMENT_RULE_V3_2 not in system_v3_1.SYSTEM_PROMPT
    assert 'UNLOCKS THE SIGNATURE' not in system_v3_1.SYSTEM_PROMPT
    assert rhetoric_guide.readability_rule_v3_1(PREP_CALL_LINE_MAX_WORDS) in system_v3_1.SYSTEM_PROMPT
    request = outline_v3_1.build_outline_request({})
    assert 'unlock the signature' not in request and 'must GET' not in request
