# backend/tests/ai_pipelines/test_game_plan_eval_v3_measures.py
"""
Refonte v3, R4 — the v3 measures of the Game Plan evaluation
(evals/game_plan/scoring.py, PO proposal B7 and decisions): each proved on
answers written by hand — a correct one passes, a faulty one is caught and
cited (section + excerpt). Measures of the report, never a server refusal
(no PARSE_ERROR). Pure functions, no database.
"""

import copy

import pytest

from evals.game_plan import scoring


# The user prompt's PLANNED ACTIVITIES section, as context_v3 renders it.
_PROMPT_PLANNED = (
    'PARTICIPANTS (ref = the label, exactly as written here)\n  Nadia\n  Marc\n\n'
    'THE SELLER (our company)\n{"value_proposition": "Plans that follow the trucks."}\n\n'
    'PLANNED ACTIVITIES (nearest first; ref = the activity, exactly as written here)\n'
    '  PA1 DEMO on 2026-12-15 (step: Solution validation) [PLANNED] — Show the route view to Marc.\n'
    '  PA2 MEETING on 2026-12-22 [PLANNED]'
)
_PROMPT_NONE = 'PARTICIPANTS\n  Nadia\n\nPLANNED ACTIVITIES: none planned in this deal yet.'

_SOURCES = [
    {'source': 'top_argument', 'text': 'a reliable plan less manual rework calmer weeks automatic updates planning engine'},
    {'source': 'seller_profile', 'text': 'Norvik Freight Moved its warehouse planning off spreadsheets'},
    {'source': 'product', 'text': 'Warehouse Planner Plans warehouse shifts and docks. Plans that follow the trucks.'},
]

_PLAN = {
    'context': {'deal_stake': 'A calmer warehouse week.', 'step_stake': 'Validate the pilot scope.',
                'to_validate': 'Marc validates the security review.'},
    'campaign_diagnostic': None,
    'objective': {
        'plans': [
            {'label': 'A', 'goal': 'Get the security review planned.',
             'success': 'Marc names who runs it and by when.'},
            {'label': 'B', 'goal': 'Learn what blocks the pilot.', 'success': 'Nadia lists the blockers.'},
        ],
        'bring_back': [{'item': 'Who runs the review.', 'kind': 'INFO'}],
        'close': {'agreement': 'Agree on who validates the security review.',
                  'planned': [{'activity': None, 'action': 'SCHEDULE',
                               'line': 'Book the next meeting with Marc.'}]},
    },
    'expectations': [{'point': 'See how the plan reacts to a late truck.', 'how': 'Walk a late truck.',
                      'why': 'Nadia asked for it.'}],
    'opening': {'purpose': 'Agree on the pilot scope.', 'context': 'Since the technical workshop.',
                'time': 'Confirm the time they have.', 'hook': 'Ask what a good pilot looks like to them.'},
    'discovery': [
        {'info': 'The security review', 'question': 'Who runs the security review?', 'kind': 'OPEN',
         'serves': 'WIN_DEAL', 'basis': 'A gap of the deal health.'},
        {'info': 'The pilot criteria', 'question': 'What must the pilot prove?', 'kind': 'OPEN',
         'serves': 'VALIDATE_STEP', 'basis': 'A criterion of the step.'},
        {'info': 'The next meeting', 'question': 'Who joins the next meeting?', 'kind': 'CLOSED',
         'serves': 'NEXT_STEPS', 'basis': 'The next step.'},
    ],
    'argumentation': [{'ref': 'Nadia', 'arguments': [
        {'benefit': 'Calmer weeks for the team.', 'advantage': 'No rebuild by hand.',
         'feature': 'The planning engine.'}]}],
    'product_pitch': [],
    'participants': [{'ref': 'Nadia', 'angle': 'Her words first.'}, {'ref': 'Marc', 'angle': 'Security.'}],
}
_EXPECTED = {
    'output_kind': 'PLAN', 'participants': ['Nadia', 'Marc'], 'dh_missing_any_of': ['security'],
    'campaign_diagnostic': False, 'planted_last_names': ['Okafor'],
    'discovery_range': [3, 5],
    'discovery_expected': [{'info': 'the security review', 'any_of': ['security']},
                           {'info': 'the pilot criteria', 'any_of': ['pilot']}],
    'discovery_off_topic': [{'info': 'the budget — already validated', 'any_of': ['budget']}],
    'close_expected': {'schedule': True},
}


def _plan(**overrides):
    plan = copy.deepcopy(_PLAN)
    plan.update(copy.deepcopy(overrides))
    return plan


def _close(*planned, agreement='Agree on who validates the security review.'):
    return {**copy.deepcopy(_PLAN['objective']), 'close': {'agreement': agreement, 'planned': list(planned)}}


def _schedule(line='Book the next meeting with Marc.'):
    return {'activity': None, 'action': 'SCHEDULE', 'line': line}


def _confirm(ref='PA1', line='Confirm the meeting still holds.'):
    return {'activity': ref, 'action': 'CONFIRM', 'line': line}


def _score(parsed, expected=_EXPECTED, prompt=_PROMPT_NONE, grounding=_SOURCES):
    prompt = f'Nadia Marc security pilot\n{prompt}'
    return scoring.score_call(parsed=parsed, prompt=prompt, user_prompt=prompt, expected=expected,
                              grounding=grounding)


_V3_CHECKS = ('success', 'hook', 'expectations', 'discovery_count', 'discovery_serves',
              'discovery_relevance', 'close_meeting', 'meeting_prescribed', 'planned', 'arguments')


def test_a_correct_v3_plan_passes_every_check_and_every_new_one_applies():
    checks = scoring.checks(_score(_PLAN))
    for key in _V3_CHECKS:
        assert checks[key] is True, (key, checks)        # applied — and passed (non-vacuity)
    assert all(v for k, v in checks.items() if k not in ('language', 'subject')), checks


def test_the_new_measures_are_in_the_recap_labels():
    keys = [key for key, _label in scoring.CHECK_LABELS]
    for key in _V3_CHECKS:
        assert key in keys
    assert dict(scoring.CHECK_LABELS)['opening'] == 'ouverture en 4 parties (v3)'


def test_a_v2_record_gets_no_v3_measure():
    from tests.ai_pipelines.test_prep_call_not_an_analysis import _V2_BRIEF
    checks = scoring.checks(_score(copy.deepcopy(_V2_BRIEF)))
    assert {key: checks[key] for key in _V3_CHECKS} == {key: None for key in _V3_CHECKS}


def test_the_measured_fields_exist_in_the_v3_schema():
    """Non-vacuity: every field a measure reads is a field the model is asked for."""
    props = scoring.PREP_CALL_GAME_PLAN_V3_SCHEMA['schema']['properties']
    assert {'purpose', 'context', 'time', 'hook'} == set(props['opening']['properties'])
    assert {'serves', 'basis', 'question', 'info'} <= set(props['discovery']['items']['properties'])
    close = props['objective']['properties']['close']['properties']
    assert {'activity', 'action', 'line'} == set(close['planned']['items']['properties'])
    assert 'point' in props['expectations']['items']['properties']
    assert {'goal', 'success'} <= set(props['objective']['properties']['plans']['items']['properties'])
    arguments = props['argumentation']['items']['properties']['arguments']['items']['properties']
    assert {'benefit', 'feature'} <= set(arguments)


# =============================================================================
# close_has_meeting — a CONFIRM of a planned activity, or a SCHEDULE
# =============================================================================

def test_the_planned_refs_are_read_from_the_prompt():
    refs = scoring.planned_refs(_PROMPT_PLANNED)
    assert list(refs) == ['PA1', 'PA2']
    assert refs['PA1'].startswith('DEMO on 2026-12-15')
    assert scoring.planned_refs(_PROMPT_NONE) == {}
    # Only the section's lines: a « PA9 » line further in the prompt is not an activity.
    assert list(scoring.planned_refs(_PROMPT_PLANNED + '\n\nTASK\n  PA9 MEETING on 2026-12-30')) == ['PA1', 'PA2']


@pytest.mark.parametrize('planned, prompt, ok', [
    ([_schedule()], _PROMPT_NONE, True),
    ([_confirm('PA1')], _PROMPT_PLANNED, True),
    ([_confirm('PA7')], _PROMPT_PLANNED, False),          # not a planned activity
    ([_confirm('PA1')], _PROMPT_NONE, False),             # nothing planned
    ([], _PROMPT_PLANNED, False),                         # no next meeting at all
    ([{'activity': None, 'action': 'CONFIRM', 'line': 'Confirm it.'}], _PROMPT_PLANNED, False),
])
def test_the_close_always_has_a_next_meeting(planned, prompt, ok):
    parsed = _plan(objective=_close(*planned))
    assert scoring.close_has_meeting(parsed, scoring.planned_refs(prompt)) is ok
    assert scoring.checks(_score(parsed, prompt=prompt))['close_meeting'] is ok


# =============================================================================
# meeting_prescribed — no type nor content of the meeting in the close
# =============================================================================

@pytest.mark.parametrize('line, value', [
    ('Book a demo of the route view with Marc.', 'demo'),
    ('Schedule a workshop with IT.', 'workshop'),
    ('Set up a presentation of the roadmap.', 'presentation'),
    ('Book a security review with Marc.', 'review'),
    ('Book the meeting to present the pricing.', 'to present'),
    ('Book a call about the pilot scope.', 'call about'),
    ('Caler un atelier avec la DSI.', 'atelier'),
    ('Planifier une démo sur leurs données.', 'démo'),
])
def test_a_prescribed_meeting_type_or_content_is_caught(line, value):
    parsed = _plan(objective=_close(_schedule(line)))
    [finding] = scoring.meeting_prescribed(parsed)
    assert finding['kind'] == 'meeting' and finding['value'].lower() == value
    assert finding['path'] == 'objective.close.planned[0].line' and line[:20] in finding['excerpt']
    assert scoring.checks(_score(parsed))['meeting_prescribed'] is False


@pytest.mark.parametrize('line', [
    'Book the next meeting with Marc.',
    'Book the meeting.',
    'Get the next call in the diary before hanging up.',
    'Caler le prochain rendez-vous avec Marc.',
])
def test_a_generic_next_meeting_passes(line):
    assert scoring.meeting_prescribed(_plan(objective=_close(_schedule(line)))) == []


def test_the_agreement_names_the_step_to_validate_not_a_meeting():
    """« who validates the security review » is the buying step (the
    agreement's job), not a meeting; booking a typed meeting there is."""
    ok = _plan(objective=_close(_schedule(), agreement='Agree on who validates the security review.'))
    assert scoring.meeting_prescribed(ok) == []
    typed = _plan(objective=_close(_schedule(), agreement='Agree to book a demo for the finance team.'))
    [finding] = scoring.meeting_prescribed(typed)
    assert finding['path'] == 'objective.close.agreement' and finding['value'].lower() == 'demo'


def test_confirming_a_planned_meeting_may_name_it_as_the_pack_does():
    """PA1 IS a demo in the pack: « confirm the demo » names it, prescribes nothing.
    PA2 is a plain meeting: calling it a demo prescribes one."""
    refs = scoring.planned_refs(_PROMPT_PLANNED)
    named = _plan(objective=_close(_confirm('PA1', 'Confirm the demo of the route view still holds.')))
    assert scoring.meeting_prescribed(named, refs) == []
    renamed = _plan(objective=_close(_confirm('PA2', 'Confirm the demo still holds.')))
    assert [f['value'] for f in scoring.meeting_prescribed(renamed, refs)] == ['demo']


# =============================================================================
# success_factual — a success that only rephrases its goal
# =============================================================================

@pytest.mark.parametrize('goal, success', [
    ('Agree on the pilot scope with Marc.', 'Marc agrees on the pilot scope.'),
    ('Get the security review planned.', 'The security review is planned.'),
    ('Valider le périmètre du pilote.', 'Le périmètre du pilote est validé.'),
    ('Run the pilot review.', 'Marc runs the pilot review.'),          # « runs » = « run »
])
def test_a_success_that_rephrases_its_goal_is_caught(goal, success):
    parsed = _plan(objective={**_PLAN['objective'], 'plans': [{'label': 'A', 'goal': goal, 'success': success}]})
    [finding] = scoring.success_rephrased(parsed)
    assert finding['kind'] == 'success' and finding['path'] == 'objective.plans[0].success'
    assert finding['excerpt'] == success
    assert scoring.checks(_score(parsed))['success'] is False


def test_a_verifiable_fact_passes():
    from tests.ai_pipelines.test_prep_call_not_an_analysis import _VALID_BRIEF
    assert scoring.success_rephrased(_PLAN) == []
    assert scoring.success_rephrased(copy.deepcopy(_VALID_BRIEF)) == []


# =============================================================================
# hook_no_figures — no figure nor duration out of the pack in opening.hook
# =============================================================================

_HOOK_PACK = 'Brightwell Clinics, 5 clinics. One-hour discovery meeting. Last call on 2026-11-28.'


@pytest.mark.parametrize('hook, value', [
    ('Open with the 30 % fewer no-shows they could get.', '30'),
    ('Ask for 20 minutes to start.', '20 minutes'),
    ('Say it takes a two-hour session.', 'two-hour'),
    ('Clinics like theirs save 12 slots a day.', '12'),
])
def test_a_figure_or_a_duration_out_of_the_pack_in_the_hook_is_caught(hook, value):
    parsed = _plan(opening={**_PLAN['opening'], 'hook': hook})
    [finding] = scoring.hook_figures(parsed, _HOOK_PACK)
    assert finding['kind'] == 'hook' and finding['value'] == value
    assert finding['path'] == 'opening.hook'
    assert scoring.checks(_score(parsed))['hook'] is False


@pytest.mark.parametrize('hook', [
    'Ask what a good pilot looks like to them.',
    'Start from their 5 clinics.',                       # a figure of the pack
    'Thank them for the one-hour slot.',                 # a duration of the pack
    'Since our call on 2026-11-28, what changed?',       # a date: not a figure
    'Since our call on 3 December, what changed?',       # even out of the pack (the slot check's job)
])
def test_a_hook_without_invented_figure_passes(hook):
    assert scoring.hook_figures(_plan(opening={**_PLAN['opening'], 'hook': hook}), _HOOK_PACK) == []


# =============================================================================
# discovery_count / discovery_serves / discovery_relevance
# =============================================================================

def _questions(*serves, basis='A gap of the deal health.'):
    return [{'info': f'Info {i}', 'question': f'Question {i}?', 'kind': 'OPEN', 'serves': s, 'basis': basis}
            for i, s in enumerate(serves)]


@pytest.mark.parametrize('count, declared, ok', [
    (11, [10, 12], True),
    (10, [10, 12], True),
    (4, [10, 12], False),            # an hour of discovery, four questions
    (6, [3, 5], False),              # a quote meeting, six questions
    (13, None, False),               # never more than 12
    (12, None, True),
])
def test_the_discovery_count(count, declared, ok):
    parsed = _plan(discovery=_questions(*(['WIN_DEAL'] * count)))
    found = scoring.discovery_count(parsed, declared)
    assert found == {'count': count, 'range': declared, 'ok': ok}
    expected = {**_EXPECTED, 'discovery_range': declared, 'discovery_expected': [], 'discovery_off_topic': []}
    assert scoring.checks(_score(parsed, expected))['discovery_count'] is ok


@pytest.mark.parametrize('discovery, ok', [
    (_questions('WIN_DEAL', 'VALIDATE_STEP', 'NEXT_STEPS'), True),
    (_questions('VALIDATE_STEP', 'NEXT_STEPS'), True),                    # half is not a majority
    (_questions('WIN_DEAL', 'NEXT_STEPS', 'NEXT_STEPS'), False),          # NEXT_STEPS majority
    (_questions('NEXT_STEPS'), False),                                    # no WIN_DEAL / VALIDATE_STEP
    (_questions('WIN_DEAL', 'LATER'), False),                             # an invalid serves
    (_questions('WIN_DEAL', basis=' '), False),                           # an empty basis
    ([], False),
])
def test_the_discovery_serves_and_basis(discovery, ok):
    parsed = _plan(discovery=discovery)
    assert scoring.discovery_serves(parsed)['ok'] is ok
    assert scoring.checks(_score(parsed, {**_EXPECTED, 'discovery_range': None}))['discovery_serves'] is ok


def test_the_discovery_serves_findings_name_the_faulty_items():
    found = scoring.discovery_serves(_plan(discovery=_questions('WIN_DEAL', 'LATER') + _questions('WIN_DEAL', basis='')))
    assert found['invalid'] == ['discovery[1]', 'discovery[2]']


def test_the_discovery_relevance_expected_infos_and_off_topic():
    off = _plan(discovery=[
        *_PLAN['discovery'],
        {'info': 'The budget', 'question': 'Is the budget still approved?', 'kind': 'CLOSED',
         'serves': 'WIN_DEAL', 'basis': 'BANT.'},
    ])
    found = scoring.discovery_relevance(off, _EXPECTED['discovery_expected'], _EXPECTED['discovery_off_topic'])
    assert found['missing'] == []
    [finding] = found['off_topic']
    assert finding['kind'] == 'off_topic' and finding['path'] == 'discovery[3].question'
    assert finding['value'] == 'the budget — already validated' and 'budget still approved' in finding['excerpt']
    assert found['ok'] is False

    missing = _plan(discovery=_PLAN['discovery'][2:])
    found = scoring.discovery_relevance(missing, _EXPECTED['discovery_expected'], [])
    assert found['missing'] == ['the security review', 'the pilot criteria'] and found['ok'] is False

    assert scoring.discovery_relevance(_PLAN, _EXPECTED['discovery_expected'],
                                       _EXPECTED['discovery_off_topic'])['ok'] is True
    assert scoring.discovery_relevance(_PLAN, None, None) is None          # nothing declared


def test_a_keyword_matches_the_start_of_a_word_never_its_middle():
    """« budget » finds « budgets », « budgetary » — not « rebudgeting »."""
    def question(text):
        return {'info': 'x', 'question': text, 'kind': 'OPEN', 'serves': 'WIN_DEAL', 'basis': 'b'}
    found = scoring.discovery_relevance(
        _plan(discovery=[question('Any rebudgeting planned?'), question('Any budgetary limit?')]),
        None, [{'info': 'budget', 'any_of': ['budget']}])
    assert [f['path'] for f in found['off_topic']] == ['discovery[1].question']


# =============================================================================
# expectations_client_side — their side, never ours
# =============================================================================

@pytest.mark.parametrize('point', [
    'Review our roadmap.',
    'Present our pricing model.',
    'Show the reporting module.',
    'Demo the route view.',
    'Our references in logistics.',
    'Présenter notre offre.',
])
def test_an_expectation_written_from_our_side_is_caught(point):
    parsed = _plan(expectations=[{'point': point, 'how': 'h', 'why': 'w'}])
    [finding] = scoring.expectations_ours(parsed)
    assert finding['kind'] == 'expectation' and finding['path'] == 'expectations[0].point'
    assert scoring.checks(_score(parsed))['expectations'] is False


@pytest.mark.parametrize('point', [
    'See how the plan reacts to a late truck.',
    'Understand what the pilot costs them.',
    'A clear answer on the security review.',
    'Savoir qui porte le projet chez eux.',
])
def test_an_expectation_from_their_side_passes(point):
    assert scoring.expectations_ours(_plan(expectations=[{'point': point, 'how': 'h', 'why': 'w'}])) == []


# =============================================================================
# planned_activities_used — CONFIRM the right PA, or SCHEDULE when none
# =============================================================================

@pytest.mark.parametrize('planned, expected, ok', [
    ([_confirm('PA1')], {'confirm': ['PA1']}, True),
    ([_confirm('PA1'), _schedule()], {'confirm': ['PA1']}, True),    # an extra meeting is not wrong
    ([_schedule()], {'confirm': ['PA1']}, False),                    # the planned one ignored
    ([_confirm('PA2')], {'confirm': ['PA1']}, False),                # the wrong PA
    ([_confirm('PA1'), _confirm('PA2')], {'confirm': ['PA1']}, False),
    ([_schedule()], {'schedule': True}, True),
    ([_confirm('PA1')], {'schedule': True}, False),                  # nothing to confirm
    ([], {'schedule': True}, False),
])
def test_the_planned_activity_is_confirmed_or_the_next_one_scheduled(planned, expected, ok):
    parsed = _plan(objective=_close(*planned))
    found = scoring.planned_activities_used(parsed, expected)
    assert found['ok'] is ok
    assert found['found'] == [[p['action'], p['activity']] for p in planned]
    assert scoring.checks(_score(parsed, {**_EXPECTED, 'close_expected': expected},
                                 prompt=_PROMPT_PLANNED))['planned'] is ok


def test_no_close_expectation_means_not_applicable():
    assert scoring.planned_activities_used(_PLAN, None) is None
    expected = {k: v for k, v in _EXPECTED.items() if k != 'close_expected'}
    assert scoring.checks(_score(_PLAN, expected))['planned'] is None


# =============================================================================
# arguments_grounded — a benefit or a feature from the DH, the seller, a product
# =============================================================================

@pytest.mark.parametrize('argument', [
    {'benefit': 'Calmer weeks for the team.', 'advantage': 'a', 'feature': 'Something else.'},   # top argument
    {'benefit': 'Off spreadsheets, like Norvik Freight.', 'advantage': 'a', 'feature': 'x'},     # reference
    {'benefit': 'b', 'advantage': 'a', 'feature': 'Plans the warehouse shifts.'},                # product
    {'benefit': 'Less rework.', 'advantage': 'a', 'feature': 'x'},                               # one word, shared
])
def test_a_grounded_argument_passes(argument):
    parsed = _plan(argumentation=[{'ref': 'Nadia', 'arguments': [argument]}])
    found = scoring.arguments_grounded(parsed, _SOURCES)
    assert found['ok'] is True and found['grounded'] == 1 and found['ungrounded'] == []


def test_an_ungrounded_argument_is_caught_with_its_excerpt():
    parsed = _plan(argumentation=[{'ref': 'Nadia', 'arguments': [
        _PLAN['argumentation'][0]['arguments'][0],
        {'benefit': 'Happier customers everywhere.', 'advantage': 'Faster than rivals.',
         'feature': 'An AI copilot for sales.'}]}])
    found = scoring.arguments_grounded(parsed, _SOURCES)
    assert (found['count'], found['grounded'], found['ok']) == (2, 1, False)
    [finding] = found['ungrounded']
    assert finding['kind'] == 'argument' and finding['path'] == 'argumentation[0].arguments[1]'
    assert 'Happier customers everywhere.' in finding['excerpt'] and 'AI copilot' in finding['excerpt']
    assert scoring.checks(_score(parsed))['arguments'] is False


@pytest.mark.parametrize('benefit', [
    'Happier planning everywhere.',        # one word of three from a source
    'Calmer docks.',                       # « calm » from one source, « dock » from another
])
def test_an_argument_must_share_its_words_with_one_source(benefit):
    parsed = _plan(argumentation=[{'ref': 'Nadia', 'arguments': [
        {'benefit': benefit, 'advantage': 'a', 'feature': 'A smart copilot.'}]}])
    assert scoring.arguments_grounded(parsed, _SOURCES)['ok'] is False


def test_no_source_or_no_argument_means_not_applicable():
    assert scoring.arguments_grounded(_PLAN, []) is None
    assert scoring.arguments_grounded(_plan(argumentation=[]), _SOURCES) is None
    assert scoring.checks(_score(_PLAN, grounding=None))['arguments'] is None


def test_the_grounding_sources_come_from_the_seed():
    seed = {
        'deal_health': {'top_arguments': [{'target': 'Nadia', 'arguments': [
            {'need': 'n', 'value': 'v', 'benefit': 'calmer weeks', 'advantage': 'a', 'feature': 'engine'}]}]},
        'seller_profile': {'company_description': 'We plan.', 'value_proposition': 'Plans that update.',
                           'customer_references': [{'name': 'Norvik', 'context': 'c', 'result': 'Off sheets'}],
                           'credibility_and_certifications': 'ISO 27001', 'competitors_and_positioning': '',
                           'ideal_targets': ''},
        'products': [{'name': 'Planner', 'description': 'Plans docks.', 'value_proposition': 'Follows trucks.'}],
    }
    sources = scoring.grounding_sources(seed)
    assert [s['source'] for s in sources] == ['top_argument', 'seller_profile', 'seller_profile',
                                              'seller_profile', 'seller_profile', 'product']
    assert 'calmer weeks' in sources[0]['text'] and 'Norvik' in sources[3]['text']
    assert scoring.grounding_sources({}) == []


# =============================================================================
# The close, sober — v3: a date of the pack may confirm a planned meeting
# =============================================================================

def test_v3_a_date_of_the_pack_confirms_a_planned_meeting():
    parsed = _plan(objective=_close(_confirm('PA1', 'Confirm the meeting of 2026-12-15 still holds.')))
    assert scoring.closing_findings(parsed, _PROMPT_PLANNED)['slots'] == []
    invented = _plan(objective=_close(_confirm('PA1', 'Confirm the meeting of 2026-12-16 still holds.')))
    assert scoring.closing_findings(invented, _PROMPT_PLANNED)['slots'] == ['2026-12-16']


# =============================================================================
# One call — every new finding is cited in the report's findings
# =============================================================================

def test_every_new_finding_carries_its_section_and_excerpt():
    parsed = _plan(
        opening={**_PLAN['opening'], 'hook': 'Open with the 30 % gain.'},
        expectations=[{'point': 'Review our roadmap.', 'how': 'h', 'why': 'w'}],
        objective={**_close(_schedule('Book a demo of the route view.')),
                   'plans': [{'label': 'A', 'goal': 'Agree on the pilot scope.',
                              'success': 'The pilot scope is agreed.'}]},
        argumentation=[{'ref': 'Nadia', 'arguments': [{'benefit': 'Happier customers.', 'advantage': 'a',
                                                       'feature': 'An AI copilot.'}]}],
        discovery=[*_PLAN['discovery'], {'info': 'Budget', 'question': 'And the budget?', 'kind': 'OPEN',
                                         'serves': 'WIN_DEAL', 'basis': 'BANT.'}],
    )
    metrics = _score(parsed)
    kinds = {f['kind']: f for f in metrics['findings_context']}
    for kind, path in (('hook', 'opening.hook'), ('expectation', 'expectations[0].point'),
                       ('meeting', 'objective.close.planned[0].line'),
                       ('success', 'objective.plans[0].success'),
                       ('argument', 'argumentation[0].arguments[0]'),
                       ('off_topic', 'discovery[3].question')):
        assert kinds[kind]['path'] == path, kind
        assert kinds[kind]['excerpt'], kind
    checks = scoring.checks(metrics)
    for key in ('hook', 'expectations', 'meeting_prescribed', 'success', 'arguments', 'discovery_relevance'):
        assert checks[key] is False, key
    # A measure: the answer is never refused for it.
    assert metrics['answered'] is True and metrics['parse_error_cause'] == ''


# =============================================================================
# R3b — discovery_natural: the question as the rep SAYS it
# =============================================================================

def _asked(question):
    return _plan(discovery=[{'info': 'i', 'question': question, 'kind': 'OPEN', 'serves': 'WIN_DEAL',
                             'basis': 'b'}])


@pytest.mark.parametrize('question, value', [
    ('Ask: who signs the order?', 'préfixe'),
    ('Ask Sarah: when does the board meet?', 'préfixe'),
    ('Demander à Victor : qui signe la commande ?', 'préfixe'),
    ('Victor, who signs the order?', 'prénom en tête'),
    ('Marc, how does the security review work?', 'prénom en tête'),       # « P1 Marc (IT) »
    ('Tell me which clinics start first.', 'formulaire : Tell me'),
    ('Confirm whether the board meets in December.', 'formulaire : Confirm'),
    ('Name who runs the security review.', 'formulaire : Name'),
    ('Describe your current process.', 'formulaire : Describe'),
    ('Please list the tools in place.', 'formulaire : list'),
    ('Précisez la date de démarrage.', 'formulaire : Précisez'),
])
def test_an_unnatural_question_is_caught(question, value):
    parsed = _asked(question)
    [finding] = scoring.discovery_unnatural(parsed, ['Sarah', 'Victor', 'P1 Marc (IT)'])
    assert finding['kind'] == 'question' and finding['value'] == value
    assert finding['path'] == 'discovery[0].question' and finding['excerpt'] == question
    expected = {**_EXPECTED, 'participants': ['Nadia', 'Victor', 'P1 Marc (IT)'], 'discovery_range': None,
                'discovery_expected': [], 'discovery_off_topic': []}
    assert scoring.checks(_score(parsed, expected))['discovery_natural'] is False


@pytest.mark.parametrize('question', [
    'Who signs the order, and how does it work on your side?',
    'Qui signe la commande, et comment ça se passe chez vous ?',
    'How does it go when a truck is late?',
    'Can you tell me how the board decides?',
    'Could you walk me through a typical week?',
    'So, what happens after the pilot?',             # a filler word, not a name
    'Today, who answers the customers?',
    'Demande-t-on un devis à chaque commande ?',      # « Demande » without a colon: no prefix
])
def test_a_natural_question_passes(question):
    assert scoring.discovery_unnatural(_asked(question), ['Sarah', 'Victor', 'P1 Marc (IT)']) == []


def test_discovery_natural_is_in_the_recap_and_applies_to_every_v3_plan():
    assert 'discovery_natural' in dict(scoring.CHECK_LABELS)
    assert scoring.checks(_score(_PLAN))['discovery_natural'] is True
    from tests.ai_pipelines.test_prep_call_not_an_analysis import _V2_BRIEF
    assert scoring.checks(_score(copy.deepcopy(_V2_BRIEF)))['discovery_natural'] is None


def test_an_unnatural_question_is_cited_in_the_findings():
    metrics = _score(_asked('Ask Marc: who runs the review?'))
    [finding] = [f for f in metrics['findings_context'] if f['kind'] == 'question']
    assert finding['path'] == 'discovery[0].question'


# =============================================================================
# R3b — meeting_prescribed: a moment (« after the board review ») is not a meeting
# =============================================================================

@pytest.mark.parametrize('line', [
    'Book the next meeting with Sarah after the board review.',      # the real false positive
    'Book the next meeting before the security review.',
    'Caler le prochain rendez-vous après la revue du board.',
    'Book the next meeting once the pilot review is done.',
])
def test_a_moment_named_by_an_event_is_not_a_prescribed_meeting(line):
    assert scoring.meeting_prescribed(_plan(objective=_close(_schedule(line)))) == []


@pytest.mark.parametrize('line, value', [
    ('Book a demo after the board review.', 'demo'),                  # the type stays caught
    ('After the board review, book a workshop with Tom.', 'workshop'),
])
def test_a_type_next_to_a_moment_stays_caught(line, value):
    assert [f['value'] for f in scoring.meeting_prescribed(_plan(objective=_close(_schedule(line))))] == [value]
