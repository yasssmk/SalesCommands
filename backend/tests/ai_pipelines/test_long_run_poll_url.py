"""
Homogénéisation T1 — the poll_url of an AI run's 202 is the endpoint the
front polls (frontend api/_longRun.js -> utils/pollOperationStatus.js:
GET /core/operations/{key}/status/, core/urls.py OperationStatusView).

Before T1: core/timeout_conventions.py POLLING_ENDPOINT_PATTERN was
'/ops/{key}/' — the ops app's route (/ops/<key>/ is not the operation status
of core.idempotency the front reads). One pattern for the AI views:
core/idempotent_run.py (the Game Plan, the deal health) and the extraction's
copy (activity_extraction_view.py).

Real path: two POSTs with the same key, the second landing during the
first's LLM call (a real local Redis), then the 202's poll_url GET as is.

DB: Postgres.
"""

import pytest

from tests.ai_pipelines.conftest import fake_provider, patch_active_provider  # noqa: F401
from tests.ai_pipelines.test_prep_call_idempotency import (  # noqa: F401
    RUN_URL,
    _key,
    _post,
    activity,
    provider,
    real_redis,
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
    cycle,
    five_steps,
    planned_activity_on_step,
    completed_activity_on_step,
)


pytestmark = pytest.mark.django_db


def test_the_202_poll_url_is_the_operation_status_the_front_polls(
    authed_api_a, activity, provider, real_redis,
):
    key = _key(real_redis, activity)
    seen = {}
    real_call = provider.call

    def call_while_a_second_post_arrives(**kwargs):
        if 'accepted' not in seen:
            seen['accepted'] = _post(authed_api_a, activity, key)
            # The front polls the 202's poll_url while the run goes on.
            seen['polled'] = authed_api_a.get(seen['accepted'].json()['poll_url'])
        return real_call(**kwargs)

    provider.call = call_while_a_second_post_arrives

    first = _post(authed_api_a, activity, key)

    assert first.status_code == 201, first.content
    accepted = seen['accepted']
    assert accepted.status_code == 202, accepted.content
    assert accepted.json()['poll_url'] == f'/core/operations/{key}/status/'
    polled = seen['polled']
    assert polled.status_code == 202, polled.content
    assert polled.json()['status'] == 'running'

    # Once answered: the same poll_url serves the run's 201, replayed.
    done = authed_api_a.get(accepted.json()['poll_url'])
    assert done.status_code == 200
    assert done.json()['status'] == 'succeeded'
    assert done.json()['result']['http_status'] == 201
