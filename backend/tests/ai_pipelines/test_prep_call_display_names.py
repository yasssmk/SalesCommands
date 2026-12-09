# backend/tests/ai_pipelines/test_prep_call_display_names.py
"""
Refonte v3, R5 — the homonyms on screen (PO): a label « P1 Marc (IT) » /
« P1 Marc » is shown « Marc (IT) » (first name + department) in EVERY text of
the plan; P1 / P2 stay internal references.

THE central point: the table label -> display name, computed by the prompt's
roster (LLMPeopleRoster.display_names — the one place that numbers the
homonyms) at generation, stored in the snapshot (PrepCallSnapshot.
display_names), served by GET by-activity; the front applies it in ONE
function (api/aiPipelines/prepCall.js gamePlanDisplayBrief).

Why stored, not recomputed: P1 / P2 depend on the roster AT GENERATION (who
was registered, in which order); a contact's department edited later, or a
third Marc added, would renumber the refs and mislabel an old Game Plan.

A homonym WITHOUT a department has no entry: its label (« P2 Marc ») stays,
the only way to tell the two people apart on screen.

Before R5: the snapshot carried no such table; the screen showed « P1 Marc ».

Real path: POST /module-ai-pipelines/prep-call/run/ then GET by-activity
(real view, pack, roster, pipeline, serializer); the fake provider answers.

DB: Postgres.
"""

import json

import pytest

from app_modules.ai_pipelines.models import PrepCallSnapshot
from app_modules.ai_pipelines.services.llm_people import LLMPeopleRoster

from tests.ai_pipelines.test_prep_call_activity_roster import _contact, scene  # noqa: F401
from tests.ai_pipelines.test_prep_call_not_an_analysis import _VALID_BRIEF


pytestmark = pytest.mark.django_db

RUN_URL = '/module-ai-pipelines/prep-call/run/'
BY_ACTIVITY_URL = '/module-ai-pipelines/prep-call/by-activity/{id}/'


@pytest.fixture
def provider(patch_active_provider):
    patch_active_provider.replies['prep_call'] = json.dumps(_VALID_BRIEF)
    return patch_active_provider


def _with_departments(scene):
    from app_modules.contacts.models import Contact
    Contact.objects.filter(pk=scene['marc_1'].pk).update(department='IT')
    Contact.objects.filter(pk=scene['marc_2'].pk).update(department='Finance')


def _generate(api, activity):
    resp = api.post(RUN_URL, {'activity_id': str(activity.id)}, format='json')
    assert resp.status_code == 201, resp.content
    return PrepCallSnapshot.objects.get(activity=activity)


def test_the_homonyms_display_table_is_stored_and_served(authed_api_a, scene, provider):
    _with_departments(scene)

    snapshot = _generate(authed_api_a, scene['meeting'])

    # The prompt names them P1 / P2 (the roster's order: Marc Dupont, the
    # cycle's stakeholder, first).
    [call] = provider.calls_for('prep_call')
    assert 'P1 Marc (IT)' in call['user'] and 'P2 Marc (Finance)' in call['user']
    # Their label as written in full, and as the LLM may shorten it.
    assert snapshot.display_names == {
        'P1 Marc (IT)': 'Marc (IT)', 'P1 Marc': 'Marc (IT)',
        'P2 Marc (Finance)': 'Marc (Finance)', 'P2 Marc': 'Marc (Finance)',
    }
    resp = authed_api_a.get(BY_ACTIVITY_URL.format(id=scene['meeting'].id))
    assert resp.status_code == 200
    assert resp.json()['data']['display_names'] == snapshot.display_names


def test_a_unique_first_name_has_no_entry(authed_api_a, scene, provider):
    _with_departments(scene)

    snapshot = _generate(authed_api_a, scene['meeting'])

    # Lea is alone: her label is already her first name.
    assert not any(label.startswith('Lea') or 'Lea' in name for label, name in snapshot.display_names.items())


def test_a_homonym_without_department_keeps_its_label(authed_api_a, scene, provider):
    snapshot = _generate(authed_api_a, scene['meeting'])     # neither Marc has a department

    assert snapshot.display_names == {}


def test_the_roster_table_names_only_the_homonyms_with_a_department():
    roster = LLMPeopleRoster()
    roster.add('Marc Dupont', department='IT')
    roster.add('Marc Durand')                                # no department
    roster.add('Nadia Petit', department='Sales')            # a unique first name

    assert roster.label('Marc Dupont') == 'P1 Marc (IT)' and roster.label('Marc Durand') == 'P2 Marc'
    assert roster.display_names() == {'P1 Marc (IT)': 'Marc (IT)', 'P1 Marc': 'Marc (IT)'}


def test_a_snapshot_before_r5_serves_an_empty_table(authed_api_a, scene, provider):
    snapshot = _generate(authed_api_a, scene['meeting'])
    PrepCallSnapshot.objects.filter(pk=snapshot.pk).update(display_names={})

    resp = authed_api_a.get(BY_ACTIVITY_URL.format(id=scene['meeting'].id))
    assert resp.json()['data']['display_names'] == {}
