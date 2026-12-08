# backend/core/timeout_conventions.py
"""
Timeout & Operation Tier Conventions for SalesCommands.

================================================================================
SINGLE SOURCE OF TRUTH for how the platform classifies API operations
by latency origin and applies coherent timeout, idempotency, polling,
and UX rules across the stack.
================================================================================

Why this file exists
--------------------
Different API operations have different latency origins:
    - Internal: DB queries, mutations, bulk writes -> we own the latency,
                fail fast is good (10-60s budgets).
    - External: 3rd-party API calls (LLM, payment, webhooks) -> we depend
                on someone else's SLA, must accept long waits and pay
                for retries, double-spend protection is critical.

Treating both the same way is a category error: a 60s timeout that's a
"failsafe" for an internal bulk op is an "everyday occurrence" for a
3-LLM-call extraction pipeline. This file defines the convention to
keep that distinction explicit and applied uniformly.

Whenever a new endpoint is added, classify it against the tier table
below and apply the matching rules. Whenever an existing endpoint
changes its latency profile (e.g. starts hitting a 3rd party), reclassify
it and update its callers.


Operation tiers
---------------
T0 - Internal sync read         e.g. GET /accounts/{id}/
                                Latency: <500ms typical
                                Failure cost: cheap, retry trivially

T1 - Internal sync write        e.g. PATCH /contacts/{id}/
                                Latency: <2s typical
                                Failure cost: maybe a stale row, fix on retry

T2 - Internal bulk write        e.g. POST /accounts/bulk-create/
                                Latency: 5-60s typical
                                Failure cost: partial state in DB, idempotency required

T3 - External single call       e.g. 1 LLM call, 1 payment authorization
                                Latency: 1-30s typical
                                Failure cost: 3rd party money spent, idempotency required

T4 - External pipeline          e.g. chained LLM extraction (THIS SPRINT),
                                multi-step provider workflow
                                Latency: 10-180s typical
                                Failure cost: 3rd party money spent N times if not deduped
                                              + UX complexity (long wait)


Rule matrix
-----------
    Rule                          T0  T1  T2  T3  T4
    Axios profile (frontend)      crit/wgt mut bulk bulk bulk
    Gunicorn min --timeout (s)*   12  12  12  12  12       (* see GUNICORN section)
    Idempotency required          -   -   yes yes yes
    Idempotency key strategy      -   -   random random DETERMINISTIC
    Polling fallback required     -   -   yes yes YES (mandatory)
    Backend DB dedup layer 2      -   -   -   opt YES
    UX pattern                    inline btn  modal modal PERSISTENT WIZARD


The 6 hard rules
----------------
R1 - COST GATE (T3/T4):
    No paid 3rd-party call without an Idempotency-Key reaching
    `core.idempotency.start_op()` first. Views that bypass this gate
    are reviewer-blockers.

R2 - SLA CHAIN (rewritten by the homogenisation T0, after the A4 measure):
    client_poll_window >= provider_timeout * num_calls
    A T4 run outlives the client timeout (the bulk profile is 18 s, an LLM
    call up to 150 s): the POST answers or times out, then the client
    polls the operation (R3). The poll window — not the axios timeout — must
    cover the run. The former chain (backend >= axios >= provider * calls)
    cannot hold (18 s < 150 s). The worker is not the bound: see GUNICORN
    NOTES below.

R3 - POLLING FALLBACK (T2+):
    Frontend NEVER does a simple try/catch on a POST T2+. Required
    pattern: try -> on a 202 or isTimeout -> poll
    /core/operations/{key}/status/ (the long runs: frontend
    api/_longRun.js runLongOperation, homogenisation T1).
    A network drop without polling = result lost = user retries =
    3rd-party double-spend.

R4 - IDEMPOTENCY KEY STRATEGY:
    T2/T3 -> random UUID auto-injected by axios interceptor.
             Each click = new op, acceptable for low-cost internal ops.
    T4    -> deterministic key. Client computes
             sha256(stable_inputs) and overrides the auto-injection
             with an explicit Idempotency-Key header. Same inputs ->
             same key -> backend replays cached response without
             re-spending tokens.

R5 - UX WAIT PATTERN (T3+):
    Modal/wizard stays open during the whole operation including the
    polling phase. Auto-close on success only. States surfaced to UI:
        submitting -> running -> polling (n/max) ->
            success | dedup_409 | timeout | error
    Cancel = closes UI only (confirmation required). Backend continues
    until completion. User re-entering the flow with the same inputs
    sees cached/in-progress state via the deterministic key.

R6 - BACKEND DEDUP LAYER 2 (T4 only):
    Redis idempotency has IDEMPOTENCY_REDIS_TTL_SECONDS (10 min) TTL.
    Beyond that, fallback to DB-level dedup using the operation's
    business-identity hash (for AI pipeline: AIPipelineRun.input_hash).
    Hit -> 409 Conflict + metadata pointing to the existing run. We
    do NOT attempt to replay the old signals (they may have been
    edited/rejected/deleted post-extraction -- state corruption risk).


================================================================================
"""

# ============================================================================
# OPERATION TIER IDENTIFIERS (use these in view docstrings / annotations)
# ============================================================================

TIER_T0_INTERNAL_SYNC_READ   = 'T0'
TIER_T1_INTERNAL_SYNC_WRITE  = 'T1'
TIER_T2_INTERNAL_BULK        = 'T2'
TIER_T3_EXTERNAL_SINGLE      = 'T3'
TIER_T4_EXTERNAL_PIPELINE    = 'T4'


# ============================================================================
# IDEMPOTENCY
# ============================================================================

# Matches core.idempotency.DEFAULT_TTL. Redefined here as the canonical
# value so callers do not have to import the implementation module.
IDEMPOTENCY_REDIS_TTL_SECONDS = 600  # 10 minutes

# An INFO answer or a failure (core/idempotent_run.py respond_short /
# record_failure) is replayed only long enough to absorb a double click / a
# second tab: the rule is evaluated again on the next click. Was the AI
# pipelines' AI_RUN_SHORT_REPLAY_TTL_SECONDS (kept there as its alias).
IDEMPOTENCY_SHORT_REPLAY_TTL_SECONDS = 10

# Strategy identifiers (used in docstrings and code annotations)
IDEMPOTENCY_STRATEGY_NONE          = 'none'
IDEMPOTENCY_STRATEGY_RANDOM        = 'random'         # axios auto-injected UUID
IDEMPOTENCY_STRATEGY_DETERMINISTIC = 'deterministic'  # client-computed hash of stable inputs


# ============================================================================
# POLLING
# ============================================================================
# What the server tells a polling client: the poll_url of a 202 and its
# Retry-After (core/idempotent_run.py; the extraction's copy,
# activity_extraction_view.py). Homogenisation T1: the AI views' poll_url is
# the endpoint the front polls (core/urls.py — OperationStatusView), no longer
# /ops/{key}/ (the ops app's own route, kept for its own callers). The
# client-side window of a long run is FRONTEND_POLL_LONG_RUN below.

POLLING_ENDPOINT_PATTERN     = '/core/operations/{key}/status/'
POLLING_MAX_ATTEMPTS         = 36              # ~3 minutes at 5-second interval
POLLING_INTERVAL_SECONDS     = 5


# ============================================================================
# AI PIPELINE (T4) -- specifics for the LLM transcript-signals pipeline
# ============================================================================

AI_PIPELINE_TIER                         = TIER_T4_EXTERNAL_PIPELINE
AI_PIPELINE_IDEMPOTENCY_STRATEGY         = IDEMPOTENCY_STRATEGY_DETERMINISTIC

# The former layer-2 DB dedup (by transcript hash, behind a toggle) is gone:
# « Source / Notes » 1.6 (PO) made it a business RULE — ONE analysis per
# pipeline, whatever the transcript. Its statuses (SUCCESS / PARTIAL) live
# in ONE place: app_modules/ai_pipelines/services/analysis_state.py.


# ============================================================================
# GUNICORN NOTES (informational -- actual values live in deploy config)
# ============================================================================
# Current production config (Render):
#     gunicorn salescommands.asgi:application
#       -k uvicorn.workers.UvicornWorker
#       --workers ${WEB_CONCURRENCY:-2}
#       --timeout 12
#       --graceful-timeout 12
#       --keep-alive 2
#
# Why --timeout 12 is fine for T4 (10-180s pipeline) under uvicorn —
# MEASURED (homogenisation A4, 07/12, local, the Procfile's exact command, 1
# worker, a real sync OpenAI SDK call against a local fake that answers after
# N s, GET /healthz/ every second meanwhile):
#     1 run of 30 s       -> 200 in 30.7 s; /healthz/ 8/8 in < 0.1 s
#     6 runs of 60 s      -> 6 x 200 in 60.1 s; /healthz/ 10/10 in < 0.1 s
#     1 run of 150 s      -> 200 in 150 s; /healthz/ 5/5 in < 0.1 s
#     the worker was never restarted (one « Booting worker » in the log).
#   * `-k uvicorn.workers.UvicornWorker` runs each worker as an async
#     event loop; it answers the master's heartbeat while views run, so
#     --timeout is a liveness check, NOT a per-request budget.
#   * Django runs each request's sync view in its OWN thread context
#     (django/core/handlers/asgi.py: `async with ThreadSensitiveContext()`
#     per request) — not one shared thread, nor a bounded pool: a long run
#     occupies its own thread only, the other requests are not blocked.
#   * The real bound of concurrent long runs is the database: each one
#     keeps its Postgres connection for its whole duration (CONN_MAX_AGE).
#   * Known: an LLM call inside transaction.atomic() keeps a transaction
#     open for its whole duration (homogenisation T0b moves it out).
#
# Why --graceful-timeout 12 is a known T4 deploy-time risk:
#   * On SIGTERM (deploy, autoscale), gunicorn gives in-flight
#     requests --graceful-timeout seconds to finish.
#   * T4 ops typically take 10-90s -> killed mid-call during deploys.
#   * Recovery path: Redis stores the operation in 'running' state
#     until TTL. Polling client sees 'still_running' -> timeout after
#     POLLING_MAX_ATTEMPTS -> can retry. Same deterministic key picks
#     up the (failed-by-kill) state, allowing a clean retry.
#   * Mitigation if deploy frequency justifies:
#     bump --graceful-timeout to GRACEFUL_TIMEOUT_T4_RECOMMENDED.
#     Trade-off: rolling restarts take longer.
GRACEFUL_TIMEOUT_T4_RECOMMENDED = 200  # seconds


# ============================================================================
# FRONTEND CONSTANTS (informational mirror -- single source of truth lives
# in frontend/src/config/auth -> TIMEOUT_PROFILES)
# ============================================================================
# Listed here so backend code reading this convention sees the full
# picture. Do not import; these are documentation — held to the front's
# actual values by tests/core/test_timeout_conventions_mirror.py.

FRONTEND_AXIOS_PROFILE_FOR_T4 = 'bulk'  # see frontend/src/utils/axiosClient.js
FRONTEND_AXIOS_TIMEOUT_BULK   = 18      # seconds (authConfig.TIMEOUT_PROFILES.BULK; was written 60)

# The front's polling, per caller (the homogenisation T1 merges them):
# frontend/src/utils/pollOperationStatus.js DEFAULT_CONFIG — the bulk
# operations; exponential delays 1 s x2, capped at 8 s: ~31 s.
FRONTEND_POLL_DEFAULT = {'max_attempts': 6, 'base_delay_ms': 1000, 'max_delay_ms': 8000}
# frontend/src/api/aiPipelines/dealHealth.js DEAL_HEALTH_POLL_CONFIG — the
# deal health polls its latest snapshot: 36 x 5 s, ~3 min.
FRONTEND_POLL_DEAL_HEALTH = {'interval_ms': 5000, 'max_attempts': 36}
# frontend/src/api/_longRun.js LONG_RUN_POLL_CONFIG — THE long run's window
# (homogenisation T1: the Game Plan; the deal health and the extraction move
# onto it with T2 / T3): delays 2 s, 4 s, then 5 s — 2 + 4 + 64 x 5 = 326 s.
# Sized on the server's worst case (LONG_RUN_SERVER_WORST_CASE_SECONDS),
# within the operation's Redis life (IDEMPOTENCY_REDIS_TTL_SECONDS).
FRONTEND_POLL_LONG_RUN = {
    'max_attempts': 66, 'base_delay_ms': 2000, 'max_delay_ms': 5000, 'exponential_factor': 2,
}

# The server's worst case of a long run: a Game Plan / a deal health call
# times out at DEAL_HEALTH_TIMEOUT_S (150 s) and _call_llm retries it once on
# a parse failure (pipelines/base.py): 2 x 150 s. The extraction is budgeted
# below it (its timeout_s 90 entries, app_modules/ai_pipelines/config.py).
LONG_RUN_SERVER_WORST_CASE_SECONDS = 2 * 150
# frontend/src/api/aiPipelines/activityExtraction.js EXTRACTION_POLL_CONFIG —
# the extraction polls its operation: 2 s x2, capped at 15 s: ~2.5 min.
FRONTEND_POLL_EXTRACTION = {'max_attempts': 12, 'base_delay_ms': 2000, 'max_delay_ms': 15000}