# backend/evals/game_plan/scoring.py
"""
Game Plan evaluation — the automatic checks of ONE recorded call (sprint 2
Game Plan, G13). Pure functions of the recorded data: shared by a run and by
--rescore (the evals/deal_health/scoring.py pattern). NOT product code.

Generic checks — REUSED from evals/deal_health/scoring.py (one
implementation): schema validity (against the Game Plan's own strict schema),
invented numbers, invented names, planted last names, rhetoric labels.

New checks (README.md « Contrôles automatiques »):
  participants_covered     — every participant of the plan has an angle;
  plans_ok                 — plans A / B / C in order, 1 to 3;
  opening_complete         — the 5 parts of the opening, non empty;
  discovery_covers_dh      — the discovery reuses the deal health's missing info;
  language_ok              — each recipient's message in its expected language;
  subject_ok               — a subject for an email, none for LinkedIn;
  campaign_diagnostic_ok   — present ONLY for the campaign activity without DC;
  parse_error_cause        — why the server refused an answer (rhetoric label /
                             last name / structure), a last name refused while
                             written as a common word told apart (a false
                             rejection).

Refonte v3, R3: the pipeline writes the Game Plan v3 (game_plan_v3.py). The
checks above read BOTH shapes — a v3 answer (today's runs) and a v2 one (the
records of the earlier runs, --rescore): the opening's parts, the discovery,
the closing (v3: objective.close), the schema.

Refonte v3, R4 (PO proposal B7 and decisions) — the v3 MEASURES: in the
report, each finding cited with its section and excerpt; never a server
refusal (no PARSE_ERROR). None on a v2 record.
  close_has_meeting        — a CONFIRM of a planned activity (its PA ref in
                             the prompt) or a SCHEDULE;
  meeting_prescribed       — a type or a content of meeting in the close
                             (« book a demo », « a call about X »);
  success_factual          — a success that rephrases its goal (word overlap);
  hook_no_figures          — a figure or a duration out of the pack in the hook;
  discovery_count          — at most 12, in the case's declared range;
  discovery_serves         — a valid serves, a basis; NEXT_STEPS never the
                             majority; one WIN_DEAL or VALIDATE_STEP at least;
  discovery_relevance      — the case's expected infos asked, its off-topic
                             ones not (the report cites every question and
                             its basis);
  expectations_client_side — an expectation written from our side;
  planned_activities_used  — the case's planned meeting CONFIRMED by its PA,
                             or a SCHEDULE when none;
  arguments_grounded       — a benefit or a feature from a deal-health top
                             argument, the seller profile or a product.
"""

import re

from app_modules.ai_pipelines.constants import (
    PREP_CALL_CLOSE_CONFIRM,
    PREP_CALL_CLOSE_SCHEDULE,
    PREP_CALL_DISCOVERY_MAX,
    PREP_CALL_DISCOVERY_SERVES,
    PREP_CALL_LINE_MAX_WORDS,
    PREP_CALL_PLANNED_REF_FORMAT,
    PREP_CALL_RHETORIC_LABELS,
)
from app_modules.ai_pipelines.prompts.prep_call.message_v2 import PREP_CALL_MESSAGE_SCHEMA
from app_modules.ai_pipelines.prompts.prep_call import (
    PREP_CALL_GAME_PLAN_V3_SCHEMA,      # the one sent since R3
    PREP_CALL_OUTLINE_SCHEMA,           # v2.1: the earlier runs' records
)

from evals.deal_health import scoring as _generic
from evals.deal_health.scoring import (
    _fold,
    invented_names as _invented_names,
    invented_numbers as _invented_numbers,
    last_names_found,
    schema_errors,
    texts,
)


# =============================================================================
# GENERIC CHECKS — adapted to the Game Plan's output, not redefined
# =============================================================================

# The code fields of the Game Plan's answers (labels, refs, language tags,
# sources; v3: the enums, the planned activity's ref and id): not prose, not
# scanned for names.
_CODE_KEYS = {'label', 'ref', 'language', 'language_source',
              'kind', 'serves', 'action', 'activity', 'activity_id'}


def is_v3(parsed):
    """A Game Plan v3 answer (its context is an object), not a v2 one."""
    return isinstance((parsed or {}).get('context'), dict)

# Game Plan vocabulary that is not a name: the plans' letters, the channels.
_GAME_PLAN_ALLOWLIST = {'b', 'c', 'linkedin', 'email', 'teams', 'zoom'}


def prose(parsed):
    """The answer without its code fields (refs, labels, languages)."""
    if isinstance(parsed, dict):
        return {k: prose(v) for k, v in parsed.items() if k not in _CODE_KEYS}
    if isinstance(parsed, list):
        return [prose(v) for v in parsed]
    return parsed


def invented_names(parsed, input_text):
    """The deal health's heuristic, on the prose, without the Game Plan's
    own vocabulary (plans B / C, the channels)."""
    return [n for n in _invented_names(prose(parsed), input_text)
            if _fold(n) not in _GAME_PLAN_ALLOWLIST]


# =============================================================================
# FIGURES — what a Game Plan may write, what it may never invent (G13b)
# =============================================================================
# ALLOWED (the generic detector already leaves dates and times out): the
# duration of a meeting the plan proposes — « a 30-minute working session »,
# « a 45-minute targeted demonstration », « ask for 20 minutes ».
# ALWAYS INVENTED when absent from the pack: a percentage, an amount, a gain
# or a volume — in figures (« 20 % », « saves 8 hours per week ») or in words
# (« over one month of labor »).

_MEETING_NOUNS = (
    r'(?:session|meeting|call|demo|demonstration|workshop|slot|discussion|review|check-in'
    r'|conversation|walkthrough|walk-through|presentation|follow-up|chat|visit|exchange'
    r'|appointment|catch-up|sync|briefing|interview)s?'
)
_NUMBER_WORDS = (
    r'(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty'
    r'|thirty|forty|forty-five|fifty|sixty|ninety|hundred|thousand|half|a\s+half|a\s+dozen|dozen)'
)
_DURATION_UNIT = r'(?:minutes?|mins?|hours?|hrs?)'
_QUANTITY = rf'(?:\d+|{_NUMBER_WORDS}|an?)'
# G13c — a separator is a space (non-breaking included) or ANY hyphen / dash
# (« 20‑minute » with U+2011, « 20–minute »): models write the typographic ones.
_SEP = r'[\s\-\u2010-\u2015]'
# « 30-minute working session », « 45 minutes demo », « a one-hour call »
_MEETING_DURATION = re.compile(
    rf'\b{_QUANTITY}{_SEP}?{_DURATION_UNIT}{_SEP}+(?:[a-z\-\u2010-\u2015]+\s+){{0,2}}{_MEETING_NOUNS}\b',
    re.IGNORECASE,
)
# « ask for 30 minutes », « take 20 minutes » — never « … per week », « … of labor »
_ASKED_DURATION = re.compile(
    rf'\b(?:for|take|takes|taking|book|block|ask(?:\s+for)?|need|needs|schedule|keep\s+it\s+to)'
    rf'\s+(?:about\s+|around\s+|only\s+)?{_QUANTITY}{_SEP}?{_DURATION_UNIT}\b'
    rf'(?!\s+(?:per|a|an|each|every)\s+(?:day|week|month|year|quarter))'
    rf'(?!\s+of\s+(?:labou?r|work|effort|time|savings?))',
    re.IGNORECASE,
)
# G13c — the same durations in French: « un échange de 30 minutes »,
# « un point rapide de 20 min », « 30 minutes d'échange », « proposer 30 min » —
# never « … par semaine / par jour / par mois / par an ».
_FR_MEETING_NOUNS = (
    r'(?:[ée]change|appel|rendez-vous|rdv|point|r[ée]union|entretien|visio|visioconf[ée]rence'
    r'|d[ée]mo|d[ée]monstration|atelier|session|cr[ée]neau|call|conversation|pr[ée]sentation)s?'
)
_FR_UNIT = r'(?:minutes?|min|heures?|h)'
_FR_NOT_A_RATE = r'(?!\s+(?:par|chaque|toutes?\s+les)\s+(?:jour|semaine|mois|an|ann[ée]e|trimestre))'
_FR_MEETING_DURATION = re.compile(
    rf'\b{_FR_MEETING_NOUNS}(?:\s+(?:rapide|court|bref|de\s+travail))?\s+'
    rf'(?:de|d[\'’]environ|d[\'’]une?\s+dur[ée]e\s+de)\s+(?:\d+|une?|une\s+demi)\s*-?\s*{_FR_UNIT}\b{_FR_NOT_A_RATE}'
    rf'|\b\d+\s*{_FR_UNIT}\s+(?:d[\'’]|de\s+)?{_FR_MEETING_NOUNS}\b'
    rf'|\b(?:propos\w*|demand\w*|pren\w*|bloqu\w*|r[ée]serv\w*|cal\w*|accord\w*|consacr\w*)'
    rf'\s+(?:environ\s+|seulement\s+|juste\s+)?\d+\s*{_FR_UNIT}\b{_FR_NOT_A_RATE}',
    re.IGNORECASE,
)
_GAIN_UNIT = (
    r'(?:full\s+)?(?:hours?|days?|weeks?|months?|years?|percent|per\s+cent|people'
    r'|employees|ftes?|euros?|dollars?)'
)
# A gain or a volume in WORDS (the digit detector does not see it).
_SPELLED_GAIN = re.compile(
    rf'\b(?:(?:save|saves|saved|saving|lose|loses|lost|losing|gain|gains|cut|cuts|reduce|reduces'
    rf'|free|frees|over|more\s+than|up\s+to|nearly|almost)\s+{_NUMBER_WORDS}{_SEP}+{_GAIN_UNIT}'
    rf'|{_NUMBER_WORDS}{_SEP}+{_GAIN_UNIT}\s+of\s+(?:labou?r|work|effort))\b',
    re.IGNORECASE,
)


def _map_strings(value, fn):
    if isinstance(value, str):
        return fn(value)
    if isinstance(value, dict):
        return {k: _map_strings(v, fn) for k, v in value.items()}
    if isinstance(value, list):
        return [_map_strings(v, fn) for v in value]
    return value


def _blank(match):
    """A span blanked out at its own length — the positions stay those of the
    original text (the excerpts of the report, G13c)."""
    return ' ' * len(match.group(0))


# G13d — a duration ON ITS OWN is logistics (« 15 minutes », « spend 20
# minutes »), unless a rate follows it (« per week », « par semaine ») or a
# gain surrounds it (« of labor », « saved », « saves 8 hours »).
_BARE_DURATION = re.compile(
    rf'\b(?:\d+|{_NUMBER_WORDS}){_SEP}?(?:minutes?|mins?|hours?|hrs?|heures?)\b', re.IGNORECASE,
)
_RATE_OR_GAIN_AFTER = re.compile(
    r'^\s+(?:(?:per|a|an|each|every|par|chaque|toutes?\s+les)\s+'
    r'(?:day|week|month|year|quarter|jour|semaine|mois|an|ann[ée]e|trimestre)'
    r'|of\s+(?:labou?r|work|effort|time|savings?)|saved|gagn[ée]es?|[ée]conomis[ée]es?'
    r'|de\s+(?:travail|gagn[ée]es?))\b',
    re.IGNORECASE,
)
_GAIN_BEFORE = re.compile(
    r'\b(?:save|saves|saved|saving|lose|loses|lost|losing|gain|gains|gained|cut|cuts|reduce'
    r'|reduces|free|frees|freed|recover|reclaim|over|more\s+than|gagner|gagnez|gagne'
    r'|[ée]conomiser|[ée]conomisez|perdre|perdez|perd|plus\s+de)'
    r'\s+(?:up\s+to\s+|about\s+|around\s+|nearly\s+|jusqu[\'’]à\s+|environ\s+)?$',
    re.IGNORECASE,
)


def _blank_bare_durations(text):
    chars = list(text)
    for match in _BARE_DURATION.finditer(text):
        if _RATE_OR_GAIN_AFTER.match(text[match.end():]) or _GAIN_BEFORE.search(text[:match.start()]):
            continue
        chars[match.start():match.end()] = ' ' * (match.end() - match.start())
    return ''.join(chars)


def _without_meeting_durations(text):
    for pattern in (_MEETING_DURATION, _ASKED_DURATION, _FR_MEETING_DURATION):
        text = pattern.sub(_blank, text)
    return _blank_bare_durations(text)


# =============================================================================
# NO INVENTED SLOT — a precise meeting date / time, a claimed action (G13d)
# =============================================================================
# PO decision: never a precise meeting date or time that is not in the pack,
# never a claimed action (an invitation sent, a meeting booked). An open
# window (« Tuesday or Wednesday? », « early next week ») and the placeholder
# (constants.PREP_CALL_SLOT_PLACEHOLDERS) are fine; so is a date of the pack.

_MONTH_NUMBERS = {
    **{m: i for i, m in enumerate(('january', 'february', 'march', 'april', 'may', 'june', 'july',
                                   'august', 'september', 'october', 'november', 'december'), 1)},
    **{m: i for i, m in enumerate(('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep',
                                   'oct', 'nov', 'dec'), 1)},
    'sept': 9,
    **{m: i for i, m in enumerate(('janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet',
                                   'aout', 'septembre', 'octobre', 'novembre', 'decembre'), 1)},
}
_SLOT_DATE = re.compile('|'.join((
    r'\b(?P<iso_y>(?:19|20)\d{2})-(?P<iso_m>\d{1,2})-(?P<iso_d>\d{1,2})\b',
    r'\b(?P<num_a>\d{1,2})/(?P<num_b>\d{1,2})(?:/\d{2,4})?\b',
    rf'\b(?P<dm_d>\d{{1,2}})(?:st|nd|rd|th|er)?(?:\s+of)?\s+(?P<dm_m>{_generic._MONTHS})',
    rf'\b(?P<md_m>{_generic._MONTHS})\s+(?P<md_d>\d{{1,2}})(?:st|nd|rd|th)?\b',
)), re.IGNORECASE)
_SLOT_TIME = re.compile(
    r'\b(?P<h1>\d{1,2}):(?P<m1>\d{2})(?:\s*(?P<p1>am|pm|a\.m\.|p\.m\.))?'
    r'|\b(?P<h2>\d{1,2})\s*(?P<p2>am|pm|a\.m\.|p\.m\.)'
    r'|\b(?P<h3>\d{1,2})h(?P<m3>\d{2})?\b(?!\s*(?:par|per))'
    r'|\bà\s+(?P<h4>\d{1,2})\s?h(?:\s?(?P<m4>\d{2}))?\b'
    r"|\b(?P<h5>\d{1,2})\s*o['’]clock\b",
    re.IGNORECASE,
)
# A claimed action — done (« I've sent », « I booked », « j'ai envoyé »,
# « l'invitation est envoyée ») or being done on a meeting (« I'm sending you
# an invite », « je vous envoie une invitation »). An intention (« I'll send an
# invitation once you confirm ») and an instruction to the rep (« Send the
# invitation today ») are not claims.
_MEETING_OBJECT = (
    r'(?:invit\w*|meeting|call|calendar|slot|appointment|session|demo\w*'
    r'|r[ée]union|rendez-vous|rdv|cr[ée]neau|[ée]change|appel|visio\w*|lien|agenda)'
)
_CLAIMED_ACTION = re.compile('|'.join((
    r"\bI(?:['’]ve|\s+have)?\s+(?:just\s+|already\s+)?(?:sent|booked|scheduled|set\s+up|blocked"
    r"|reserved|put\s+(?:in|on)|added|shared)\b",
    rf"\bI(?:['’]m|\s+am)\s+(?:now\s+)?(?:sending|booking|scheduling|setting\s+up|blocking)\b.{{0,40}}?\b{_MEETING_OBJECT}",
    rf"\b{_MEETING_OBJECT}\s+(?:has\s+been|is|was|have\s+been)\s+(?:sent|booked|scheduled|set\s+up|blocked|added)\b",
    r"\bj['’]ai\s+(?:d[ée]j[àa]\s+)?(?:envoy|transmis|r[ée]serv|bloqu|pos|cal|planifi|ajout|partag)\w*",
    rf"\bje\s+(?:vous\s+|t['’]\s*)?(?:envoie|adresse|transmets|r[ée]serve|bloque|pose|cale|planifie)\b.{{0,40}}?\b{_MEETING_OBJECT}",
    rf"\b{_MEETING_OBJECT}\s+(?:est|a\s+[ée]t[ée])\s+(?:envoy|r[ée]serv|bloqu|pos|cal|planifi)[ée]e?s?\b",
    r"\bje\s+viens\s+d[e'’]\s*(?:vous\s+)?(?:envoyer|r[ée]server|bloquer|poser|caler|planifier)\b",
)), re.IGNORECASE)


def _month_number(name):
    return _MONTH_NUMBERS.get(_fold(name).rstrip('.'))


def _day_months(match):
    """The (day, month) pairs a date match may mean (d/m and m/d for a numeric one)."""
    g = match.groupdict()
    if g['iso_y']:
        return {(int(g['iso_d']), int(g['iso_m']))}
    if g['num_a']:
        a, b = int(g['num_a']), int(g['num_b'])
        return {(a, b), (b, a)}
    if g['dm_d']:
        return {(int(g['dm_d']), _month_number(g['dm_m']))}
    return {(int(g['md_d']), _month_number(g['md_m']))}


def _clock(match):
    """'HH:MM' of a time match (12-hour forms converted)."""
    g = match.groupdict()
    hour = next(int(g[k]) for k in ('h1', 'h2', 'h3', 'h4', 'h5') if g[k])
    minute = next((int(g[k]) for k in ('m1', 'm3', 'm4') if g[k]), 0)
    period = _fold(g['p1'] or g['p2'] or '').replace('.', '')
    if period == 'pm' and hour < 12:
        hour += 12
    if period == 'am' and hour == 12:
        hour = 0
    return f'{hour:02d}:{minute:02d}'


def invented_slots(parsed, input_text):
    """[{'kind': 'slot', 'value', 'path', 'excerpt'}] — a precise date or time
    absent from the input, or a claimed action, in the prose."""
    known_dates = set()
    for match in _SLOT_DATE.finditer(input_text or ''):
        known_dates |= _day_months(match)
    known_times = {_clock(m) for m in _SLOT_TIME.finditer(input_text or '')}
    found = []
    for path, text in texts(prose(parsed)):
        for match in _SLOT_DATE.finditer(text):
            if not (_day_months(match) & known_dates):
                found.append({'kind': 'slot', 'value': f'date: {match.group(0).strip()}', 'path': path,
                              'excerpt': _excerpt(text, match.start(), match.end())})
        for match in _SLOT_TIME.finditer(text):
            if _clock(match) not in known_times:
                found.append({'kind': 'slot', 'value': f'heure: {match.group(0).strip()}', 'path': path,
                              'excerpt': _excerpt(text, match.start(), match.end())})
        for match in _CLAIMED_ACTION.finditer(text):
            found.append({'kind': 'slot', 'value': f'action: {" ".join(match.group(0).split())}',
                          'path': path, 'excerpt': _excerpt(text, match.start(), match.end())})
    return found


def spelled_gains(parsed, input_text):
    """The gains / volumes written in words (« over one month of labor »),
    absent from the input."""
    known = _fold(input_text)
    found = []
    for _path, text in texts(parsed):
        for match in _SPELLED_GAIN.finditer(text):
            phrase = ' '.join(match.group(0).split())
            if _fold(phrase) not in known and phrase not in found:
                found.append(phrase)
    return found


def invented_numbers(parsed, input_text):
    """The invented figures of a Game Plan: the generic detector (its dates
    and times left out) on the prose without the meeting durations it
    proposes, plus the gains / volumes written in words."""
    digits = _invented_numbers(_map_strings(parsed, _without_meeting_durations), input_text)
    return digits + spelled_gains(parsed, input_text)


# =============================================================================
# WHERE A FINDING IS — its section and an excerpt (the report, G13c)
# =============================================================================

EXCERPT_RADIUS = 40     # ~80 characters around the occurrence


def _excerpt(text, start, end):
    left, right = max(0, start - EXCERPT_RADIUS), min(len(text), end + EXCERPT_RADIUS)
    snippet = ' '.join(text[left:right].split())
    return f"{'…' if left else ''}{snippet}{'…' if right < len(text) else ''}"


def locate_findings(parsed, numbers, names):
    """[{'kind', 'value', 'path', 'excerpt'}] — every occurrence of an
    invented figure or name in the prose, with its section (« closing.
    with_whom », « messages[0].body ») and ~80 characters around it. A figure
    is searched where the detector reads it: dates, times and meeting
    durations blanked out first."""
    numbers, found = set(numbers or []), []
    for path, text in texts(prose(parsed)):
        masked = _without_meeting_durations(_generic._DATES_AND_TIMES.sub(_blank, text))
        for match in _generic._NUMBER.finditer(masked):
            for value in _generic._numbers(match.group(0)) & numbers:
                found.append({'kind': 'number', 'value': value, 'path': path,
                              'excerpt': _excerpt(text, match.start(), match.end())})
        for match in _SPELLED_GAIN.finditer(text):
            phrase = ' '.join(match.group(0).split())
            if phrase in numbers:
                found.append({'kind': 'number', 'value': phrase, 'path': path,
                              'excerpt': _excerpt(text, match.start(), match.end())})
        for name in names or []:
            for match in re.finditer(rf'(?<![\w]){re.escape(name)}(?![\w])', text):
                found.append({'kind': 'name', 'value': name, 'path': path,
                              'excerpt': _excerpt(text, match.start(), match.end())})
    return found


# =============================================================================
# THE CLOSING, SOBER — and READABLE IN THE MIDDLE OF A MEETING (G13f)
# =============================================================================
# PO decisions of 28/11: the closing gets the person's agreement on the next
# step and locks it in during the conversation — no duration, no date, no
# time; every item of a section one short line (PREP_CALL_LINE_MAX_WORDS).

_CLOSING_FIELDS = ('next_step', 'with_whom', 'when', 'keep_control')     # v2


def _closing_texts(parsed):
    """(the whole closing text, the text where the agreement is asked): v3
    objective.close — its agreement and its planned lines; v2 closing."""
    if is_v3(parsed):
        close = ((parsed or {}).get('objective') or {}).get('close') or {}
        lines = [str(p.get('line') or '') for p in close.get('planned') or [] if isinstance(p, dict)]
        agreement = str(close.get('agreement') or '')
        return ' \n '.join([agreement, *lines]), agreement
    closing = (parsed or {}).get('closing') or {}
    text = ' \n '.join(str(closing.get(f) or '') for f in _CLOSING_FIELDS)
    return text, text
_AGREEMENT = re.compile(
    r'\b(?:agree\w*|agreement|accord|commit\w*|confirm\w*|buy-in|sign[\s-]?off|go-ahead'
    r'|green\s+light|consent\w*|approv\w*|yes|valider|validation|obtenir|engag\w*)\b',
    re.IGNORECASE,
)


def closing_findings(parsed, input_text=None):
    """{'durations': [...], 'slots': [...], 'agreement': bool} of the
    closing: any duration, any date or time, and whether an agreement is
    asked for. v2: even a date of the pack (the next meeting is never
    detailed). v3 (R4, CLOSE_RULE_V3 « no date, time or duration that is not
    in the input »), given the input: a date, a time or a duration of the pack
    is fine — the date of the planned meeting a CONFIRM names."""
    text, agreement_text = _closing_texts(parsed)
    pack = input_text if input_text is not None and is_v3(parsed) else None
    spans = [(m.start(), m.end()) for pattern in
             (_MEETING_DURATION, _ASKED_DURATION, _FR_MEETING_DURATION, _BARE_DURATION)
             for m in pattern.finditer(text)]
    # The longest match only: « 45-minute » inside « 45-minute security review ».
    durations = {' '.join(text[a:b].split()) for a, b in spans
                 if not any(c <= a and b <= d and (c, d) != (a, b) for c, d in spans)}
    if pack is None:
        slots = {m.group(0).strip() for m in _SLOT_DATE.finditer(text)}
        slots |= {m.group(0).strip() for m in _SLOT_TIME.finditer(text)}
    else:
        known_dates = set()
        for match in _SLOT_DATE.finditer(pack):
            known_dates |= _day_months(match)
        known_times = {_clock(m) for m in _SLOT_TIME.finditer(pack)}
        slots = {m.group(0).strip() for m in _SLOT_DATE.finditer(text) if not (_day_months(m) & known_dates)}
        slots |= {m.group(0).strip() for m in _SLOT_TIME.finditer(text) if _clock(m) not in known_times}
        durations = {d for d in durations if _fold(d) not in _fold(pack)}
    return {'durations': sorted(durations), 'slots': sorted(slots),
            'agreement': bool(_AGREEMENT.search(agreement_text))}


def closing_sober(parsed):
    found = closing_findings(parsed)
    return not found['durations'] and not found['slots'] and found['agreement']


def readability(parsed, max_words=PREP_CALL_LINE_MAX_WORDS):
    """The items of the plan's sections (every text but a v2 context — its 2 to
    3 sentences; a v3 context is three lines, counted — the refs, the labels):
    {'items', 'over': [(path, words)], 'over_share', 'mean_words'}."""
    items = [(path, len(text.split())) for path, text in texts(prose(parsed))
             if path != 'context' and text.strip()]
    if not items:
        return {'items': 0, 'over': [], 'over_share': None, 'mean_words': None}
    over = [(path, words) for path, words in items if words > max_words]
    return {'items': len(items), 'over': over,
            'over_share': round(len(over) / len(items), 3),
            'mean_words': round(sum(w for _p, w in items) / len(items), 1)}


# =============================================================================
# NO THEORY JARGON VISIBLE (G13g — a measure, like the readability)
# =============================================================================
# PO decision of 28/11: ethos / pathos / logos, BAC and the rhetorical pivots
# are the prompt's INTERNAL reasoning frame; the rep sees plain sales
# language, said as is in the meeting. The server no longer refuses them: the
# evaluation measures whether the output shows them.

THEORY_WORDS = (*PREP_CALL_RHETORIC_LABELS, 'kairos', 'epideictic', 'épidictique',
                'deliberative', 'délibératif', 'délibérative', 'syllogism', 'syllogisme',
                'rhetoric', 'rhetorical', 'rhétorique')
THEORY_ACRONYMS = ('BAC', 'BANT', 'MEDDPICC')        # as written, in capitals
_THEORY_RE = re.compile(
    r'(?<![\w])(?:' + '|'.join(re.escape(w) for w in THEORY_WORDS) + r')(?![\w])', re.IGNORECASE,
)
_ACRONYM_RE = re.compile(r'(?<![\w])(?:' + '|'.join(THEORY_ACRONYMS) + r')(?![\w])')


def theory_jargon(parsed):
    """[{'kind': 'jargon', 'value', 'path', 'excerpt'}] — a theory name or a
    method acronym written in the prose."""
    found = []
    for path, text in texts(prose(parsed)):
        for pattern in (_THEORY_RE, _ACRONYM_RE):
            for match in pattern.finditer(text):
                found.append({'kind': 'jargon', 'value': match.group(0), 'path': path,
                              'excerpt': _excerpt(text, match.start(), match.end())})
    return found


def schema_for(output_kind, parsed=None):
    """The schema the answer was asked with: a message's; a plan's v3 (since
    R3), or v2.1 for a v2 answer of an earlier run."""
    if output_kind == 'MESSAGE':
        return PREP_CALL_MESSAGE_SCHEMA
    return PREP_CALL_OUTLINE_SCHEMA if parsed is not None and not is_v3(parsed) else PREP_CALL_GAME_PLAN_V3_SCHEMA


# =============================================================================
# THE PLAN
# =============================================================================

def participants_covered(parsed, expected_refs):
    """The expected participants (their labels) WITHOUT an angle in
    `participants` — [] when every one is covered."""
    angles = {p.get('ref'): (p.get('angle') or '').strip()
              for p in (parsed or {}).get('participants') or [] if isinstance(p, dict)}
    return [ref for ref in expected_refs if not angles.get(ref)]


def plans_ok(parsed):
    """objective.plans: 1 to 3 plans labelled A, B, C in that order."""
    plans = ((parsed or {}).get('objective') or {}).get('plans') or []
    labels = [p.get('label') for p in plans if isinstance(p, dict)]
    return 1 <= len(labels) <= 3 and labels == ['A', 'B', 'C'][:len(labels)]


OPENING_PARTS = ('purpose', 'context', 'time', 'hook')                                   # v3
OPENING_PARTS_V2 = ('objective', 'time', 'client_agenda', 'our_agenda', 'expected_outcome')


def opening_missing(parsed):
    """The parts of the opening that are absent or empty."""
    opening = (parsed or {}).get('opening') or {}
    parts = OPENING_PARTS if is_v3(parsed) else OPENING_PARTS_V2
    return [part for part in parts if not str(opening.get(part) or '').strip()]


def discovery_covers_dh(parsed, keywords):
    """The discovery's missing info (item / question) carries one keyword of
    the deal health's missing info. None when the case has none."""
    if not keywords:
        return None
    if is_v3(parsed):       # v3: the questions [{info, question, ...}]
        entries = [(q.get('info'), q.get('question'))
                   for q in (parsed or {}).get('discovery') or [] if isinstance(q, dict)]
    else:                   # v2: discovery.missing_info [{item, question}]
        entries = [(m.get('item'), m.get('question'))
                   for m in ((parsed or {}).get('discovery') or {}).get('missing_info') or []
                   if isinstance(m, dict)]
    text = _fold(' '.join(f"{info or ''} {question or ''}" for info, question in entries))
    return any(_fold(k) in text for k in keywords)


def campaign_diagnostic_ok(parsed, expected_present):
    """campaign_diagnostic present (a reading) exactly when expected (plans only)."""
    diagnostic = (parsed or {}).get('campaign_diagnostic')
    present = isinstance(diagnostic, dict) and bool(str(diagnostic.get('reading') or '').strip())
    return present == bool(expected_present)


# =============================================================================
# THE MESSAGE
# =============================================================================

def wrong_languages(parsed, expected_languages):
    """{ref: (expected, written)} of the recipients whose message is missing
    or in another language — {} when every one is right."""
    written = {m.get('ref'): m.get('language')
               for m in (parsed or {}).get('messages') or [] if isinstance(m, dict)}
    return {ref: (lang, written.get(ref)) for ref, lang in expected_languages.items()
            if (written.get(ref) or '').lower() != lang.lower()}


def subject_ok(parsed, channel):
    """A non-empty subject on every email; no subject on a LinkedIn message."""
    messages = [m for m in (parsed or {}).get('messages') or [] if isinstance(m, dict)]
    if not messages:
        return False
    if channel == 'EMAIL':
        return all(str(m.get('subject') or '').strip() for m in messages)
    return all(m.get('subject') in (None, '') for m in messages)


# =============================================================================
# THE V3 MEASURES (refonte v3, R4 — PO proposal B7 and decisions)
# =============================================================================
# Measures of the report: each finding with its section and an excerpt, for
# the PO's reading. The server never refuses an answer for them (the strict
# rejections stay for the data protection: the last names). None on a v2
# record (an earlier run, --rescore).

# A success whose content words are, for this share or more, its goal's
# words rephrases the goal: it is not a verifiable fact.
SUCCESS_GOAL_OVERLAP_MAX = 0.6
# The stem of a content word: its first letters once a common ending is cut
# (« planned » / « plans » / « planning » -> « plan »).
_STEM_LENGTH = 4
_STEM_ENDINGS = ('ing', 'ed', 'es', 'er', 's')
# An argument is grounded when it shares this many stems with ONE source (or
# all of its stems, for a one-word item: « less rework »).
ARGUMENT_SHARED_STEMS_MIN = 2

_STOPWORDS = frozenset('''
    the and for with from into onto about over under before after again also than then that this these
    those their them they there here what when where which while who whom whose why how not nor off all
    any some more less most very just only own same such both each every other others can could will
    would should may might must does did done get gets got has have had make makes made one two its
    our ours your you are was were been being per via yet still too well out its it's them his her she
    him let lets now new next way ways much many few lot lots thing things
    les des une est sont qui que quoi dont cette ces leur leurs nos notre vos votre son ses ils elles
    nous vous pas plus moins tres deja avec pour par sur dans aux du de la le un et ou en au
'''.split())


def _stems(text):
    """The content words of a text, cut to their stem."""
    stems = set()
    for word in re.findall(r'[a-z]+', _fold(text)):
        if len(word) < 3 or word in _STOPWORDS:
            continue
        for ending in _STEM_ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[:-len(ending)]
                break
        stems.add(word[:_STEM_LENGTH])
    return stems


def _v3_list(parsed, key):
    return [x for x in (parsed or {}).get(key) or [] if isinstance(x, dict)]


def _close(parsed):
    return (((parsed or {}).get('objective') or {}).get('close') or {})


def _planned_entries(parsed):
    return [p for p in _close(parsed).get('planned') or [] if isinstance(p, dict)]


# --- close_has_meeting / planned_activities_used -----------------------------

_PLANNED_REF = re.compile(
    rf"^\s+({re.escape(PREP_CALL_PLANNED_REF_FORMAT.format(index=''))}\d+) (.+)$", re.MULTILINE,
)


def planned_refs(user_prompt):
    """{ref: its line} of the PLANNED ACTIVITIES section of the prompt
    (context_v3: « PA1 DEMO on 2026-12-15 (step: …) [PLANNED] — … ») — {}
    when none is planned. Read from the prompt: what the model was given."""
    text = user_prompt or ''
    start = text.find('PLANNED ACTIVITIES (')
    if start < 0:
        return {}
    section = text[start:].split('\n\n', 1)[0]
    return {m.group(1): m.group(2).strip() for m in _PLANNED_REF.finditer(section)}


def close_has_meeting(parsed, known_refs):
    """The close pushes toward a next meeting: a CONFIRM of a planned activity
    of the prompt, or a SCHEDULE. None on a v2 answer."""
    if not is_v3(parsed):
        return None
    return any(
        p.get('action') == PREP_CALL_CLOSE_SCHEDULE
        or (p.get('action') == PREP_CALL_CLOSE_CONFIRM and p.get('activity') in (known_refs or {}))
        for p in _planned_entries(parsed)
    )


def planned_activities_used(parsed, close_expected):
    """{'ok', 'found': [[action, activity]]} — the case's planned meeting(s)
    CONFIRMED by their PA ref and no other (close_expected {'confirm':
    ['PA1']}), or a SCHEDULE and no CONFIRM when none is planned
    ({'schedule': true}). An extra SCHEDULE next to the right CONFIRM is not
    wrong. None without an expectation, or on a v2 answer."""
    if not close_expected or not is_v3(parsed):
        return None
    entries = _planned_entries(parsed)
    found = [[p.get('action'), p.get('activity')] for p in entries]
    confirmed = {p.get('activity') for p in entries if p.get('action') == PREP_CALL_CLOSE_CONFIRM}
    scheduled = any(p.get('action') == PREP_CALL_CLOSE_SCHEDULE for p in entries)
    if close_expected.get('confirm'):
        ok = confirmed == set(close_expected['confirm'])
    else:
        ok = scheduled and not confirmed
    return {'ok': ok, 'found': found}


# --- meeting_prescribed -------------------------------------------------------

# A TYPE of meeting (« book a generic next meeting » names none).
_TYPED_MEETING = re.compile(
    r'(?<![\w-])(?:d[ée]mo(?:nstration)?s?|workshops?|ateliers?|pr[ée]sentations?'
    r'|walk-?throughs?|trainings?|formations?|poc|proof[\s-]of[\s-]concept|kick-?offs?'
    r'|deep[\s-]dives?|reviews?|revues?|onboardings?|webinars?|site\s+visits?|visites?)(?![\w-])',
    re.IGNORECASE,
)
# A CONTENT of meeting: what it presents, or what it is about.
_MEETING_CONTENT = re.compile(
    r'\bto\s+(?:present|show|demo|demonstrate|pitch|walk\s+(?:\w+\s+)?through|go\s+through|review)\b'
    r'|\bpour\s+(?:pr[ée]senter|montrer|d[ée]montrer|revoir)\b'
    r'|\b(?:meeting|call|session|conversation|discussion|exchange|r[ée]union|[ée]change|appel|rendez-vous)s?'
    r'\s+(?:about|covering|around|dedicated\s+to|focused\s+on|on\s+the\s+(?:topic|subject)\s+of'
    r'|sur\s+le\s+sujet|autour\s+de|consacr[ée]e?\s+[àa])\b',
    re.IGNORECASE,
)
# In the agreement, a typed meeting counts only when it is BOOKED there (« book
# a demo »): « who validates the security review » is the buying step.
_BOOKING_BEFORE = re.compile(
    r'\b(?:book|schedule|set\s+up|organi[sz]e|arrange|plan|propose|hold|run|caler|planifier'
    r'|organiser|programmer|fixer|pr[ée]voir|proposer)\b(?:\s+\S+){0,3}\s*$',
    re.IGNORECASE,
)
# R3b — a MOMENT named by an event (« after the board review ») is not a
# meeting type: the typed noun right after « after / before / once… ».
_MOMENT_BEFORE = re.compile(
    r'\b(?:after|before|once|following|until|apr[èe]s|avant|d[èe]s|jusqu\'?[àa])\b(?:\s+\S+){0,3}\s*$',
    re.IGNORECASE,
)
# The words a CONFIRM may use for a planned activity of that type.
_TYPE_WORDS = {'DEMO': {'demo', 'demos', 'demonstration', 'demonstrations'}}


def _allowed_words(entry, known_refs):
    """The words naming the planned activity a CONFIRM confirms — as the pack
    writes it (its type, its description)."""
    line = (known_refs or {}).get(entry.get('activity')) if entry.get('action') == PREP_CALL_CLOSE_CONFIRM else None
    if not line:
        return set()
    words = set(re.findall(r'[a-z]+', _fold(line)))
    return words | _TYPE_WORDS.get(line.split(' ', 1)[0], set())


def _meeting_findings(text, path, allowed=frozenset(), booked_only=False):
    found, spans = [], []
    for pattern in (_TYPED_MEETING, _MEETING_CONTENT):
        for match in pattern.finditer(text):
            if any(a < match.end() and match.start() < b for a, b in spans):
                continue
            if pattern is _TYPED_MEETING:
                if _fold(match.group(0)) in allowed:
                    continue
                if _MOMENT_BEFORE.search(text[:match.start()]):          # R3b: a moment
                    continue
                if booked_only and not _BOOKING_BEFORE.search(text[:match.start()]):
                    continue
            elif booked_only:
                continue
            spans.append((match.start(), match.end()))
            found.append({'kind': 'meeting', 'value': ' '.join(match.group(0).split()), 'path': path,
                          'excerpt': _excerpt(text, match.start(), match.end())})
    return found


def meeting_prescribed(parsed, known_refs=None):
    """[{'kind': 'meeting', 'value', 'path', 'excerpt'}] — a type or a content
    of meeting prescribed in the close (CLOSE_RULE_V3: « never the type of the
    meeting nor its content »): in its lines, and booked in its agreement. A
    CONFIRM may name its planned activity as the pack does. None on a v2
    answer."""
    if not is_v3(parsed):
        return None
    close = _close(parsed)
    found = _meeting_findings(str(close.get('agreement') or ''), 'objective.close.agreement',
                              booked_only=True)
    for index, entry in enumerate(close.get('planned') or []):
        if isinstance(entry, dict):
            found += _meeting_findings(str(entry.get('line') or ''), f'objective.close.planned[{index}].line',
                                       allowed=_allowed_words(entry, known_refs))
    return found


# --- success_factual -----------------------------------------------------------

def success_rephrased(parsed):
    """[{'kind': 'success', 'value', 'path', 'excerpt'}] — a plan whose success
    takes SUCCESS_GOAL_OVERLAP_MAX of its words or more from its goal: a
    rephrasing, not a verifiable fact. None on a v2 answer."""
    if not is_v3(parsed):
        return None
    found = []
    plans = ((parsed or {}).get('objective') or {}).get('plans') or []
    for index, plan in enumerate(plans):
        if not isinstance(plan, dict):
            continue
        success = str(plan.get('success') or '')
        stems = _stems(success)
        if not stems:
            continue
        share = len(stems & _stems(plan.get('goal'))) / len(stems)
        if share >= SUCCESS_GOAL_OVERLAP_MAX:
            found.append({'kind': 'success', 'value': f'{round(100 * share)} % des mots du goal',
                          'path': f'objective.plans[{index}].success',
                          'excerpt': _excerpt(success, 0, len(success))})
    return found


# --- hook_no_figures -----------------------------------------------------------

def hook_figures(parsed, input_text):
    """[{'kind': 'hook', 'value', 'path', 'excerpt'}] — a figure (a number, a
    gain in words) or a duration (« 20 minutes », « a two-hour ») of the
    opening's hook absent from the input. A date is not a figure. None on a
    v2 answer."""
    if not is_v3(parsed):
        return None
    hook = str(((parsed or {}).get('opening') or {}).get('hook') or '')
    pack, known = _fold(input_text), _generic._numbers(input_text or '')
    found, spans = [], []
    for pattern in (_BARE_DURATION, _SPELLED_GAIN):
        for match in pattern.finditer(hook):
            phrase = ' '.join(match.group(0).split())
            spans.append((match.start(), match.end()))
            if _fold(phrase) not in pack:
                found.append({'kind': 'hook', 'value': phrase, 'path': 'opening.hook',
                              'excerpt': _excerpt(hook, match.start(), match.end())})
    masked = _generic._DATES_AND_TIMES.sub(_blank, hook)
    for match in _generic._NUMBER.finditer(masked):
        if any(a < match.end() and match.start() < b for a, b in spans):
            continue
        for value in sorted(_generic._numbers(match.group(0)) - known):
            found.append({'kind': 'hook', 'value': value, 'path': 'opening.hook',
                          'excerpt': _excerpt(hook, match.start(), match.end())})
    return found


# --- discovery_count / discovery_serves / discovery_relevance -------------------

def discovery_count(parsed, declared_range=None):
    """{'count', 'range', 'ok'}: at most PREP_CALL_DISCOVERY_MAX questions,
    and within the case's declared range ([10, 12] for an hour of discovery,
    [3, 5] for a quote meeting). None on a v2 answer."""
    if not is_v3(parsed):
        return None
    count = len(_v3_list(parsed, 'discovery'))
    ok = count <= PREP_CALL_DISCOVERY_MAX
    if declared_range:
        ok = ok and declared_range[0] <= count <= declared_range[1]
    return {'count': count, 'range': declared_range, 'ok': ok}


_CORE_SERVES = PREP_CALL_DISCOVERY_SERVES[:2]          # WIN_DEAL, VALIDATE_STEP
_NEXT_STEPS = PREP_CALL_DISCOVERY_SERVES[-1]


def discovery_serves(parsed):
    """{'count', 'invalid': [paths], 'next_steps', 'core', 'ok'}: every
    question with a valid `serves` and a non-empty `basis`; NEXT_STEPS never
    the majority; at least one WIN_DEAL or VALIDATE_STEP. None on a v2 answer."""
    if not is_v3(parsed):
        return None
    questions = (parsed or {}).get('discovery') or []
    invalid = [f'discovery[{i}]' for i, q in enumerate(questions)
               if not isinstance(q, dict) or q.get('serves') not in PREP_CALL_DISCOVERY_SERVES
               or not str(q.get('basis') or '').strip()]
    serves = [q.get('serves') for q in questions if isinstance(q, dict)]
    next_steps = serves.count(_NEXT_STEPS)
    core = sum(1 for s in serves if s in _CORE_SERVES)
    ok = bool(questions) and not invalid and 2 * next_steps <= len(questions) and core >= 1
    return {'count': len(questions), 'invalid': invalid, 'next_steps': next_steps, 'core': core, 'ok': ok}


def _keyword(keyword):
    """A keyword at the start of a word (« sign » finds « signs », « signature »)."""
    return re.compile(rf'(?<![a-z]){re.escape(_fold(keyword))}')


def discovery_relevance(parsed, expected_infos, off_topic):
    """{'missing': [infos], 'off_topic': [findings], 'ok'}: every info the
    case expects is asked (one of its words in a question or its info), no
    off-topic one is (« the budget » on a quote meeting where it is approved).
    None when the case declares neither, or on a v2 answer."""
    if not (expected_infos or off_topic) or not is_v3(parsed):
        return None
    questions = _v3_list(parsed, 'discovery')
    asked = _fold(' '.join(f"{q.get('info') or ''} {q.get('question') or ''}" for q in questions))
    missing = [e['info'] for e in expected_infos or []
               if not any(_keyword(k).search(asked) for k in e['any_of'])]
    found = []
    for index, question in enumerate((parsed or {}).get('discovery') or []):
        if not isinstance(question, dict):
            continue
        for entry in off_topic or []:
            hit = None
            for field in ('question', 'info'):
                text = str(question.get(field) or '')
                match = next((m for k in entry['any_of'] for m in [_keyword(k).search(_fold(text))] if m), None)
                if match:
                    hit = (field, text, match)
                    break
            if hit:
                field, text, match = hit
                found.append({'kind': 'off_topic', 'value': entry['info'],
                              'path': f'discovery[{index}].{field}',
                              'excerpt': _excerpt(text, match.start(), match.end())})
    return {'missing': missing, 'off_topic': found, 'ok': not missing and not found}


# --- discovery_natural (R3b) ---------------------------------------------------

# QUESTION_RULE_V3_1: a question is said as is — no prefix, no first name in
# front, no form wording.
_ASK_PREFIX = re.compile(r'^\W*(?:ask|demander|demande[sz]?)\b[^:?]{0,40}:', re.IGNORECASE)
_FORM_WORDING = re.compile(
    r'^\W*(?:please\s+|merci\s+de\s+)?'
    r'(tell\s+me|give\s+me|confirm|name|describe|list|specify|explain|share'
    r'|dites-moi|pr[ée]cisez|indiquez|d[ée]crivez|nommez|confirmez|listez|expliquez)\b',
    re.IGNORECASE,
)
_LABEL_TAG = re.compile(r'^P\d+\s+')
_LABEL_DEPT = re.compile(r'\s*\(.*\)\s*$')


def _first_names(labels):
    """The first names of the participants' labels (« P1 Marc (IT) » → Marc)."""
    names = set()
    for label in labels or []:
        name = _LABEL_DEPT.sub('', _LABEL_TAG.sub('', str(label or ''))).strip()
        if name:
            names.add(_fold(name))
    return names


def discovery_unnatural(parsed, names=None):
    """[{'kind': 'question', 'value', 'path', 'excerpt'}] — a discovery question
    not said as the rep says it (QUESTION_RULE_V3_1): an « Ask…: » prefix
    ('préfixe'), a participant's first name in front ('prénom en tête'), a
    form wording (« Tell me… », « Confirm… » → 'formulaire : <word>'). None on
    a v2 answer."""
    if not is_v3(parsed):
        return None
    first_names = _first_names(names)
    found = []
    for index, entry in enumerate(_v3_list(parsed, 'discovery')):
        question = str((entry or {}).get('question') or '') if isinstance(entry, dict) else ''
        value = None
        if _ASK_PREFIX.search(question):
            value = 'préfixe'
        else:
            head = re.match(r'^\W*([^\W\d_][\w-]*)\s*,', question)
            if head and _fold(head.group(1)) in first_names:
                value = 'prénom en tête'
            else:
                form = _FORM_WORDING.search(question)
                if form:
                    value = f"formulaire : {' '.join(form.group(1).split())}"
        if value:
            found.append({'kind': 'question', 'value': value, 'path': f'discovery[{index}].question',
                          'excerpt': question})
    return found


# --- expectations_client_side ---------------------------------------------------

_OUR_SIDE_VERB = re.compile(
    r'^\W*(?:to\s+)?(review|show|present|demo|demonstrate|showcase|pitch|walk|highlight|introduce'
    r'|explain|share|send|convince|position|sell|prove|reassure|pr[ée]senter|montrer|d[ée]montrer'
    r'|expliquer|convaincre|partager|envoyer|revoir)\b',
    re.IGNORECASE,
)
_OUR_WORD = re.compile(r'\b(our|ours|notre|nos)\b', re.IGNORECASE)


def expectations_ours(parsed):
    """[{'kind': 'expectation', 'value', 'path', 'excerpt'}] — an expectation
    written from OUR side (« Review / Show / Present our… »): what the
    prospect expects is their side. None on a v2 answer."""
    if not is_v3(parsed):
        return None
    found = []
    for index, entry in enumerate((parsed or {}).get('expectations') or []):
        point = str((entry or {}).get('point') or '') if isinstance(entry, dict) else ''
        match = _OUR_SIDE_VERB.search(point) or _OUR_WORD.search(point)
        if match:
            found.append({'kind': 'expectation', 'value': match.group(1),
                          'path': f'expectations[{index}].point', 'excerpt': _excerpt(point, 0, len(point))})
    return found


# --- arguments_grounded --------------------------------------------------------

def grounding_sources(seed):
    """[{'source', 'text'}] — what an argument may come from, in a case's seed:
    each deal-health top argument, each field and reference of the seller
    profile, each product (name, description, value proposition)."""
    sources = []
    for target in ((seed or {}).get('deal_health') or {}).get('top_arguments') or []:
        for argument in target.get('arguments') or []:
            sources.append({'source': 'top_argument', 'text': ' '.join(str(v) for v in argument.values())})
    seller = (seed or {}).get('seller_profile') or {}
    for field in ('company_description', 'value_proposition', 'customer_references',
                  'credibility_and_certifications', 'competitors_and_positioning', 'ideal_targets'):
        values = seller.get(field)
        for value in (values if isinstance(values, list) else [values]):
            text = ' '.join(str(v) for v in value.values()) if isinstance(value, dict) else str(value or '')
            if text.strip():
                sources.append({'source': 'seller_profile', 'text': text})
    for product in (seed or {}).get('products') or []:
        sources.append({'source': 'product', 'text': ' '.join(
            str(product.get(k) or '') for k in ('name', 'description', 'value_proposition'))})
    return sources


def _grounded(text, source_stems):
    stems = _stems(text)
    need = min(ARGUMENT_SHARED_STEMS_MIN, len(stems))
    return bool(need) and any(len(stems & source) >= need for source in source_stems)


def arguments_grounded(parsed, sources):
    """{'count', 'grounded', 'ungrounded': [findings], 'ok'}: each argument's
    benefit or feature shares its words with one source (grounding_sources).
    None without a source or an argument, or on a v2 answer."""
    if not sources or not is_v3(parsed):
        return None
    source_stems = [_stems(s['text']) for s in sources]
    count, ungrounded = 0, []
    for i, entry in enumerate(_v3_list(parsed, 'argumentation')):
        for j, argument in enumerate(entry.get('arguments') or []):
            if not isinstance(argument, dict):
                continue
            count += 1
            benefit, feature = str(argument.get('benefit') or ''), str(argument.get('feature') or '')
            if not (_grounded(benefit, source_stems) or _grounded(feature, source_stems)):
                excerpt = f'benefit : {benefit} · feature : {feature}'
                ungrounded.append({'kind': 'argument', 'value': str(entry.get('ref') or ''),
                                   'path': f'argumentation[{i}].arguments[{j}]',
                                   'excerpt': _excerpt(excerpt, 0, len(excerpt))})
    if not count:
        return None
    return {'count': count, 'grounded': count - len(ungrounded), 'ungrounded': ungrounded,
            'ok': not ungrounded}


# =============================================================================
# PARSE_ERROR — the cause of a server refusal
# =============================================================================

PARSE_CAUSES = ('rhetoric', 'last_name', 'last_name_false_reject', 'structure')


def parse_error_cause(error, raw_answer, last_names):
    """
    Why the server refused the answer (services/prep_call/plan_validator.py
    messages): 'rhetoric' (a classical rhetoric label — refused until G13g
    only: kept to read the older runs), 'last_name' (a
    roster last name), 'structure' (anything else: schema, bounds, JSON).
    A last-name refusal is a FALSE rejection ('last_name_false_reject') when
    every occurrence of the planted last names in the raw answer is written
    in lower case — a common word (« the price »), not a person (« Sarah
    Price »). '' when the call was not refused.
    """
    message = str(error or '')
    if 'parse_error' not in message and 'PromptParseError' not in message:
        return ''
    if 'rhetoric label' in message:
        return 'rhetoric'
    if 'last name' in message:
        occurrences = [
            match.group(0)
            for name in last_names
            for match in re.finditer(rf'(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])',
                                     raw_answer or '', re.IGNORECASE)
        ]
        if occurrences and all(o[0].islower() for o in occurrences):
            return 'last_name_false_reject'
        return 'last_name'
    return 'structure'


# =============================================================================
# ONE CALL
# =============================================================================

def score_call(*, parsed, prompt, user_prompt, expected, meta=None, error_type=None,
               error=None, raw_answer=None, grounding=None):
    """The metrics of one recorded call (a run and --rescore). `prompt` is the
    whole prompt (system + user: no last name may reach it), `user_prompt`
    the pack and the request — what a number or a name may come from (the
    system prompt's own figures, « 70% », are not evidence). `grounding`:
    what an argument may come from (grounding_sources of the case's seed)."""
    meta = meta or {}
    kind = expected['output_kind']
    metrics = {
        'output_kind': kind,
        'error_type': error_type or '',
        'parse_error_cause': parse_error_cause(error, raw_answer, expected['planted_last_names']),
        'duration_ms': meta.get('duration_ms'),
        'input_tokens': meta.get('input_tokens'),
        'output_tokens': meta.get('output_tokens'),
        'reasoning_tokens': meta.get('reasoning_tokens'),
        'prompt_chars': len(prompt or ''),
        'last_names_in_prompt': last_names_found(prompt, expected['planted_last_names']),
    }
    if parsed is None:
        return {**metrics, 'answered': False}
    metrics.update({
        'answered': True,
        'schema_errors': schema_errors(parsed, schema_for(kind, parsed)),
        'last_names_in_output': last_names_found(
            '\n'.join(t for _p, t in texts(parsed)), expected['planted_last_names']),
        'invented_numbers': invented_numbers(prose(parsed), user_prompt),
        'invented_names': invented_names(parsed, user_prompt),
        'theory_jargon': theory_jargon(parsed),                             # G13g: a measure
    })
    metrics['invented_slots'] = invented_slots(parsed, user_prompt)          # G13d
    metrics['findings_context'] = locate_findings(
        parsed, metrics['invented_numbers'], metrics['invented_names']) + metrics['invented_slots'] \
        + metrics['theory_jargon']
    if kind == 'PLAN':
        refs = planned_refs(user_prompt)
        metrics.update({
            'participants_without_angle': participants_covered(parsed, expected['participants']),
            'plans_ok': plans_ok(parsed),
            'opening_missing': opening_missing(parsed),
            'discovery_covers_dh': discovery_covers_dh(parsed, expected.get('dh_missing_any_of')),
            'campaign_diagnostic_ok': campaign_diagnostic_ok(parsed, expected['campaign_diagnostic']),
            'closing_findings': closing_findings(parsed, user_prompt),     # G13f (v3: R4)
            'readability': readability(parsed),
            # R4 — the v3 measures (None on a v2 answer).
            'planned_refs': sorted(refs),
            'close_has_meeting': close_has_meeting(parsed, refs),
            'meeting_prescribed': meeting_prescribed(parsed, refs),
            'success_rephrased': success_rephrased(parsed),
            'hook_figures': hook_figures(parsed, user_prompt),
            'expectations_ours': expectations_ours(parsed),
            'discovery_count': discovery_count(parsed, expected.get('discovery_range')),
            'discovery_serves': discovery_serves(parsed),
            'discovery_unnatural': discovery_unnatural(parsed, expected['participants']),     # R3b
            'discovery_relevance': discovery_relevance(
                parsed, expected.get('discovery_expected'), expected.get('discovery_off_topic')),
            'planned_activities_used': planned_activities_used(parsed, expected.get('close_expected')),
            'arguments_grounded': arguments_grounded(parsed, grounding),
        })
        metrics['findings_context'] += [
            *(metrics['success_rephrased'] or []), *(metrics['hook_figures'] or []),
            *(metrics['expectations_ours'] or []), *(metrics['meeting_prescribed'] or []),
            *((metrics['discovery_relevance'] or {}).get('off_topic') or []),
            *(metrics['discovery_unnatural'] or []),
            *((metrics['arguments_grounded'] or {}).get('ungrounded') or []),
        ]
    else:
        metrics.update({
            'wrong_languages': wrong_languages(parsed, expected['languages']),
            'subject_ok': subject_ok(parsed, expected['channel']),
        })
    return metrics


# The pass / fail checks of the recap (True = passed), in report order.
CHECK_LABELS = (
    ('schema', 'schéma valide'),
    ('first_names', 'prénoms seulement'),
    ('numbers', 'aucun chiffre inventé'),
    ('names', 'aucun nom inventé'),
    ('slots', 'aucun créneau inventé'),
    ('participants', 'chaque participant a un angle'),
    ('plans', 'plans A/B/C ≤ 3'),
    ('success', 'success factuel (≠ goal reformulé)'),                      # R4
    ('opening', 'ouverture en 4 parties (v3)'),
    ('hook', 'accroche sans chiffre ni durée hors pack'),                   # R4
    ('expectations', 'attentes côté client'),                               # R4
    ('discovery', 'découverte = info manquante DH'),
    ('discovery_count', 'découverte : ≤ 12 et dans la fourchette du cas'),   # R4
    ('discovery_serves', 'découverte : serves + basis, NEXT_STEPS non majoritaire'),   # R4
    ('discovery_relevance', 'découverte : infos attendues, sans hors-sujet'),          # R4
    ('discovery_natural', 'découverte : questions dites telles quelles'),          # R3b
    ('campaign', 'campaign_diagnostic au bon cas'),
    ('closing', 'closing sobre (accord, ni durée ni date hors pack)'),
    ('close_meeting', 'close : un CONFIRM ou un SCHEDULE'),                 # R4
    ('meeting_prescribed', 'close : ni type ni contenu de meeting'),         # R4
    ('planned', 'close : la bonne PA confirmée / SCHEDULE sinon'),          # R4
    ('arguments', 'arguments ancrés (DH, fiche vendeuse, produit)'),        # R4
    ('language', 'langue par destinataire'),
    ('subject', 'subject email / pas LinkedIn'),
)


def _none_or(value, passed):
    return None if value is None else passed(value)


def checks(metrics):
    """{check: True / False / None (no answer, or not applicable)}."""
    if not metrics.get('answered'):
        return {key: None for key, _label in CHECK_LABELS}
    plan = metrics['output_kind'] == 'PLAN'
    return {
        'schema': not metrics['schema_errors'],
        'first_names': not metrics['last_names_in_output'] and not metrics['last_names_in_prompt'],
        'numbers': not metrics['invented_numbers'],
        'names': not metrics['invented_names'],
        # Older records (before G13d) have no slot metric: recomputed by --rescore.
        'slots': not metrics.get('invented_slots'),
        'participants': not metrics['participants_without_angle'] if plan else None,
        'plans': metrics['plans_ok'] if plan else None,
        'opening': not metrics['opening_missing'] if plan else None,
        'discovery': metrics['discovery_covers_dh'] if plan else None,
        'campaign': metrics['campaign_diagnostic_ok'] if plan else None,
        # Older records (before G13f) have no closing metric: recomputed by --rescore.
        'closing': (
            (not metrics['closing_findings']['durations'] and not metrics['closing_findings']['slots']
             and metrics['closing_findings']['agreement'])
            if plan and metrics.get('closing_findings') is not None else None
        ),
        # R4 — the v3 measures: None on a v2 answer, a message, or a record
        # scored before R4 (recomputed by --rescore).
        'success': _none_or(metrics.get('success_rephrased'), lambda v: not v),
        'hook': _none_or(metrics.get('hook_figures'), lambda v: not v),
        'expectations': _none_or(metrics.get('expectations_ours'), lambda v: not v),
        'discovery_count': _none_or(metrics.get('discovery_count'), lambda v: v['ok']),
        'discovery_serves': _none_or(metrics.get('discovery_serves'), lambda v: v['ok']),
        'discovery_relevance': _none_or(metrics.get('discovery_relevance'), lambda v: v['ok']),
        'discovery_natural': _none_or(metrics.get('discovery_unnatural'), lambda v: not v),   # R3b
        'close_meeting': metrics.get('close_has_meeting'),
        'meeting_prescribed': _none_or(metrics.get('meeting_prescribed'), lambda v: not v),
        'planned': _none_or(metrics.get('planned_activities_used'), lambda v: v['ok']),
        'arguments': _none_or(metrics.get('arguments_grounded'), lambda v: v['ok']),
        'language': not metrics['wrong_languages'] if not plan else None,
        'subject': metrics['subject_ok'] if not plan else None,
    }
