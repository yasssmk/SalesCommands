"""
Homogénéisation T0 — IdempotentRun (core/idempotent_run.py) guards the WHOLE
run: an exception raised after start_op — wherever it is raised, the pipeline
or what follows it (the snapshot's serialization) — records the operation as
failed, for AI_RUN_SHORT_REPLAY_TTL_SECONDS. Never left « running » for
IDEMPOTENCY_REDIS_TTL_SECONDS (10 min): the same key would answer 202 to every
retry, and the front would poll a run that no longer exists.

Before T0: the deal health wrapped `pipeline.run` only
(views/deal_health_view.py:142-159) — a crash while serializing (:170-186) left
the op « running »; the Game Plan wrapped its whole run (prep_call_view.py).

Real path: the real POSTs, a real local Redis (core/idempotency), the LLM
faked; the serializer made to raise after a successful run.

DB: Postgres.
"""

import copy
import json

import pytest

from app_modules.ai_pipelines.constants import AI_RUN_SHORT_REPLAY_TTL_SECONDS

from tests.ai_pipelines.conftest import fake_provider, patch_active_provider  # noqa: F401
from tests.ai_pipelines.deal_health_fixtures import V2_DIAGNOSTIC
from tests.ai_pipelines.test_deal_health_new_info_sources import deal  # noqa: F401
from tests.ai_pipelines.test_prep_call_idempotency import _VALID_BRIEF, real_redis  # noqa: F401
from tests.ai_pipelines.test_prep_call_not_an_analysis import _preparable_activity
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


pytestmark = pytest.mark.django_db

DEAL_HEALTH_URL = '/module-ai-pipelines/deal-health/run/'
PREP_CALL_URL = '/module-ai-pipelines/prep-call/run/'


def _key(real_redis, client_id, name):
    from core.idempotency import _build_redis_key
    real_redis['keys'].append(_build_redis_key(str(client_id), name))
    return name


def _op(real_redis, client_id, key):
    from core.idempotency import _build_redis_key
    redis_key = _build_redis_key(str(client_id), key)
    raw = real_redis['client'].hgetall(redis_key)
    status = raw.get(b'status') or raw.get('status')
    status = status.decode() if isinstance(status, bytes) else status
    return status, real_redis['client'].ttl(redis_key)


def _serializer_crash(monkeypatch, serializer_cls):
    """The snapshot's serialization raises — AFTER the run, its LLM call done."""
    def boom(self):
        raise RuntimeError('serializer crash after the run')
    monkeypatch.setattr(serializer_cls, 'data', property(boom))


def _post(api, url, payload, key):
    api.raise_request_exception = False        # the 500, as a client sees it
    return api.post(url, payload, format='json', HTTP_IDEMPOTENCY_KEY=key)


def test_a_crash_after_the_deal_health_run_is_recorded_as_a_failure(
    authed_api_a, deal, patch_active_provider, real_redis, monkeypatch,
):
    from app_modules.decision_cycles.serializers import DealHealthSnapshotDetailSerializer
    patch_active_provider.replies['deal_health'] = json.dumps(copy.deepcopy(V2_DIAGNOSTIC))
    _serializer_crash(monkeypatch, DealHealthSnapshotDetailSerializer)
    cycle = deal['cycle']
    key = _key(real_redis, cycle.client_id, 't0-deal-health-crash')

    first = _post(authed_api_a, DEAL_HEALTH_URL, {'decision_cycle_id': str(cycle.id)}, key)

    assert first.status_code == 500
    status, ttl = _op(real_redis, cycle.client_id, key)
    assert status == 'failed', f'the operation is left {status!r} (ttl {ttl}s)'
    assert 0 < ttl <= AI_RUN_SHORT_REPLAY_TTL_SECONDS

    # The retry with the same key: the failure replayed — never a 202 « running ».
    retry = _post(authed_api_a, DEAL_HEALTH_URL, {'decision_cycle_id': str(cycle.id)}, key)
    assert retry.status_code == 500
    assert retry.json()['code'] == 'IDEMPOTENCY_REPLAY_FAILED'


def test_a_crash_after_the_game_plan_run_is_recorded_as_a_failure(
    authed_api_a, account, user_a, patch_active_provider, real_redis, monkeypatch,
):
    from app_modules.ai_pipelines.serializers.prep_call_serializer import PrepCallSnapshotSerializer
    patch_active_provider.replies['prep_call'] = json.dumps(_VALID_BRIEF)
    _serializer_crash(monkeypatch, PrepCallSnapshotSerializer)
    activity = _preparable_activity(account, user_a)
    key = _key(real_redis, activity.client_id, 't0-game-plan-crash')

    first = _post(authed_api_a, PREP_CALL_URL, {'activity_id': str(activity.id)}, key)

    assert first.status_code == 500
    status, ttl = _op(real_redis, activity.client_id, key)
    assert status == 'failed', f'the operation is left {status!r} (ttl {ttl}s)'
    assert 0 < ttl <= AI_RUN_SHORT_REPLAY_TTL_SECONDS

    retry = _post(authed_api_a, PREP_CALL_URL, {'activity_id': str(activity.id)}, key)
    assert retry.status_code == 500
    assert retry.json()['code'] == 'IDEMPOTENCY_REPLAY_FAILED'
