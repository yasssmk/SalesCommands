"""
Homogénéisation T0 — core/timeout_conventions.py documents the front's
timeouts and polling (its « FRONTEND CONSTANTS », a mirror: the source of
truth is the front). The mirror must say what the front does — the A4 audit
found it wrong (BULK documented 60 s, the front is at 18 s; the polling
documented 36 x 5 s as « the pollOperationStatus defaults », which are 6
attempts, ~31 s).

Read from the front's own files (the monorepo): a change on one side without
the other fails here.
"""

import re
from pathlib import Path

from core import timeout_conventions as tc


FRONT = Path(__file__).resolve().parents[3] / 'frontend' / 'src'


def _front(relative):
    path = FRONT / relative
    assert path.exists(), f'the front file {relative} is missing (monorepo checkout)'
    return path.read_text(encoding='utf-8')


def _int(text, pattern):
    match = re.search(pattern, text)
    assert match, f'not found in the front: {pattern}'
    return int(match.group(1))


def test_the_bulk_axios_timeout_is_the_front_s():
    auth = _front('config/auth.js')
    assert tc.FRONTEND_AXIOS_TIMEOUT_BULK * 1000 == _int(auth, r'BULK:\s*(\d+)')


def test_the_default_polling_is_the_front_s():
    poll = _front('utils/pollOperationStatus.js')
    assert getattr(tc, 'FRONTEND_POLL_DEFAULT', None) == {
        'max_attempts': _int(poll, r'maxAttempts:\s*(\d+)'),
        'base_delay_ms': _int(poll, r'baseDelay:\s*(\d+)'),
        'max_delay_ms': _int(poll, r'maxDelay:\s*(\d+)'),
    }


def test_the_deal_health_polling_is_the_front_s():
    dh = _front('api/aiPipelines/dealHealth.js')
    block = re.search(r'DEAL_HEALTH_POLL_CONFIG = \{(.*?)\}', dh, re.S).group(1)
    assert getattr(tc, 'FRONTEND_POLL_DEAL_HEALTH', None) == {
        'interval_ms': _int(block, r'intervalMs:\s*(\d+)'),
        'max_attempts': _int(block, r'maxAttempts:\s*(\d+)'),
    }


def test_the_extraction_polling_is_the_front_s():
    ex = _front('api/aiPipelines/activityExtraction.js')
    block = re.search(r'EXTRACTION_POLL_CONFIG = \{(.*?)\}', ex, re.S).group(1)
    assert getattr(tc, 'FRONTEND_POLL_EXTRACTION', None) == {
        'max_attempts': _int(block, r'maxAttempts:\s*(\d+)'),
        'base_delay_ms': _int(block, r'baseDelay:\s*(\d+)'),
        'max_delay_ms': _int(block, r'maxDelay:\s*(\d+)'),
    }


# =============================================================================
# Homogénéisation T1 — THE long run's polling window (api/_longRun.js)
# =============================================================================

def _long_run_config():
    block = re.search(r'LONG_RUN_POLL_CONFIG = \{(.*?)\}', _front('api/_longRun.js'), re.S).group(1)
    return {
        'max_attempts': _int(block, r'maxAttempts:\s*(\d+)'),
        'base_delay_ms': _int(block, r'baseDelay:\s*(\d+)'),
        'max_delay_ms': _int(block, r'maxDelay:\s*(\d+)'),
        'exponential_factor': _int(block, r'exponentialFactor:\s*(\d+)'),
    }


def _window_seconds(config):
    """The total wait of utils/pollOperationStatus.js calculateDelay:
    base x factor^(n-1), capped at max — one delay per attempt."""
    return sum(
        min(config['base_delay_ms'] * config['exponential_factor'] ** (attempt - 1),
            config['max_delay_ms'])
        for attempt in range(1, config['max_attempts'] + 1)
    ) / 1000


def test_the_long_run_polling_is_the_front_s():
    assert getattr(tc, 'FRONTEND_POLL_LONG_RUN', None) == _long_run_config()


def test_the_long_run_window_covers_the_server_s_worst_case():
    window = _window_seconds(tc.FRONTEND_POLL_LONG_RUN)
    assert window >= tc.LONG_RUN_SERVER_WORST_CASE_SECONDS, window
    # ... while the operation still exists to be polled.
    assert window < tc.IDEMPOTENCY_REDIS_TTL_SECONDS, window


def test_the_server_s_worst_case_is_the_wired_long_runs():
    """2 attempts (the parse retry, pipelines/base.py _call_llm) of the
    longest call wired for the Game Plan and the deal health."""
    from app_modules.ai_pipelines import config as ai_config
    from app_modules.ai_pipelines.constants import (
        DEAL_HEALTH_PROVIDER_KEYS,
        PREP_CALL_PROVIDER_KEYS,
    )
    wired = (
        PREP_CALL_PROVIDER_KEYS[ai_config.PREP_CALL_LLM_PROVIDER],
        DEAL_HEALTH_PROVIDER_KEYS[ai_config.DEAL_HEALTH_LLM_PROVIDER],
    )
    longest = max(ai_config.PROVIDER_CONFIG[key]['timeout_s'] for key in wired)
    assert tc.LONG_RUN_SERVER_WORST_CASE_SECONDS == 2 * longest
