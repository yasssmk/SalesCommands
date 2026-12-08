"""
Homogénéisation T0b — the LLM call is made OUTSIDE any database transaction
(the pipelines' socle, pipelines/base.py BasePipeline._single_call_run):

  1. the run is created in its own short transaction;
  2. the prompts and the LLM call — no transaction open;
  3. the outputs (the snapshot / the signals), the sub-call log and the run's
     final status written together in ONE second short transaction.

Before T0b: the Game Plan and the deal health called the LLM inside a
transaction.atomic() opened BEFORE the run's creation (prep_call.py:256,
deal_health.py:213), next steps inside one opened after it (next_steps.py:255)
— a transaction held open for the whole LLM call (45-150 s). Postgres cuts a
session idle in a transaction beyond idle_in_transaction_session_timeout
(settings.py: 10 s; ignored by the Supabase pooler in production, applied in
local and CI): the POST answered 502, nothing written (measured A4).

Real path: the real POSTs; the session's idle-in-transaction timeout lowered
to 1 s for the test, the fake provider answering after 2 s. No outer test
transaction (transaction=True): the connection behaves as in production.

DB: Postgres.
"""

import copy
import json
import time

import pytest
from django.db import connection

from app_modules.ai_pipelines.constants import AIPipelineStatus
from app_modules.ai_pipelines.models import AIPipelineRun, PrepCallSnapshot
from app_modules.ai_pipelines.providers.base import LLMTimeoutError
from app_modules.decision_cycles.models import DealHealthSnapshot

from tests.ai_pipelines.conftest import fake_provider, patch_active_provider  # noqa: F401
from tests.ai_pipelines.deal_health_fixtures import V2_DIAGNOSTIC
from tests.ai_pipelines.test_activity_extraction_view import (
    TRANSCRIPT,
    _apply_patches,
    _bypass_redis,
    _next_step_reply,
)
from tests.ai_pipelines.test_deal_health_new_info_sources import deal  # noqa: F401
from tests.ai_pipelines.test_prep_call_not_an_analysis import _VALID_BRIEF, _preparable_activity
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
    activity,
    contact,
    api,
    authenticate,
    authed_api_a,
    authed_api_b,
    cache_invalidation_calls,
    cycle,
    five_steps,
    planned_activity_on_step,
    completed_activity_on_step,
)


pytestmark = pytest.mark.django_db(transaction=True)

PREP_CALL_URL = '/module-ai-pipelines/prep-call/run/'
DEAL_HEALTH_URL = '/module-ai-pipelines/deal-health/run/'
EXTRACTION_URL = '/module-ai-pipelines/activity-extraction/run/'

LLM_SECONDS = 2          # the fake provider's answer time
IDLE_TIMEOUT = '1s'      # the session's idle-in-transaction timeout


@pytest.fixture
def short_idle_timeout():
    """Postgres cuts a session idle in a transaction beyond 1 s (settings.py
    sets 10 s). Reset by closing the connection: the next one is opened with
    the settings' options."""
    connection.ensure_connection()
    with connection.cursor() as cursor:
        cursor.execute(f"SET idle_in_transaction_session_timeout = '{IDLE_TIMEOUT}'")
    yield
    connection.close()


@pytest.fixture
def slow_provider(patch_active_provider):
    """The fake provider answers after LLM_SECONDS (the network wait of a
    real call)."""
    answer = patch_active_provider.call

    def slow_call(**kwargs):
        time.sleep(LLM_SECONDS)
        return answer(**kwargs)

    patch_active_provider.call = slow_call
    return patch_active_provider


def _no_run_left_running():
    return not AIPipelineRun.objects.filter(status=AIPipelineStatus.RUNNING).exists()


# =============================================================================
# THE REPROS — an LLM call longer than the idle-in-transaction timeout
# =============================================================================

def test_the_game_plan_survives_a_call_longer_than_the_idle_timeout(
    authed_api_a, account, user_a, slow_provider, short_idle_timeout,
):
    slow_provider.replies['prep_call'] = json.dumps(_VALID_BRIEF)
    activity = _preparable_activity(account, user_a)

    resp = authed_api_a.post(PREP_CALL_URL, {'activity_id': str(activity.id)}, format='json')

    assert resp.status_code == 201, resp.content
    assert PrepCallSnapshot.objects.filter(activity=activity).count() == 1
    run = AIPipelineRun.objects.get(source_activity=activity)
    assert run.status == AIPipelineStatus.SUCCESS
    assert _no_run_left_running()


def test_the_deal_health_survives_a_call_longer_than_the_idle_timeout(
    authed_api_a, deal, slow_provider, short_idle_timeout,
):
    slow_provider.replies['deal_health'] = json.dumps(copy.deepcopy(V2_DIAGNOSTIC))
    cycle = deal['cycle']

    resp = authed_api_a.post(DEAL_HEALTH_URL, {'decision_cycle_id': str(cycle.id)}, format='json')

    assert resp.status_code == 201, resp.content
    assert DealHealthSnapshot.objects.filter(decision_cycle=cycle).count() == 1
    run = AIPipelineRun.objects.get(source_decision_cycle=cycle)
    assert run.status == AIPipelineStatus.SUCCESS
    assert _no_run_left_running()


def test_next_steps_survive_a_call_longer_than_the_idle_timeout(
    authed_api_a, account, user_a, cycle, slow_provider, short_idle_timeout,
):
    from app_modules.activities.constants import ActivityStatus, ActivityType
    from app_modules.activities.models import Activity
    from app_modules.signals.models import NextStepSignal

    slow_provider.replies['next_steps'] = _next_step_reply(0.9, False)
    activity = Activity(title='Call', activity_type=ActivityType.MEETING,
                        status=ActivityStatus.COMPLETED, account=account, owner=user_a,
                        decision_cycle=cycle)
    activity.save(user=user_a, client_id=account.client_id)

    with _apply_patches(_bypass_redis):
        resp = authed_api_a.post(EXTRACTION_URL, {
            'activity_id': str(activity.id), 'transcript': TRANSCRIPT,
            'run_qualification': False, 'run_next_steps': True,
        }, format='json')

    assert resp.status_code == 200, resp.content
    assert NextStepSignal.objects.filter(source_activity=activity).count() == 1
    run = AIPipelineRun.objects.get(source_activity=activity)
    assert run.status == AIPipelineStatus.SUCCESS
    assert _no_run_left_running()


# =============================================================================
# A FAILURE BETWEEN THE TWO TRANSACTIONS — the run ends FAILED, never RUNNING
# =============================================================================

def test_an_llm_failure_leaves_the_run_failed_not_running(
    authed_api_a, account, user_a, patch_active_provider,
):
    patch_active_provider.raise_per_stage['prep_call'] = LLMTimeoutError('slow provider')
    activity = _preparable_activity(account, user_a)

    resp = authed_api_a.post(PREP_CALL_URL, {'activity_id': str(activity.id)}, format='json')

    assert resp.status_code == 502
    run = AIPipelineRun.objects.get(source_activity=activity)
    assert run.status == AIPipelineStatus.TIMEOUT
    assert PrepCallSnapshot.objects.filter(activity=activity).count() == 0
    assert _no_run_left_running()


def test_a_crash_while_writing_rolls_the_outputs_back_and_fails_the_run(
    authed_api_a, deal, patch_active_provider, monkeypatch,
):
    """The second transaction is all or nothing: a crash after the snapshot
    is written (the profiles) leaves no snapshot, and the run LLM_ERROR."""
    from app_modules.ai_pipelines.services.deal_health_writer import DealHealthWriter
    patch_active_provider.replies['deal_health'] = json.dumps(copy.deepcopy(V2_DIAGNOSTIC))

    def boom(self, **kwargs):
        raise RuntimeError('crash while writing the profiles')
    monkeypatch.setattr(DealHealthWriter, 'apply_profiles', boom)
    authed_api_a.raise_request_exception = False
    cycle = deal['cycle']

    resp = authed_api_a.post(DEAL_HEALTH_URL, {'decision_cycle_id': str(cycle.id)}, format='json')

    assert resp.status_code == 502
    assert DealHealthSnapshot.objects.filter(decision_cycle=cycle).count() == 0
    run = AIPipelineRun.objects.get(source_decision_cycle=cycle)
    assert run.status == AIPipelineStatus.LLM_ERROR
    assert run.error_message.startswith('hard crash:')
    assert _no_run_left_running()


def test_a_crash_on_the_final_write_records_no_rolled_back_success(
    authed_api_a, account, user_a, patch_active_provider, monkeypatch,
):
    """The run's SUCCESS is written in the second transaction too: when that
    write fails, the snapshot and the success's sub-call entry are rolled
    back — the run records the hard crash only, not the success it lost."""
    from app_modules.ai_pipelines.pipelines.base import BasePipeline
    patch_active_provider.replies['prep_call'] = json.dumps(_VALID_BRIEF)
    finalize = BasePipeline._finalize_run

    def failing_success(self, run, *, status, **kwargs):
        if status == AIPipelineStatus.SUCCESS:
            raise RuntimeError('connection lost on the final write')
        return finalize(self, run, status=status, **kwargs)
    monkeypatch.setattr(BasePipeline, '_finalize_run', failing_success)
    authed_api_a.raise_request_exception = False
    activity = _preparable_activity(account, user_a)

    resp = authed_api_a.post(PREP_CALL_URL, {'activity_id': str(activity.id)}, format='json')

    assert resp.status_code == 502
    assert PrepCallSnapshot.objects.filter(activity=activity).count() == 0
    run = AIPipelineRun.objects.get(source_activity=activity)
    assert run.status == AIPipelineStatus.LLM_ERROR
    assert run.error_message.startswith('hard crash:')
    assert run.sub_calls == []
    assert run.total_tokens_used == 0
    assert _no_run_left_running()
