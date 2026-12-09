"""
Refonte v3, R3 — the Game Plan runs on v3: the prompts v3 (system v3 on the
v2.3 frame, the outline v3, the context v3 with the cycle's PLANNED
ACTIVITIES and their refs PA1..PAn, never their id), the strict schema
prep_call_game_plan_v3 sent, the answer validated by validate_plan_v3
against the pack's planned_activities, the snapshot written in
schema_version 3, the dropped planned entries in the run's trace.

Before R3: the pipeline sent the v2.1 outline (prep_call_game_plan_v2_1),
a v3 answer was a PARSE_ERROR, the prompt did not show the planned
activities, and the snapshot was written in schema_version 2.

The AI message (EMAIL / LINKEDIN) is unchanged: its schema, its context and
its schema_version 2.

Real path: POST /module-ai-pipelines/prep-call/run/ (real view, pack,
pipeline and validator); the fake LLM provider records the call.

DB: Postgres.
"""

import copy
import json

import pytest

from app_modules.ai_pipelines.constants import (
    PREP_CALL_SCHEMA_V2,
    PREP_CALL_SCHEMA_V3,
)
from app_modules.ai_pipelines.models import AIPipelineRun, PrepCallSnapshot

from tests.ai_pipelines.conftest import fake_provider, patch_active_provider  # noqa: F401
from tests.ai_pipelines.test_prep_call_input_pack_v2 import scene  # noqa: F401
from tests.ai_pipelines.test_prep_call_planned_activities import _in, _open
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

RUN_URL = '/module-ai-pipelines/prep-call/run/'

# A valid Game Plan v3 answer — its close confirms PA1; no participant ref.
V3_ANSWER = {
    'context': {
        'deal_stake': 'Close the month in three days.',
        'step_stake': 'Qualification: confirm the pain and who decides.',
        'to_validate': 'Marc confirms the budget owner.',
    },
    'campaign_diagnostic': None,
    'objective': {
        'plans': [{'label': 'A', 'goal': 'Get the budget owner named.',
                   'success': 'Marc names the budget owner.'}],
        'bring_back': [{'item': 'The budget owner.', 'kind': 'INFO'}],
        'close': {
            'agreement': 'Agree that the budget owner joins the next meeting.',
            'planned': [{'activity': 'PA1', 'action': 'CONFIRM', 'line': 'Confirm the demo still holds.'}],
        },
    },
    'expectations': [{'point': 'A view of the ROI.', 'how': 'Walk the ROI sheet.',
                      'why': 'They asked for it last call.'}],
    'opening': {'purpose': 'Agree on the business case.', 'context': 'Since the forecast demo.',
                'time': 'Confirm the time Marc has.', 'hook': 'Ask what the board expects.'},
    'discovery': [{'info': 'Budget owner', 'question': 'Who owns the budget?', 'kind': 'OPEN',
                   'serves': 'WIN_DEAL', 'basis': 'The deal health misses the economic buyer.'}],
    'argumentation': [],
    'product_pitch': [],
    'participants': [],
}


def _answer(**overrides):
    answer = copy.deepcopy(V3_ANSWER)
    answer.update(copy.deepcopy(overrides))
    return answer


def _planned_answer(*entries):
    answer = _answer()
    answer['objective']['close']['planned'] = list(entries)
    return answer


@pytest.fixture
def provider(patch_active_provider):
    patch_active_provider.replies['prep_call'] = json.dumps(V3_ANSWER)
    return patch_active_provider


@pytest.fixture
def agenda(scene, account, user_a):
    """The cycle's planned activities, nearest first: PA1 the demo, PA2 the
    security review."""
    demo = _open(account, user_a, scene['cycle'], 'Demo', 3, description='The full demo.')
    review = _open(account, user_a, scene['cycle'], 'Review', 9, description='Security review.')
    return [demo, review]


def _post(api, activity):
    return api.post(RUN_URL, {'activity_id': str(activity.id)}, format='json')


def _run(activity):
    return AIPipelineRun.objects.filter(source_activity=activity).latest('created_at')


# =============================================================================
# THE REPROS
# =============================================================================

def test_the_v3_schema_is_sent(authed_api_a, scene, provider, agenda):
    from app_modules.ai_pipelines.prompts.prep_call.game_plan_v3 import PREP_CALL_GAME_PLAN_V3_SCHEMA

    resp = _post(authed_api_a, scene['meeting'])

    [call] = provider.calls_for('prep_call')
    assert call['extra']['response_schema'] == PREP_CALL_GAME_PLAN_V3_SCHEMA
    assert resp.status_code == 201, resp.content


def test_a_valid_v3_answer_is_persisted_in_v3(authed_api_a, scene, provider, agenda):
    resp = _post(authed_api_a, scene['meeting'])

    assert resp.status_code == 201, resp.content
    snapshot = PrepCallSnapshot.objects.get(activity=scene['meeting'])
    assert snapshot.schema_version == PREP_CALL_SCHEMA_V3
    assert snapshot.brief['context'] == V3_ANSWER['context']
    assert snapshot.brief['objective']['close']['planned'] == [{
        'activity': 'PA1', 'activity_id': str(agenda[0].id), 'action': 'CONFIRM',
        'line': 'Confirm the demo still holds.',
    }]
    assert resp.json()['data']['snapshot']['schema_version'] == PREP_CALL_SCHEMA_V3


def test_the_run_records_the_v3_2_prompt_versions(authed_api_a, scene, provider, agenda):
    _post(authed_api_a, scene['meeting'])

    versions = _run(scene['meeting']).prompt_versions
    assert versions['outline'] == 'v3.2' and versions['system'] == 'v3.2' and versions['context'] == 'v3'  # R3c


def test_an_unknown_activity_ref_is_dropped_and_traced(authed_api_a, scene, provider, agenda):
    provider.replies['prep_call'] = json.dumps(_planned_answer(
        {'activity': 'PA7', 'action': 'CONFIRM', 'line': 'Confirm the invented one.'},
        {'activity': 'PA2', 'action': 'CONFIRM', 'line': 'Confirm the review.'},
    ))

    resp = _post(authed_api_a, scene['meeting'])

    assert resp.status_code == 201, resp.content
    snapshot = PrepCallSnapshot.objects.get(activity=scene['meeting'])
    assert [p['activity_id'] for p in snapshot.brief['objective']['close']['planned']] == [str(agenda[1].id)]
    [sub_call] = _run(scene['meeting']).sub_calls
    assert sub_call['persist_counts']['unknown_planned_refs'] == ['PA7']
    assert sub_call['dropped_by_safety_filter'] == 1


@pytest.mark.parametrize('entry, key', [
    ({'activity': 'PA1', 'action': 'SCHEDULE', 'line': 'Book the demo.'}, 'inconsistent_planned_refs'),
    ({'activity': 'PA2', 'action': 'CONFIRM', 'line': 'Again.'}, 'ambiguous_planned_refs'),
])
def test_every_dropped_close_entry_counts(authed_api_a, scene, provider, agenda, entry, key):
    provider.replies['prep_call'] = json.dumps(_planned_answer(
        entry, {'activity': 'PA2', 'action': 'CONFIRM', 'line': 'Confirm the review.'},
    ))

    _post(authed_api_a, scene['meeting'])

    [sub_call] = _run(scene['meeting']).sub_calls
    assert sub_call['persist_counts'][key]
    assert sub_call['dropped_by_safety_filter'] == len(sub_call['persist_counts'][key])


def test_the_planned_activities_are_in_the_prompt_with_their_ref(authed_api_a, scene, provider, agenda):
    _post(authed_api_a, scene['meeting'])

    [call] = provider.calls_for('prep_call')
    prompt = call['user']
    assert 'PLANNED ACTIVITIES' in prompt
    demo_line = next(line for line in prompt.splitlines() if 'The full demo.' in line)
    review_line = next(line for line in prompt.splitlines() if 'Security review.' in line)
    assert demo_line.strip().startswith('PA1') and _in(3).isoformat() in demo_line
    assert review_line.strip().startswith('PA2') and _in(9).isoformat() in review_line
    for activity in agenda:                                # never the id
        assert str(activity.id) not in prompt


def test_no_planned_activity_the_prompt_says_so(authed_api_a, scene, provider):
    provider.replies['prep_call'] = json.dumps(_planned_answer(
        {'activity': None, 'action': 'SCHEDULE', 'line': 'Book the next meeting with Marc.'},
    ))

    resp = _post(authed_api_a, scene['meeting'])

    assert resp.status_code == 201, resp.content
    [call] = provider.calls_for('prep_call')
    assert 'PLANNED ACTIVITIES: none' in call['user']


def test_the_system_and_outline_carry_the_v3_rules(authed_api_a, scene, provider, agenda):
    _post(authed_api_a, scene['meeting'])

    [call] = provider.calls_for('prep_call')
    system, request = call['system'], call['user']
    assert 'ALWAYS PUSHES TOWARD A NEXT MEETING' in system
    assert 'two date options' not in system                # v2's next-step rule
    assert 'PLANNED ACTIVITIES' in request and 'PA1' in request
    for rule in ('CONFIRM', 'SCHEDULE', 'verifiable fact', 'PROSPECT'):
        assert rule in request, rule


def test_an_activity_with_a_v2_game_plan_regenerates_in_v3(authed_api_a, scene, provider, agenda):
    """Unchanged inputs since a v2 Game Plan: not « nothing new » — the
    schema is part of the hash."""
    from app_modules.ai_pipelines.services.prep_call.input_pack_assembler import PrepInputPackAssembler
    from app_modules.ai_pipelines.pipelines.prep_call import PrepCallPipeline
    meeting = scene['meeting']
    pack = PrepInputPackAssembler().build(activity=meeting)
    v2_hash = PrepCallPipeline._compute_idempotence_hash(
        input_pack=pack, target_contact=None, schema_version=PREP_CALL_SCHEMA_V2)
    PrepCallSnapshot(activity=meeting, brief={'context': 'Old v2.'}, input_hash=v2_hash,
                     schema_version=PREP_CALL_SCHEMA_V2).save(
        user=meeting.owner, client_id=meeting.client_id)

    resp = _post(authed_api_a, meeting)

    assert resp.status_code == 201, resp.content
    assert PrepCallSnapshot.objects.filter(activity=meeting, schema_version=PREP_CALL_SCHEMA_V3).exists()


# =============================================================================
# THE AI MESSAGE — unchanged: its schema, its context, its schema_version 2
# =============================================================================

def test_the_message_stays_v2(authed_api_a, account, user_a, patch_active_provider):
    from app_modules.ai_pipelines.prompts.prep_call import PREP_CALL_MESSAGE_SCHEMA
    from app_modules.activities.constants import ActivityType
    from app_modules.activities.models import Activity
    from tests.ai_pipelines.test_prep_call_activity_roster import _contact
    from tests.ai_pipelines.test_prep_call_not_an_analysis import _preparable_activity
    from tests.signals.test_signal_cycle_attachment import _cycle
    cycle = _cycle(account, user_a, name='A mailed deal')
    email = _preparable_activity(account, user_a, cycle=cycle)
    Activity.objects.filter(pk=email.pk).update(activity_type=ActivityType.EMAIL)
    email.refresh_from_db()
    email.contacts.add(_contact(account, user_a, 'Claire', 'Morel', 'claire@client.test'))
    _open(account, user_a, cycle, 'Demo', 3, description='The full demo.')   # an agenda: not shown
    patch_active_provider.replies['prep_call'] = json.dumps({'messages': [
        {'ref': 'Claire', 'language': 'en', 'subject': 'Next step',
         'body': 'Hello Claire, could we agree on a next exchange?'}]})

    resp = _post(authed_api_a, email)

    assert resp.status_code == 201, resp.content
    [call] = patch_active_provider.calls_for('prep_call')
    assert call['extra']['response_schema'] == PREP_CALL_MESSAGE_SCHEMA
    assert 'PLANNED ACTIVITIES' not in call['user']                    # the context v2
    assert PrepCallSnapshot.objects.get(activity=email).schema_version == PREP_CALL_SCHEMA_V2
    assert _run(email).prompt_versions == {'system': 'v2.3', 'context': 'v2', 'message': 'v2'}
