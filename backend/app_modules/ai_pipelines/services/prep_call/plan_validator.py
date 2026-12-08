# app_modules/ai_pipelines/services/prep_call/plan_validator.py
"""
Server-side validation of a Game Plan v2 (sprint 2 Game Plan, G10) — the
deal health v2 writer's pattern (services/deal_health_writer.py _validate_v2
and apply_profiles):

  * the structure of PREP_CALL_OUTLINE_SCHEMA, the bounds (plans A / B / C,
    3 at most, in order; PREP_CALL_ARGUMENTS_MAX arguments per participant);
  * REFUSED (PromptParseError — nothing written, the run is a PARSE_ERROR):
    a last name of the roster (llm_people.roster_last_names) anywhere in the
    text — data protection (TD-317). A classical rhetoric label is NO LONGER
    refused (G13g, PO decision of 28/11: ethos / pathos / logos are the
    prompt's INTERNAL reasoning frame; their absence from the output is
    measured by the evaluation, not enforced here);
  * every `ref` (participants, argumentation) is resolved server side
    against the activity's roster (G4, ActivityRoster.participant_for_label):
    an unknown ref — not a participant's exact label — is DROPPED, never
    guessed; a participant designated by more than one entry of the same
    list is ambiguous: all its entries are dropped. Both traced;
  * campaign_diagnostic is null unless the pack carries a campaign block
    (a campaign activity outside a cycle, G8).

validate_plan_v3 (refonte v3, R2) validates the Game Plan v3
(prompts/prep_call/game_plan_v3.py) with the SAME policy:
  * REFUSED (PromptParseError): the structure and the enums; the bounds —
    expectations <= PREP_CALL_EXPECTATIONS_MAX, discovery <=
    PREP_CALL_DISCOVERY_MAX, close.planned <= PREP_CALL_CLOSE_PLANNED_MAX,
    plus the v2 ones; a last name of the roster;
  * close.planned.activity designates an activity of the pack's
    planned_activities by its ref (PA1, PA2..., planned_activity_refs) —
    never guessed: a CONFIRM whose ref is not one of them (or null), a
    SCHEDULE naming one, an activity designated twice are DROPPED and traced;
    a kept entry carries the activity's id (server side, activity_id);
  * the participants' refs, campaign_diagnostic: as in v2;
  * the questions ordered by the objective they serve (B2: WIN_DEAL, then
    VALIDATE_STEP, then NEXT_STEPS), the LLM's order kept within each.

validate_messages (G11) applies the SAME refusal to the AI message, and
resolves each message's ref against the RECIPIENTS of the pack (exact
label): unknown / repeated -> dropped, a language other than the
recipient's -> dropped, a recipient left without message -> traced. The
subject is required for an email, null for a LinkedIn message.
"""

import copy

from app_modules.ai_pipelines.constants import (
    PREP_CALL_ARGUMENTS_MAX,
    PREP_CALL_BRING_BACK_KINDS,
    PREP_CALL_CLOSE_ACTIONS,
    PREP_CALL_CLOSE_CONFIRM,
    PREP_CALL_CLOSE_PLANNED_MAX,
    PREP_CALL_DISCOVERY_KINDS,
    PREP_CALL_DISCOVERY_MAX,
    PREP_CALL_DISCOVERY_SERVES,
    PREP_CALL_EXPECTATIONS_MAX,
    PREP_CALL_PLAN_LABELS,
)
from app_modules.ai_pipelines.prompts.base import PromptParseError
from app_modules.ai_pipelines.prompts.prep_call.game_plan_v3 import planned_activity_refs
from app_modules.ai_pipelines.services.participant_refs import names_appearing_in_text


__all__ = ['validate_messages', 'validate_plan', 'validate_plan_v3']

_OPENING_KEYS = ('objective', 'time', 'client_agenda', 'our_agenda', 'expected_outcome')
_CLOSING_KEYS = ('next_step', 'with_whom', 'when', 'keep_control')
_CONVICTION_KEYS = ('needs_and_urgency', 'credibility', 'fit_and_value')
_ARGUMENT_KEYS = ('benefit', 'advantage', 'feature')
_CONTEXT_V3_KEYS = ('deal_stake', 'step_stake', 'to_validate')
_OPENING_V3_KEYS = ('purpose', 'context', 'time', 'hook')
# The lists whose entries name a participant by `ref`.
_REF_LISTS = ('participants', 'argumentation')


def validate_plan(parsed, *, people, last_names, has_campaign):
    """
    Validate a Game Plan v2 answer and return what is persisted.

    Args:
        parsed:       the JSON answer.
        people:       ActivityRoster of the activity (None: every ref unknown).
        last_names:   frozenset of normalised last names (never written).
        has_campaign: the pack carries a campaign block.

    Returns:
        (plan, counts) — plan: a copy with the dropped refs removed and
        campaign_diagnostic forced to None without a campaign; counts:
        {'unknown_refs': [...], 'ambiguous_refs': [...]}.

    Raises:
        PromptParseError — structure, a last name.
    """
    _check_structure(parsed)
    _refuse_last_names(parsed, last_names)

    plan = copy.deepcopy(parsed)
    counts = {'unknown_refs': [], 'ambiguous_refs': []}
    for key in _REF_LISTS:
        plan[key] = _resolved(plan[key], people, counts)
    if not has_campaign:
        plan['campaign_diagnostic'] = None
    return plan, counts


def validate_plan_v3(parsed, *, people, last_names, has_campaign, planned_activities):
    """
    Validate a Game Plan v3 answer and return what is persisted.

    Args:
        parsed:             the JSON answer.
        people:             ActivityRoster of the activity (None: every ref unknown).
        last_names:         frozenset of normalised last names (never written).
        has_campaign:       the pack carries a campaign block.
        planned_activities: the pack's planned_activities (R1).

    Returns:
        (plan, counts) — plan: a copy with the dropped refs and planned
        entries removed, campaign_diagnostic forced to None without a
        campaign, the questions ordered by `serves`; counts:
        {'unknown_refs', 'ambiguous_refs', 'unknown_planned_refs',
        'ambiguous_planned_refs', 'inconsistent_planned_refs'}.

    Raises:
        PromptParseError — structure, a bound, a last name.
    """
    _check_structure_v3(parsed)
    _refuse_last_names(parsed, last_names)

    plan = copy.deepcopy(parsed)
    counts = {
        'unknown_refs': [], 'ambiguous_refs': [],
        'unknown_planned_refs': [], 'ambiguous_planned_refs': [], 'inconsistent_planned_refs': [],
    }
    for key in _REF_LISTS:
        plan[key] = _resolved(plan[key], people, counts)
    close = plan['objective']['close']
    close['planned'] = _resolved_planned(close['planned'], planned_activities, counts)
    order = {serves: rank for rank, serves in enumerate(PREP_CALL_DISCOVERY_SERVES)}
    plan['discovery'] = sorted(plan['discovery'], key=lambda q: order[q['serves']])
    if not has_campaign:
        plan['campaign_diagnostic'] = None
    return plan, counts


def validate_messages(parsed, *, recipients, last_names, is_email):
    """
    Validate an AI-message answer (G11) and return what is persisted.

    Args:
        parsed:     the JSON answer ({'messages': [...]}).
        recipients: the pack's recipients [{'ref', 'language', ...}].
        last_names: frozenset of normalised last names (never written).
        is_email:   an email (subject required) or a LinkedIn message
                    (subject null).

    Returns:
        (messages, counts) — messages: {'messages': [...]} in the recipients'
        order, one per recipient at most; counts: {'unknown_refs',
        'ambiguous_refs', 'wrong_language_refs', 'missing_refs'}.

    Raises:
        PromptParseError — structure, a last name.
    """
    if not isinstance(parsed, dict) or not isinstance(parsed.get('messages'), list):
        raise PromptParseError('Missing or invalid "messages" (expected list).')
    for message in parsed['messages']:
        if not isinstance(message, dict):
            raise PromptParseError('Invalid "messages" entry.')
        for key in ('ref', 'language', 'body'):
            _require_str(message, key, 'messages.')
        if not message['body'].strip():
            raise PromptParseError('Empty "messages.body".')
        if is_email and (not isinstance(message.get('subject'), str) or not message['subject'].strip()):
            raise PromptParseError('Missing "messages.subject" for an email.')
    _refuse_last_names(parsed, last_names)

    expected = {r['ref']: r for r in recipients}
    counts = {'unknown_refs': [], 'ambiguous_refs': [], 'wrong_language_refs': [], 'missing_refs': []}
    per_ref = {}
    for message in parsed['messages']:
        per_ref[message['ref']] = per_ref.get(message['ref'], 0) + 1
    kept = {}
    for message in parsed['messages']:
        ref = message['ref']
        recipient = expected.get(ref)
        if recipient is None:
            counts['unknown_refs'].append(ref)
        elif per_ref[ref] > 1:
            counts['ambiguous_refs'].append(ref)
        elif message['language'].lower() != recipient['language'].lower():
            counts['wrong_language_refs'].append(ref)
        else:
            kept[ref] = {
                'ref': ref,
                'language': recipient['language'],
                # PROFILE / EXCHANGES / DEFAULT / OVERRIDE — the UI warns on
                # DEFAULT (no known language for that person).
                'language_source': recipient['source'],
                'subject': message['subject'] if is_email else None,
                'body': message['body'],
            }
    counts['missing_refs'] = [r['ref'] for r in recipients if r['ref'] not in kept]
    return {'messages': [kept[r['ref']] for r in recipients if r['ref'] in kept]}, counts


def _refuse_last_names(parsed, last_names):
    """THE refusal shared by the plan and the message (G10 / G11): a last
    name of the roster (data protection, TD-317)."""
    texts = list(_strings(parsed))
    written = names_appearing_in_text(last_names, '\n'.join(texts))
    if written:
        # The names themselves are not logged (the run's error_message).
        raise PromptParseError(f'The Game Plan writes {len(written)} last name(s).')


def _resolved(entries, people, counts):
    """Keep the entries whose ref designates ONE participant, once."""
    resolved = []
    for entry in entries:
        participant = people.participant_for_label(entry['ref']) if people is not None else None
        if participant is None:
            counts['unknown_refs'].append(entry['ref'])
            continue
        resolved.append((participant['identity'], entry))
    per_person = {}
    for identity, _entry in resolved:
        per_person[identity] = per_person.get(identity, 0) + 1
    kept = []
    for identity, entry in resolved:
        if per_person[identity] > 1:
            counts['ambiguous_refs'].append(entry['ref'])
            continue
        kept.append(entry)
    return kept


def _resolved_planned(entries, planned_activities, counts):
    """Keep the close's entries tied to the agenda without guessing: a
    CONFIRM designates ONE activity of the pack, once; a SCHEDULE none."""
    by_ref = planned_activity_refs(planned_activities)
    confirmed = []
    kept = []
    for entry in entries:
        ref = entry['activity']
        if entry['action'] != PREP_CALL_CLOSE_CONFIRM:
            if ref is not None:
                counts['inconsistent_planned_refs'].append(ref)
                continue
            kept.append({**entry, 'activity_id': None})
            continue
        if ref not in by_ref:
            counts['unknown_planned_refs'].append(ref)
            continue
        confirmed.append(ref)
        kept.append({**entry, 'activity_id': by_ref[ref]['id']})
    repeated = {ref for ref in confirmed if confirmed.count(ref) > 1}
    counts['ambiguous_planned_refs'].extend(ref for ref in confirmed if ref in repeated)
    return [entry for entry in kept if entry['activity'] not in repeated]


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _require_str(container, key, where):
    if not isinstance(container.get(key), str):
        raise PromptParseError(f'Missing or invalid "{where}{key}" (expected text).')


def _require_obj(container, key):
    value = container.get(key)
    if not isinstance(value, dict):
        raise PromptParseError(f'Missing or invalid "{key}" (expected object).')
    return value


def _require_list(container, key, where=''):
    value = container.get(key)
    if not isinstance(value, list):
        raise PromptParseError(f'Missing or invalid "{where}{key}" (expected list).')
    return value


def _check_structure(parsed):
    if not isinstance(parsed, dict):
        raise PromptParseError('The Game Plan must be a JSON object.')

    if not isinstance(parsed.get('context'), str) or not parsed['context'].strip():
        raise PromptParseError('Missing or invalid "context" (expected text).')

    for plan in _check_plans(_require_obj(parsed, 'objective')):
        _require_str(plan, 'goal', 'objective.plans.')
        _require_str(plan, 'success_criteria', 'objective.plans.')

    if not all(isinstance(e, str) for e in _require_list(parsed, 'client_expectations')):
        raise PromptParseError('Invalid "client_expectations" (expected a list of text).')

    opening = _require_obj(parsed, 'opening')
    for key in _OPENING_KEYS:
        _require_str(opening, key, 'opening.')

    discovery = _require_obj(parsed, 'discovery')
    for item in _require_list(discovery, 'missing_info', 'discovery.'):
        if not isinstance(item, dict):
            raise PromptParseError('Invalid "discovery.missing_info" entry.')
        _require_str(item, 'item', 'discovery.missing_info.')
        _require_str(item, 'question', 'discovery.missing_info.')
    conviction = discovery.get('conviction')
    if not isinstance(conviction, dict):
        raise PromptParseError('Missing or invalid "discovery.conviction" (expected object).')
    for axis in _CONVICTION_KEYS:
        reading = conviction.get(axis)
        if not isinstance(reading, dict):
            raise PromptParseError(f'Missing or invalid "discovery.conviction.{axis}".')
        _require_str(reading, 'reading', f'discovery.conviction.{axis}.')
        _require_str(reading, 'question', f'discovery.conviction.{axis}.')

    closing = _require_obj(parsed, 'closing')
    for key in _CLOSING_KEYS:
        _require_str(closing, key, 'closing.')

    _check_unchanged_sections(parsed)


def _require_enum(container, key, values, where):
    if container.get(key) not in values:
        raise PromptParseError(f'Invalid "{where}{key}" (one of {" / ".join(values)}).')


def _require_entries(container, key, keys, where='', bound=None):
    """A list of objects carrying `keys` as text, at most `bound` entries."""
    entries = _require_list(container, key, where)
    if bound is not None and len(entries) > bound:
        raise PromptParseError(f'Invalid "{where}{key}": at most {bound} entries.')
    for entry in entries:
        if not isinstance(entry, dict):
            raise PromptParseError(f'Invalid "{where}{key}" entry.')
        for field in keys:
            _require_str(entry, field, f'{where}{key}.')
    return entries


def _check_plans(objective):
    plans = _require_list(objective, 'plans', 'objective.')
    labels = [p.get('label') if isinstance(p, dict) else None for p in plans]
    if not plans or labels != list(PREP_CALL_PLAN_LABELS[:len(plans)]):
        raise PromptParseError(
            f'Invalid "objective.plans": 1 to {len(PREP_CALL_PLAN_LABELS)} plans, '
            f'labelled {" / ".join(PREP_CALL_PLAN_LABELS)} in that order.'
        )
    return plans


def _check_unchanged_sections(parsed):
    """argumentation / product_pitch / participants / campaign_diagnostic —
    the v2 sections, kept as is in v3 (the v2 checks)."""
    for target in _require_list(parsed, 'argumentation'):
        if not isinstance(target, dict) or not isinstance(target.get('ref'), str):
            raise PromptParseError('Invalid "argumentation" entry (expected {ref, arguments}).')
        arguments = _require_list(target, 'arguments', 'argumentation.')
        if len(arguments) > PREP_CALL_ARGUMENTS_MAX:
            raise PromptParseError(
                f'Invalid "argumentation": at most {PREP_CALL_ARGUMENTS_MAX} arguments per participant.'
            )
        for argument in arguments:
            if not isinstance(argument, dict):
                raise PromptParseError('Invalid "argumentation.arguments" entry.')
            for key in _ARGUMENT_KEYS:
                _require_str(argument, key, 'argumentation.arguments.')

    _require_entries(parsed, 'product_pitch', ('product', 'pitch'))
    _require_entries(parsed, 'participants', ('ref', 'angle'))

    if 'campaign_diagnostic' not in parsed:
        raise PromptParseError('Missing "campaign_diagnostic" (an object or null).')
    diagnostic = parsed['campaign_diagnostic']
    if diagnostic is not None:
        if not isinstance(diagnostic, dict):
            raise PromptParseError('Invalid "campaign_diagnostic" (an object or null).')
        _require_str(diagnostic, 'reading', 'campaign_diagnostic.')
        _require_str(diagnostic, 'next_move', 'campaign_diagnostic.')


def _check_structure_v3(parsed):
    if not isinstance(parsed, dict):
        raise PromptParseError('The Game Plan must be a JSON object.')

    context = _require_obj(parsed, 'context')
    for key in _CONTEXT_V3_KEYS:
        _require_str(context, key, 'context.')

    objective = _require_obj(parsed, 'objective')
    for plan in _check_plans(objective):
        _require_str(plan, 'goal', 'objective.plans.')
        _require_str(plan, 'success', 'objective.plans.')
    for item in _require_entries(objective, 'bring_back', ('item',), 'objective.'):
        _require_enum(item, 'kind', PREP_CALL_BRING_BACK_KINDS, 'objective.bring_back.')
    close = objective.get('close')
    if not isinstance(close, dict):
        raise PromptParseError('Missing or invalid "objective.close" (expected object).')
    _require_str(close, 'agreement', 'objective.close.')
    planned = _require_entries(
        close, 'planned', ('line',), 'objective.close.', bound=PREP_CALL_CLOSE_PLANNED_MAX,
    )
    for entry in planned:
        _require_enum(entry, 'action', PREP_CALL_CLOSE_ACTIONS, 'objective.close.planned.')
        if entry.get('activity') is not None and not isinstance(entry['activity'], str):
            raise PromptParseError('Invalid "objective.close.planned.activity" (a ref or null).')
        if 'activity' not in entry:
            raise PromptParseError('Missing "objective.close.planned.activity" (a ref or null).')

    _require_entries(parsed, 'expectations', ('point', 'how', 'why'), bound=PREP_CALL_EXPECTATIONS_MAX)

    opening = _require_obj(parsed, 'opening')
    for key in _OPENING_V3_KEYS:
        _require_str(opening, key, 'opening.')

    questions = _require_entries(
        parsed, 'discovery', ('info', 'question', 'basis'), bound=PREP_CALL_DISCOVERY_MAX,
    )
    for question in questions:
        _require_enum(question, 'kind', PREP_CALL_DISCOVERY_KINDS, 'discovery.')
        _require_enum(question, 'serves', PREP_CALL_DISCOVERY_SERVES, 'discovery.')

    _check_unchanged_sections(parsed)
