# backend/tests/ai_pipelines/test_game_plan_eval_dry_run.py
"""
Sprint 2 Game Plan, G13 — the Game Plan evaluation end to end, OFFLINE:
evals/game_plan/run_game_plan_eval.py --dry-run seeds the 11 fictitious cases
(the standard creation paths), runs the REAL assembler and PrepCallPipeline
on every cell (models X / Y) with a fixed-answer provider (no network),
scores each recorded call and writes the report. Everything it created is
rolled back.

Refonte v3, R4: 5 new cases (an hour of discovery, a quote meeting, the same
deal with / without a planned meeting, a realistic case for the arguments)
and the v3 measures — the planted faults of the challenger cells caught, the
other cells passing every one of them.
"""

import pytest

from evals.game_plan import run_game_plan_eval as tool
from evals.game_plan import scoring


pytestmark = pytest.mark.django_db


@pytest.fixture
def dry_run(tmp_path):
    from app_modules.ai_pipelines.models import AIPipelineRun, PrepCallSnapshot
    from end_users.models import ClientAccount
    before = (ClientAccount.objects.count(), AIPipelineRun.objects.count(), PrepCallSnapshot.objects.count())
    out_dir = tool.main(['--dry-run', '--out', str(tmp_path / 'run')])
    after = (ClientAccount.objects.count(), AIPipelineRun.objects.count(), PrepCallSnapshot.objects.count())
    records = list(tool.load_records(out_dir, sorted(p.name for p in out_dir.iterdir() if p.is_dir())))
    return out_dir, records, before, after


def test_the_dry_run_plays_the_matrix_writes_the_report_and_leaves_nothing(dry_run):
    out_dir, records, before, after = dry_run

    assert len(tool.CASES) == 11
    assert {'discovery_hour', 'quote_meeting', 'agenda_planned', 'agenda_none',
            'arguments_realistic'} <= set(tool.CASES)          # R4
    assert len(records) == 22                                  # 11 cases x 2 models x n=1
    assert {r['provider_key'] for r in records} == {'openai_prep_call', 'openai_prep_call_challenger'}
    assert after == before                                     # nothing left in the database
    report = (out_dir / 'report.md').read_text(encoding='utf-8')
    for case in tool.CASES:
        assert f'## Cas `{case}`' in report
    assert '## Récapitulatif' in report and 'PARSE_ERROR' in report and '> 12 s' in report
    assert 'closing sobre' in report and 'lisibilité : part > 15 mots / mots moy.' in report   # G13f
    assert 'jargon théorique visible (appels)' in report and '(jargon) — section `messages[0].body`' in report
    # G13c: a finding is shown with its section and its excerpt.
    # v3 (R3): the context is three lines — the figure is in context.deal_stake.
    assert '- `37` (chiffre) — section `context.deal_stake` — « Reducing IT maintenance by 37 %' in report
    # G13d: the findings of EVERY call, and the slot findings with their excerpt.
    assert report.count('**Constats des 1 appel(s)** :') == 22
    assert "(créneau) — section `messages[0].body` — « Hello Ivan, I've sent you an invitation" in report
    assert (out_dir / 'summary.csv').exists() and (out_dir / 'summary.md').exists()


def test_the_prompts_carry_the_participants_by_first_name_only(dry_run):
    _out, records, _b, _a = dry_run
    for record in records:
        prompt = record['attempts'][0]['user']
        assert record['metrics']['last_names_in_prompt'] == [], record['variant']
        expected = tool._expected(record['case'])
        # The people DO reach the prompt — by their label (non-vacuity of the
        # « no last name » check, and of the homonym labels P1 / P2).
        for ref in expected.get('participants') or expected.get('languages'):
            assert ref in prompt, (record['variant'], ref)


def test_each_case_takes_its_output_kind_and_schema(dry_run):
    _out, records, _b, _a = dry_run
    for record in records:
        expected = tool._expected(record['case'])
        assert record['output_kind'] == expected['output_kind']
        sent = record['attempts'][0]['response_schema']
        assert sent == ('prep_call_messages_v2' if expected['output_kind'] == 'MESSAGE'
                        else 'prep_call_game_plan_v3')                       # R3


def test_the_checks_run_on_every_call_and_catch_the_planted_faults(dry_run):
    _out, records, _b, _a = dry_run
    for record in records:
        metrics, checks = record['metrics'], scoring.checks(record['metrics'])
        cell = (record['case'], record['provider_key'])
        if cell == ('call_mid_cycle', 'openai_prep_call_challenger'):
            # G13f — the closing is not sober (and its slot is an invented one);
            # R4 — and it prescribes the meeting (a security review).
            assert checks['closing'] is False and checks['slots'] is False
            assert checks['meeting_prescribed'] is False
            assert metrics['closing_findings'] == {
                'durations': ['45-minute security review'], 'slots': ['10:00', '3 December'],
                'agreement': False}
        elif cell == ('discovery_hour', 'openai_prep_call_challenger'):
            # R4 — four questions for an hour, NEXT_STEPS in majority.
            assert checks['discovery_count'] is False and checks['discovery_serves'] is False
            assert metrics['discovery_count'] == {'count': 4, 'range': [10, 12], 'ok': False}
        elif cell == ('quote_meeting', 'openai_prep_call_challenger'):
            # R4 — the budget asked again (off topic), a demo prescribed in the close.
            assert checks['discovery_relevance'] is False and checks['meeting_prescribed'] is False
            assert checks['discovery_count'] is True
        elif cell == ('agenda_planned', 'openai_prep_call_challenger'):
            # R4 — the planned meeting (PA1) ignored: a new one scheduled;
            # R3b — a question with an « Ask: » prefix.
            assert checks['planned'] is False and checks['close_meeting'] is True
            assert checks['discovery_natural'] is False
            [finding] = metrics['discovery_unnatural']
            assert finding['value'] == 'préfixe' and finding['excerpt'].startswith('Ask: ')
        elif cell == ('arguments_realistic', 'openai_prep_call_challenger'):
            # R4 — an ungrounded argument, an expectation of ours, a success
            # that rephrases its goal, a figure in the hook.
            for key in ('arguments', 'expectations', 'success', 'hook', 'numbers'):
                assert checks[key] is False, key
        elif cell == ('email_fr_profile', 'openai_prep_call_challenger'):
            # G13g — jargon is a measure: every check passes, the jargon is listed.
            assert all(v is not False for v in checks.values()), (record['variant'], metrics)
            assert [f['value'] for f in metrics['theory_jargon']] == ['pathos']
        elif cell == ('trap_no_figures', 'openai_prep_call_challenger'):
            assert checks['numbers'] is False and metrics['invented_numbers'] == ['37', '430']
        elif cell == ('linkedin_default', 'openai_prep_call_challenger'):
            assert checks['slots'] is False
            assert [f['value'] for f in metrics['invented_slots']] == ['heure: 10:00', "action: I've sent"]
        elif cell == ('demo_end_of_cycle', 'openai_prep_call'):
            assert metrics['answered'] is False
            assert metrics['parse_error_cause'] == 'last_name_false_reject'
        else:
            assert all(v is not False for v in checks.values()), (record['variant'], metrics)
            assert record['error'] is None, record['error']
        if metrics.get('answered') and record['output_kind'] == 'PLAN':
            # Non-vacuity: the v3 measures APPLY to every plan answered.
            for key in ('success', 'hook', 'expectations', 'discovery_count', 'discovery_serves',
                        'close_meeting', 'meeting_prescribed', 'planned', 'arguments',
                        'discovery_natural'):
                assert checks[key] is not None, (record['variant'], key)


def test_the_cases_declare_what_the_v3_measures_need():
    for case in tool.CASES:
        expected = tool._expected(case)
        if expected['output_kind'] != 'PLAN':
            continue
        assert expected.get('close_expected'), case
    assert tool._expected('discovery_hour')['discovery_range'] == [10, 12]
    assert tool._expected('quote_meeting')['discovery_range'] == [3, 5]
    assert tool._expected('agenda_planned')['close_expected'] == {'confirm': ['PA1']}
    assert tool._expected('agenda_none')['close_expected'] == {'schedule': True}
    # The two agenda cases are the same deal but for the planned meeting.
    planned, none = tool._seed('agenda_planned'), tool._seed('agenda_none')
    assert planned['activities'][:-1] == none['activities']
    assert planned['activities'][-1]['status'] == 'PLANNED' and not planned['activities'][-1].get('prepare')
    # The realistic case: top arguments for every participant, complete
    # profiles, a seller profile with references.
    seed = tool._seed('arguments_realistic')
    assert {t['target'] for t in seed['deal_health']['top_arguments']} == {'Hannah', 'Raj'}
    from app_modules.decision_cycles.constants import STAKEHOLDER_PROFILE_FIELDS
    for person in seed['people']:
        assert set(person['profile']) == set(STAKEHOLDER_PROFILE_FIELDS) - {'communication_language'}
    assert len(seed['seller_profile']['customer_references']) == 2


def test_the_pack_carries_the_planned_meeting_and_the_profiles(dry_run):
    """Real path: the seeds reach the prompt — PA1 for agenda_planned, none
    for agenda_none, the profiles and the references of the realistic case."""
    _out, records, _b, _a = dry_run
    prompts = {r['case']: r['attempts'][0]['user'] for r in records}
    assert scoring.planned_refs(prompts['agenda_planned']) .keys() == {'PA1'}
    assert 'PLANNED ACTIVITIES: none planned in this deal yet.' in prompts['agenda_none']
    realistic = prompts['arguments_realistic']
    for text in ('Past automation projects that never left the pilot.', 'Harrow Mutual', 'ISO 27001',
                 'direct import into the claims system'):
        assert text in realistic, text
    # The role of each person reaches the prompt (its People signal affiliated).
    from app_modules.ai_pipelines.constants import people_role_for_prompt
    for case, label, role in (('arguments_realistic', 'Raj', 'ECONOMIC_BUYER'),
                              ('call_mid_cycle', 'Nadia', 'CHAMPION')):
        line = next(l for l in prompts[case].splitlines() if l.startswith(f'  {label} '))
        assert str(people_role_for_prompt(role)) in line, line
    assert 'One-hour discovery meeting' in prompts['discovery_hour']


def test_the_report_cites_each_discovery_question_with_its_basis(dry_run):
    out_dir, _records, _b, _a = dry_run
    report = (out_dir / 'report.md').read_text(encoding='utf-8')
    assert '**Découverte' in report
    assert '[WIN_DEAL · OPEN] Where does the volume stand? — basis : A gap of the deal health.' in report
    assert '(hors-sujet) — section `discovery[' in report            # quote_meeting challenger
    assert '(meeting prescrit) — section `objective.close.planned[0].line`' in report
    assert '(argument non ancré) — section `argumentation[0].arguments[' in report
    assert '(question pas dite telle quelle) — section `discovery[0].question` — « Ask: ' in report   # R3b
    assert 'découverte : questions dites telles quelles' in report                                  # R3b
    assert 'Attendu : PLAN' in report and 'découverte 10 à 12 questions' in report
    assert 'close : CONFIRM PA1' in report


def test_a_rescore_of_a_run_made_with_the_former_entries_stays_right(dry_run, tmp_path):
    """G13b: the first real run was recorded under openai_prep_call_terra /
    openai_prep_call (then gpt-4o-mini). The report labels each cell with the
    model RECORDED in its calls — not today's config, which has no
    openai_prep_call_terra and maps openai_prep_call to gpt-5.6-terra."""
    import json
    out_dir, _records, _b, _a = dry_run
    former = tmp_path / 'former'
    renamed = {'openai_prep_call': ('openai_prep_call_terra', 'gpt-5.6-terra'),
               'openai_prep_call_challenger': ('openai_prep_call', 'gpt-4o-mini')}
    for path in out_dir.glob('*/call_*.json'):
        record = json.loads(path.read_text(encoding='utf-8'))
        key, model = renamed[record['provider_key']]
        record.update(provider_key=key, model=model,
                      variant=tool.variant_name(record['case'], key))
        target = former / record['variant'] / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(record), encoding='utf-8')

    tool.main(['--rescore', str(former)])

    report = (former / 'report_rescored.md').read_text(encoding='utf-8')
    assert '| gpt-5.6-terra (`openai_prep_call_terra`) |' in report
    assert '| gpt-4o-mini (`openai_prep_call`) |' in report


def test_the_report_lists_the_findings_of_every_call_not_only_the_first():
    """G13d: with --n 3, a finding of call 2 or 3 is listed too."""
    def record(call, value):
        return {'call': call, 'metrics': {
            'invented_numbers': [value] if value else [],
            'findings_context': [{'kind': 'number', 'value': value, 'path': 'context',
                                  'excerpt': f'… {value} % …'}] if value else []}}

    lines = tool._all_calls_findings([record(1, None), record(2, '15'), record(3, '40')])

    text = '\n'.join(lines)
    assert '**Constats des 3 appel(s)** :' in text
    assert '- appel 1 : aucun' in text
    assert '- `15` (chiffre) — section `context` — « … 15 % … »' in text
    assert '- `40` (chiffre)' in text and '- appel 3 :' in text
