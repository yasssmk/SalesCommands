"""
Refonte v3, R1 — the Game Plan's pack carries the cycle's PLANNED activities
(`planned_activities`): the OPEN activities (NON_TERMINAL_STATUSES: PLANNED,
ON_HOLD) of the same decision cycle, this one excluded, nearest first, at most
PREP_CALL_PLANNED_ACTIVITIES_MAX — type, date, step, description (bounded);
read in ONE query (the _build_previous_activities pattern). They enter the
dedup hash (id, status, date): a meeting rescheduled, cancelled or added
makes a new Game Plan.

Before R1: the pack read the COMPLETED activities only
(previous_activities): the closing could not CONFIRM a meeting already in
the agenda (PO decision B2), and a rescheduled meeting answered « nothing new
since the last Game Plan ».

Also held here (PO, R1): on a realistic scene, the context the LLM reads
carries the deal health's top_arguments and every participant's profile
values.

Real path: POST /module-ai-pipelines/prep-call/run/ (real view, pack and
pipeline; the fake LLM provider records the prompt). The pack is read where
the view hands it to the pipeline (PrepCallPipeline.run's input_pack).

DB: Postgres.
"""

import copy
import datetime
import json

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from app_modules.activities.constants import ActivityStatus, ActivityType
from app_modules.activities.models import Activity
from app_modules.ai_pipelines.constants import PREP_CALL_NOTHING_NEW_CODE
from app_modules.ai_pipelines.pipelines.prep_call import PrepCallPipeline
from app_modules.ai_pipelines.services.prep_call.input_pack_assembler import (
    PrepInputPackAssembler,
)

from tests.ai_pipelines.conftest import fake_provider, patch_active_provider  # noqa: F401
from tests.ai_pipelines.deal_health_fixtures import V2_DIAGNOSTIC
from tests.ai_pipelines.test_prep_call_input_pack_v2 import (
    _contact,
    _stakeholder,
    provider,  # noqa: F401
    scene,  # noqa: F401
)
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
from tests.signals.test_signal_cycle_attachment import TODAY, _cycle


pytestmark = pytest.mark.django_db

RUN_URL = '/module-ai-pipelines/prep-call/run/'


def _in(days):
    return TODAY + datetime.timedelta(days=days)


def _open(account, user, cycle, title, days, *, status=ActivityStatus.PLANNED,
          activity_type=ActivityType.DEMO, **fields):
    a = Activity(title=title, activity_type=activity_type, status=status, account=account,
                 owner=user, decision_cycle=cycle, decision_step=cycle.qualification,
                 scheduled_date=_in(days), **fields)
    a.save(user=user, client_id=account.client_id)
    return a


@pytest.fixture
def pack_seen(monkeypatch):
    """The pack the view hands to the pipeline (the real POST's)."""
    seen = []
    real_run = PrepCallPipeline.run

    def spy(self, **kwargs):
        seen.append(kwargs['input_pack'])
        return real_run(self, **kwargs)

    monkeypatch.setattr(PrepCallPipeline, 'run', spy)
    return seen


def _post(api, activity):
    return api.post(RUN_URL, {'activity_id': str(activity.id)}, format='json')


# =============================================================================
# THE REPRO — the planned activities reach the pipeline
# =============================================================================

def test_the_open_activities_of_the_cycle_reach_the_pack_nearest_first(
    authed_api_a, scene, provider, pack_seen, account, user_a,
):
    cycle, meeting = scene['cycle'], scene['meeting']
    step = cycle.qualification
    _open(account, user_a, cycle, 'Far demo', 20, description='The full demo.')
    _open(account, user_a, cycle, 'Near call', 3, activity_type=ActivityType.CALL,
          description='Confirm the attendees.')
    _open(account, user_a, cycle, 'Paused review', 9, status=ActivityStatus.ON_HOLD,
          activity_type=ActivityType.MEETING, description='Security review, paused.')
    # Not open, or not of this cycle: never in the block.
    _open(account, user_a, cycle, 'Cancelled', 5, status=ActivityStatus.CANCELLED)
    _open(account, user_a, _cycle(account, user_a, name='A third deal'), 'Elsewhere', 4)

    resp = _post(authed_api_a, meeting)

    assert resp.status_code == 201, resp.content
    planned = pack_seen[0]['planned_activities']
    assert [(p['type'], p['date'], p['description']) for p in planned] == [
        (ActivityType.CALL, _in(3).isoformat(), 'Confirm the attendees.'),
        (ActivityType.MEETING, _in(9).isoformat(), 'Security review, paused.'),
        (ActivityType.DEMO, _in(20).isoformat(), 'The full demo.'),
    ]
    assert {p['step'] for p in planned} == {step.name}
    assert [p['status'] for p in planned] == [
        ActivityStatus.PLANNED, ActivityStatus.ON_HOLD, ActivityStatus.PLANNED,
    ]
    assert str(meeting.id) not in {p['id'] for p in planned}      # this one excluded


def test_at_most_the_max_nearest_ones(scene, account, user_a, monkeypatch):
    from app_modules.ai_pipelines.services.prep_call import input_pack_assembler
    monkeypatch.setattr(input_pack_assembler, 'PREP_CALL_PLANNED_ACTIVITIES_MAX', 2)
    for days in (30, 2, 10, 6):
        _open(account, user_a, scene['cycle'], f'In {days}', days, description=f'In {days} days')

    planned = PrepInputPackAssembler().build(activity=scene['meeting'])['planned_activities']

    assert [p['description'] for p in planned] == ['In 2 days', 'In 6 days']


def test_the_max_is_five():
    from app_modules.ai_pipelines.constants import PREP_CALL_PLANNED_ACTIVITIES_MAX
    assert PREP_CALL_PLANNED_ACTIVITIES_MAX == 5


def test_a_description_is_bounded(scene, account, user_a, monkeypatch):
    from app_modules.ai_pipelines.services.prep_call import input_pack_assembler
    monkeypatch.setattr(input_pack_assembler, 'PREP_CALL_MAX_CHARS_PER_SOURCE', 10)
    _open(account, user_a, scene['cycle'], 'Long', 3, description='A very long agenda to cut.')

    [planned] = PrepInputPackAssembler().build(activity=scene['meeting'])['planned_activities']

    assert planned['description'].startswith('A very lon')
    assert 'long agenda' not in planned['description']


def test_no_cycle_no_planned_activities(account, user_a):
    from tests.ai_pipelines.test_prep_call_not_an_analysis import _plain_activity
    activity = _plain_activity(account, user_a)

    assert PrepInputPackAssembler().build(activity=activity)['planned_activities'] == []


def test_one_query_whatever_the_number(scene, account, user_a):
    def count():
        meeting = Activity.objects.get(pk=scene['meeting'].pk)
        with CaptureQueriesContext(connection) as ctx:
            PrepInputPackAssembler._build_planned_activities(meeting)
        return len(ctx.captured_queries)

    for days in (2, 4):
        _open(account, user_a, scene['cycle'], f'In {days}', days)
    few = count()
    for days in (6, 8, 12):
        _open(account, user_a, scene['cycle'], f'In {days}', days)

    assert few == 1 and count() == 1


# =============================================================================
# THE HASH — a planned meeting moved, cancelled or added: a new Game Plan
# =============================================================================

def _reschedule(scene, planned):
    Activity.objects.filter(pk=planned.pk).update(scheduled_date=_in(15))


def _cancel(scene, planned):
    Activity.objects.filter(pk=planned.pk).update(status=ActivityStatus.CANCELLED)


def _pause(scene, planned):
    Activity.objects.filter(pk=planned.pk).update(status=ActivityStatus.ON_HOLD)


def _add_another(scene, planned):
    _open(planned.account, planned.owner, scene['cycle'], 'New one', 8)


@pytest.mark.parametrize('change', [_reschedule, _cancel, _pause, _add_another],
                         ids=lambda f: f.__name__.strip('_'))
def test_a_change_in_the_agenda_makes_a_new_game_plan(
    change, authed_api_a, scene, provider, account, user_a,
):
    planned = _open(account, user_a, scene['cycle'], 'Next demo', 7)
    first = _post(authed_api_a, scene['meeting'])
    assert first.status_code == 201, first.content

    change(scene, planned)
    second = _post(authed_api_a, scene['meeting'])

    assert second.status_code == 201, second.content       # not « nothing new »
    assert second.json()['data']['snapshot']['id'] != first.json()['data']['snapshot']['id']


def test_an_activity_of_another_cycle_changes_nothing(
    authed_api_a, scene, provider, account, user_a,
):
    first = _post(authed_api_a, scene['meeting'])
    assert first.status_code == 201, first.content

    _open(account, user_a, _cycle(account, user_a, name='A third deal'), 'Elsewhere', 4)
    second = _post(authed_api_a, scene['meeting'])

    assert second.status_code == 200, second.content
    assert second.json()['code'] == PREP_CALL_NOTHING_NEW_CODE


# =============================================================================
# THE CONTEXT — the deal health's top arguments, every participant's profile
# =============================================================================

MARC_PROFILE = {
    'conviction_state': 'SKEPTICAL',
    'convincing_metrics': 'Days to close the month',
    'frustrations': 'Manual reconciliation every month end',
    'conviction_strategy': 'Show a peer case with numbers',
    'communication_style': 'Direct, numbers first',
}
LEA_PROFILE = {
    'conviction_state': 'SUPPORTIVE',
    'convincing_metrics': 'Hours saved per controller',
    'frustrations': 'Spreadsheets that break',
    'conviction_strategy': 'A pilot on one entity',
    'communication_style': 'Detailed, written follow-ups',
}
TOP_ARGUMENTS = [
    {'target': 'Marc', 'arguments': [{
        'need': 'Close faster', 'value': '5 days saved per month', 'benefit': 'Less overtime',
        'advantage': 'Automated matching', 'feature': 'Reconciliation engine',
    }]},
    {'target': 'Lea', 'arguments': [{
        'need': 'Reliable figures', 'value': 'No broken spreadsheet', 'benefit': 'Trust in the close',
        'advantage': 'One source of truth', 'feature': 'Audit trail',
    }]},
]


def _set_profile(stakeholder, values):
    stakeholder.profile = {field: {'value': value, 'source': 'AI'} for field, value in values.items()}
    type(stakeholder).objects.filter(pk=stakeholder.pk).update(profile=stakeholder.profile)


def test_the_context_carries_the_top_arguments_and_every_participant_profile(
    authed_api_a, scene, provider, account, user_a,
):
    from app_modules.decision_cycles.models import DealHealthSnapshot, Stakeholder
    cycle, meeting = scene['cycle'], scene['meeting']
    marc = Stakeholder.objects.get(decision_cycle=cycle, contact__first_name='Marc')
    _set_profile(marc, MARC_PROFILE)
    lea_contact = _contact(account, user_a, 'Lea', 'Martin')
    lea = _stakeholder(cycle, user_a, lea_contact)
    _set_profile(lea, LEA_PROFILE)
    meeting.contacts.add(lea_contact)
    diagnostic = copy.deepcopy(V2_DIAGNOSTIC)
    diagnostic['top_arguments'] = TOP_ARGUMENTS
    DealHealthSnapshot(decision_cycle=cycle, diagnostic=diagnostic, schema_version=2).save(
        user=user_a, client_id=cycle.client_id)

    resp = _post(authed_api_a, meeting)

    assert resp.status_code == 201, resp.content
    [prompt] = [c['user'] for c in provider.calls if c['stage'] == 'prep_call']
    for target in TOP_ARGUMENTS:
        for argument in target['arguments']:
            for value in argument.values():
                assert value in prompt, value
    for values in (MARC_PROFILE, LEA_PROFILE):
        for value in values.values():
            assert value in prompt, value
