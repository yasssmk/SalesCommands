# app_modules/ai_pipelines/pipelines/base.py
"""
Abstract base for AI pipelines.

Provides the SHARED orchestration scaffolding that every pipeline subclass
relies on: audit-run creation, single-call LLM invocation with parse-retry,
sub-call audit logging, and final-state finalisation. The specific
stage-by-stage orchestration logic lives in each subclass's `run()`
implementation.

Pipeline contract
-----------------
A subclass MUST override:
  * PIPELINE_TYPE       -- a value from AIPipelineType (enum).
  * PROMPT_VERSIONS     -- dict mapping each prompt-layer key to its
                           version string (e.g. {'system': 'v1',
                           'context': 'v1', 'pain': 'v1', ...}).
                           Captured in AIPipelineRun.prompt_versions
                           for audit traceability.
  * run(**kwargs)       -- the actual orchestration of LLM calls and
                           persistence. Receives stable kwargs defined
                           by the subclass.

A subclass MAY override:
  * TEMPERATURE         -- default 0.0 (extraction). Generation
                           pipelines may bump.
  * CONFIDENCE_MIN      -- safety filter threshold on LLM-emitted
                           confidence. Default 0.0 = no filtering;
                           extraction pipelines override.
  * DROP_INFERRED       -- if True, drop signals where is_inferred is
                           true. Default False; extraction pipelines
                           override per stance.
  The extraction pipelines' values live in constants.py
  (PIPELINE_CONFIDENCE_MIN / PIPELINE_DROP_INFERRED, one entry per
  pipeline type); their class attributes point to them.

These two filter knobs are READ by downstream services that persist
signals (see TranscriptSignalExtractor). BasePipeline does
not apply them directly -- it merely exposes them as class attributes
so the downstream service can read them per-pipeline.

Run lifecycle
-------------
1. `_create_run(...)`     -- inserts an AIPipelineRun row in
                              status=RUNNING. Returns the row.
2. Per stage:
     `_call_llm(...)`     -- assembles prompts via PromptBuilder,
                              calls the provider, parses the response,
                              retries once on PromptParseError with
                              corrective feedback. Returns
                              (parsed_content, sub_call_meta).
3. Per stage:
     `_log_sub_call(...)` -- appends one entry to run.sub_calls
                              (stage, attempt, tokens, duration,
                              emitted_count, dropped_count, error).
                              Aggregates token / duration counters
                              on the run.
4. End:
     `_finalize_run(...)` -- sets final status (SUCCESS / PARTIAL /
                              PARSE_ERROR / LLM_ERROR / TIMEOUT),
                              created_signals_count, error_message.

A single-call pipeline (Game Plan, deal health, next steps) runs this
lifecycle through `_single_call_run(...)` (T0b): the run committed on its
own, the LLM call OUTSIDE any database transaction, then the outputs, the
sub-call log and the final status in ONE second short transaction. A
transaction is never held open across an LLM call (45-150 s): Postgres cuts
a session idle in a transaction beyond idle_in_transaction_session_timeout.
QualificationSignalsPipeline (transcript_signals.py) still calls its 8
stages inside one transaction -- T3.

Privacy / RGPD
--------------
The raw input (transcript or other prompt input) is NEVER persisted on
AIPipelineRun -- only its SHA-256 hash via the `input_hash` column.
Helper `_hash_input(text)` produces the hash; subclasses pass the raw
text through `_create_run(input_text=...)` and the helper hashes it
before storage.

This keeps audit trails RGPD-friendly: enough to detect retries on the
same input (correlate runs), not enough to reconstruct content. The
DPA with the LLM provider covers the in-flight transcript exposure.

Exception propagation
---------------------
`_call_llm` will:
  * Raise `PromptParseError` if BOTH attempts fail to parse.
  * Propagate any `LLMProviderError` subclass (LLMTimeoutError,
    LLMRateLimitError, LLMAuthError, generic LLMProviderError) without
    catching -- it's up to the subclass `.run()` to decide PARTIAL vs
    LLM_ERROR vs TIMEOUT based on which stage failed and how.
"""

from abc import ABC, abstractmethod
import hashlib
import logging

from django.db import transaction

from .. import config as ai_config
from ..config import get_active_provider_config
from ..constants import AIPipelineStatus, HARD_CRASH_ERROR_MAX_CHARS
from ..models import AIPipelineRun
from ..prompts.base import PromptBuilder, PromptParseError
from ..providers import get_active_provider, get_provider
from ..providers.base import (
    LLMAuthError,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
)


logger = logging.getLogger(__name__)


# A known LLM failure -> the run's final status and the error's label. Order
# matters: the specific provider errors before their parent LLMProviderError.
LLM_FAILURE_OUTCOMES = (
    (LLMTimeoutError, AIPipelineStatus.TIMEOUT, 'timeout'),
    (LLMRateLimitError, AIPipelineStatus.LLM_ERROR, 'rate_limit'),
    (LLMAuthError, AIPipelineStatus.LLM_ERROR, 'auth_error'),
    (PromptParseError, AIPipelineStatus.PARSE_ERROR, 'parse_error'),
    (LLMProviderError, AIPipelineStatus.LLM_ERROR, 'provider_error'),
)
_LLM_FAILURES = tuple(exc_type for exc_type, _, _ in LLM_FAILURE_OUTCOMES)

# The run's fields _log_sub_call / _finalize_run change in memory — restored
# when the second transaction rolls back, so a failure never records the
# rolled-back success.
_RUN_AUDIT_FIELDS = ('sub_calls', 'total_tokens_used', 'total_duration_ms',
                     'status', 'created_signals_count', 'error_message')


class BasePipeline(ABC):
    """
    Abstract template for AI pipelines.

    See module docstring for the subclass contract and run lifecycle.
    """

    # --- subclass overrides (required) ---
    PIPELINE_TYPE: str = None
    PROMPT_VERSIONS: dict = {}

    # --- subclass overrides (optional, defaults below) ---
    TEMPERATURE: float = 0.0
    CONFIDENCE_MIN: float = 0.0
    DROP_INFERRED: bool = False

    def __init__(self, provider=None):
        """
        Args:
            provider: An LLMProvider instance. Defaults to the active
                provider resolved by get_active_provider() (singleton).
        """
        if not self.PIPELINE_TYPE:
            raise ValueError(
                f'{self.__class__.__name__} must define PIPELINE_TYPE.'
            )
        if not self.PROMPT_VERSIONS:
            raise ValueError(
                f'{self.__class__.__name__} must define PROMPT_VERSIONS.'
            )

        # An injected provider (tests, eval script) serves EVERY stage, each
        # still with its own config (model per stage, TD-279 P1).
        self._provider_injected = provider is not None
        self.provider = provider or get_active_provider()
        self._provider_config = get_active_provider_config()
        # The PROVIDER_CONFIG key the pipeline calls — the active provider by
        # default; a pipeline with its own entry (deal health, next steps)
        # sets it with its _provider_config, so the run row records the
        # provider REALLY used (sprint 2 Game Plan, G1).
        self._provider_key = ai_config.ACTIVE_PROVIDER

    @abstractmethod
    def run(self, **kwargs):
        """
        Execute the pipeline. Each subclass implements its own signature.

        Implementations are expected to:
            1. call self._create_run(...) to open the audit row,
            2. invoke LLM calls per stage via self._call_llm(...),
            3. log each sub-call via self._log_sub_call(...),
            4. close with self._finalize_run(...).
        """
        raise NotImplementedError

    # =========================================================================
    # AUDIT HELPERS
    # =========================================================================

    @staticmethod
    def _hash_input(text):
        """SHA-256 hex digest of UTF-8 encoded text. Stable, RGPD-friendly."""
        if text is None:
            text = ''
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    def _create_run(self, *, user, client_id, source_activity, input_text,
                    source_decision_cycle=None):
        """
        Open an AIPipelineRun row in RUNNING state.

        Args:
            user:                    end_users.User -- the rep who triggered the call.
            client_id:               UUID -- tenant scope (from request auth).
            source_activity:         app_modules.activities.Activity or None.
            input_text:              str -- the raw input. Hashed (sha256), not stored.
            source_decision_cycle:   DecisionCycle or None -- for cycle-level pipelines.

        Returns:
            AIPipelineRun: persisted row, status=RUNNING, sub_calls=[].
        """
        return AIPipelineRun.objects.create(
            pipeline_type=self.PIPELINE_TYPE,
            prompt_versions=dict(self.PROMPT_VERSIONS),
            # The provider family of the entry the pipeline calls (G1 — was
            # ACTIVE_PROVIDER whatever the pipeline's own entry).
            provider=self._run_provider(),
            # The DEFAULT model of the run. A stage mapped to another entry
            # (config.STAGE_PROVIDER, TD-279 P1) is not reflected here: the
            # real model of each call is sub_calls[].model_used.
            model_name=self._provider_config['model'],
            temperature=self.TEMPERATURE,
            source_activity=source_activity,
            source_decision_cycle=source_decision_cycle,
            input_hash=self._hash_input(input_text),
            status=AIPipelineStatus.RUNNING,
            sub_calls=[],
            total_tokens_used=0,
            total_duration_ms=0,
            error_message='',
            created_signals_count=0,
            client_id=client_id,
            created_by=user,
            updated_by=user,
        )

    def _run_provider(self):
        """The provider family recorded on the run: PROVIDER_CONFIG[<the
        pipeline's key>]['provider'], the key itself for the plain entries
        ('openai', 'claude')."""
        entry = ai_config.PROVIDER_CONFIG.get(self._provider_key) or {}
        return entry.get('provider', self._provider_key)

    def _log_sub_call(self, run, *, stage, sub_call_meta=None,
                      parsed=None, error=None, dropped_count=0,
                      evidence_check=None, persist_counts=None,
                      input_truncation=None):
        """
        Append one sub-call entry to run.sub_calls and aggregate counters.

        Args:
            run:           AIPipelineRun being updated.
            stage:         str -- e.g. 'pain', 'objective', 'techstack'.
            sub_call_meta: dict from _call_llm (None on early failure).
            parsed:        parsed LLM response (None on parse / call failure).
            error:         str -- error message; None on success.
            dropped_count: int -- signals dropped by the downstream safety
                                  filter (counted by the persistence service
                                  and passed in here for audit).
            evidence_check: dict | None -- People proofs per check status
                                  (TD-279 V); recorded only when given.
            persist_counts: dict | None -- next steps persistence counters
                                  (Sprint Next steps 3.4: unknown step refs,
                                  duplicates, people linked / kept as
                                  names); recorded only when given.
            input_truncation: dict | None -- the input bounds applied to the
                                  prompt's sources (deal health, sprint « Deal
                                  health v2 » 3b: which transcripts were cut,
                                  why, how much); recorded only when given.
        """
        emitted = 0
        if isinstance(parsed, dict) and isinstance(parsed.get('signals'), list):
            emitted = len(parsed['signals'])

        meta = sub_call_meta or {}
        entry = {
            'stage': stage,
            'attempt': meta.get('attempt', 0),
            'duration_ms': meta.get('duration_ms', 0),
            'input_tokens': meta.get('input_tokens', 0),
            'output_tokens': meta.get('output_tokens', 0),
            'model_used': meta.get('model_used'),
            'emitted_count': emitted,
            'dropped_by_safety_filter': dropped_count,
            'error': error,
        }
        # TD-279 P0: hidden reasoning tokens, only when the API reports some
        # (every other entry keeps exactly its pre-P0 keys).
        if meta.get('reasoning_tokens'):
            entry['reasoning_tokens'] = meta['reasoning_tokens']
        if evidence_check is not None:
            entry['evidence_check'] = dict(evidence_check)
        if persist_counts is not None:
            entry['persist_counts'] = dict(persist_counts)
        if input_truncation is not None:
            entry['input_truncation'] = dict(input_truncation)

        # JSONField list mutation: re-bind to force change detection.
        current = list(run.sub_calls or [])
        current.append(entry)
        run.sub_calls = current

        # Aggregate token + duration counters on the run.
        run.total_tokens_used = (
            (run.total_tokens_used or 0)
            + entry['input_tokens']
            + entry['output_tokens']
        )
        run.total_duration_ms = (
            (run.total_duration_ms or 0)
            + entry['duration_ms']
        )

        run.save()

    def _finalize_run(self, run, *, status, created_signals_count=0,
                      error_message=''):
        """
        Set final status + summary counters on the run.

        Args:
            run:                    AIPipelineRun.
            status:                 AIPipelineStatus value
                                    (SUCCESS / PARTIAL / PARSE_ERROR /
                                     LLM_ERROR / TIMEOUT).
            created_signals_count:  int -- total surviving signals
                                    persisted across all sub-calls.
            error_message:          str -- truncated to 5000 chars.

        Returns:
            AIPipelineRun: refreshed.
        """
        run.status = status
        run.created_signals_count = created_signals_count
        if error_message:
            run.error_message = error_message[:5000]
        run.save()
        return run

    def _finalize_hard_crash(self, run, exc):
        """
        The hard-crash path (an unexpected exception, the caller re-raises
        it): mark the run LLM_ERROR « hard crash: … » — only when the run
        EXISTS. A crash while the run itself was being created leaves
        nothing to finalise, and must not replace the original error
        (sprint 2 Game Plan, S4).

        Args:
            run: AIPipelineRun, or None when it was never created.
            exc: the original exception.
        """
        if run is None:
            return
        self._finalize_run(
            run,
            status=AIPipelineStatus.LLM_ERROR,
            created_signals_count=0,
            error_message=f'hard crash: {str(exc)[:HARD_CRASH_ERROR_MAX_CHARS]}',
        )

    # =========================================================================
    # SINGLE-CALL RUN — the LLM call outside any transaction (T0b)
    # =========================================================================

    # The stage name of a single-call pipeline (its one sub_calls entry).
    SINGLE_CALL_STAGE: str = None

    def _single_call_run(self, *, open_run, call, persist):
        """
        The lifecycle of a single-call pipeline — the LLM call is made
        OUTSIDE any database transaction:

          1. `open_run()` -> the AIPipelineRun, RUNNING, committed on its own
             (a short transaction: _create_run's INSERT);
          2. `call(run)` -> what the LLM answered (prompts, the call, any
             validation that writes nothing) — no transaction open: a call of
             45-150 s never holds one (idle_in_transaction_session_timeout
             cut the session: 502, nothing written — measured A4);
          3. ONE second short transaction: `persist(run, called)` writes the
             outputs and returns (result, sub_call_log, created_signals_count);
             the sub-call log and the run's SUCCESS are written in it.

        A known LLM failure (LLM_FAILURE_OUTCOMES), at the call or raised
        while persisting: the outputs rolled back, the run finalised
        TIMEOUT / LLM_ERROR / PARSE_ERROR, the empty envelope returned. Any
        other exception: the run finalised LLM_ERROR « hard crash: … », then
        re-raised. Either way the run is never left RUNNING.

        Returns: persist's result, or self._empty_result(run) on a failure.
        """
        run = None
        try:
            run = open_run()
            pristine = {field: getattr(run, field) for field in _RUN_AUDIT_FIELDS}
            try:
                called = call(run)
                with transaction.atomic():
                    result, sub_call_log, created_signals_count = persist(run, called)
                    self._log_sub_call(run, stage=self.SINGLE_CALL_STAGE, **sub_call_log)
                    self._finalize_run(
                        run,
                        status=AIPipelineStatus.SUCCESS,
                        created_signals_count=created_signals_count,
                        error_message='',
                    )
                return result
            except _LLM_FAILURES as exc:
                self._restore(run, pristine)
                return self._finalize_llm_failure(run, exc)
            except Exception:
                self._restore(run, pristine)
                raise
        except Exception as exc:
            self._finalize_hard_crash(run, exc)
            raise

    @staticmethod
    def _restore(run, pristine):
        for field, value in pristine.items():
            setattr(run, field, value)

    def _finalize_llm_failure(self, run, exc):
        """A known LLM failure: one failed sub-call entry, the run finalised
        with the failure's status, the empty envelope."""
        status, label = next(
            (status, label) for exc_type, status, label in LLM_FAILURE_OUTCOMES
            if isinstance(exc, exc_type)
        )
        error_message = f'{label}: {exc}'
        self._log_sub_call(
            run,
            stage=self.SINGLE_CALL_STAGE,
            sub_call_meta=None,
            parsed=None,
            error=error_message,
            dropped_count=0,
            **self._failure_log_extra(),
        )
        final_run = self._finalize_run(
            run,
            status=status,
            created_signals_count=0,
            error_message=error_message,
        )
        return self._empty_result(final_run)

    def _failure_log_extra(self):
        """Extra _log_sub_call kwargs on a failure (deal health: the input
        bounds applied)."""
        return {}

    def _empty_result(self, run):
        """The envelope of a failed run — single-call pipelines with a
        snapshot; next steps overrides (its signals)."""
        return {'run': run, 'snapshot': None}

    # =========================================================================
    # LLM CALL HELPER (with one retry on parse failure)
    # =========================================================================

    def _call_llm(self, *, system_prompt, context, request,
                  max_tokens=None, timeout_s=None, provider_key=None,
                  response_schema=None):
        """
        One LLM call with one parse retry on PromptParseError.

        The prompts are assembled by PromptBuilder.assemble() into a
        (system_str, user_str) tuple, sent to the active provider, and
        the response is parsed via PromptBuilder.parse_response()
        (strip_fences + parse_json).

        On a first parse failure, the user prompt is decorated with a
        corrective feedback footer and re-sent ONCE. At temperature 0.0,
        a plain retry would yield the same broken output -- the
        corrective feedback gives the LLM a chance to correct its
        mistake. If the second attempt also fails, PromptParseError is
        propagated to the caller.

        Args:
            system_prompt: str -- the system layer (from system.py).
            context:       str -- the context layer (from context.py).
            request:       str -- the request layer (from <stage>_v1.py).
            max_tokens:    int -- defaults to provider config max_tokens.
            timeout_s:     int -- defaults to provider config timeout_s.
            provider_key:  str -- OPTIONAL PROVIDER_CONFIG key (model per
                           stage, TD-279 P1). None -> the active provider and
                           config, i.e. EXACTLY the pre-P1 call. Its
                           `reasoning_effort` is sent and temperature is then
                           None (not sent).
            response_schema: dict -- OPTIONAL strict JSON schema of the
                           answer (Structured Outputs, TD-279 M), sent as is
                           to the provider. None -> not sent (pre-M call).

        Returns:
            tuple (parsed_content, sub_call_meta)
                parsed_content: Any -- JSON-parsed LLM response.
                sub_call_meta:  dict -- duration/tokens/model/attempt
                                          for _log_sub_call.

        Raises:
            PromptParseError:  both attempts failed to parse.
            LLMProviderError:  provider-level failure (timeout, rate
                               limit, auth, generic) -- propagated
                               untouched. The caller decides what to do.
        """
        provider, provider_config = self._resolve_provider(provider_key)
        if max_tokens is None:
            max_tokens = provider_config['max_tokens']
        if timeout_s is None:
            timeout_s = provider_config['timeout_s']

        # Reasoning mode (TD-279 P0/P1): driven by the config entry only.
        call_options = {'temperature': self.TEMPERATURE}
        if provider_config.get('reasoning_effort'):
            call_options = {
                'temperature': None,
                'reasoning_effort': provider_config['reasoning_effort'],
            }
        if response_schema is not None:
            call_options['response_schema'] = response_schema

        sys_text, user_text = PromptBuilder.assemble(
            system=system_prompt,
            context=context,
            request=request,
        )

        # --- Attempt 1 ---
        result_1 = provider.call(
            system=sys_text,
            user=user_text,
            model=provider_config['model'],
            max_tokens=max_tokens,
            timeout_s=timeout_s,
            **call_options,
        )

        try:
            parsed = PromptBuilder.parse_response(result_1.content)
            return parsed, self._meta_from_result(result_1, attempt=1)
        except PromptParseError as err_1:
            logger.warning(
                'pipeline_parse_failed_attempt_1',
                extra={
                    'pipeline_type': self.PIPELINE_TYPE,
                    'error': str(err_1),
                    'event': 'ai_pipeline_parse',
                },
            )

        # --- Attempt 2 (with corrective feedback) ---
        corrective_user = (
            f"{user_text}\n\n"
            f"---\n\n"
            f"YOUR PREVIOUS RESPONSE FAILED TO PARSE AS JSON.\n"
            f"Return ONLY valid JSON matching the OUTPUT SCHEMA above. "
            f"No markdown fences, no preamble, no commentary. "
            f"Re-emit the response now."
        )

        result_2 = provider.call(
            system=sys_text,
            user=corrective_user,
            model=provider_config['model'],
            max_tokens=max_tokens,
            timeout_s=timeout_s,
            **call_options,
        )

        # If this still raises PromptParseError, propagate to caller.
        parsed = PromptBuilder.parse_response(result_2.content)
        return parsed, self._meta_from_result(result_2, attempt=2)

    def _resolve_provider(self, provider_key):
        """
        (provider instance, config entry) for one call (TD-279 P1).

        None -> the pipeline's provider and the active config (pre-P1
        behaviour). A key -> its PROVIDER_CONFIG entry; the instance comes
        from providers.get_provider() (cached), unless a provider was
        injected into the pipeline, which then serves every stage.
        """
        if provider_key is None:
            return self.provider, self._provider_config
        provider_config = ai_config.PROVIDER_CONFIG[provider_key]
        if self._provider_injected:
            return self.provider, provider_config
        return get_provider(provider_key), provider_config

    @staticmethod
    def _meta_from_result(llm_result, *, attempt):
        """Pack a sub-call metadata dict from an LLMCallResult."""
        return {
            'attempt': attempt,
            'duration_ms': llm_result.duration_ms,
            'input_tokens': llm_result.input_tokens,
            'output_tokens': llm_result.output_tokens,
            'model_used': llm_result.model_used,
            **({'reasoning_tokens': llm_result.reasoning_tokens}
               if llm_result.reasoning_tokens else {}),
        }