# app_modules/ai_pipelines/services/prep_call/rhetoric_guide.py
"""
The Game Plan v2's persuasion guide (sprint 2 Game Plan, G10) — reduced to
what the v2 prompt uses, in sales words: no classical rhetoric label, no
brief mode (a single Game Plan mode since G10).

Pure data — no logic. Read by prompts/prep_call/system_v2.py.
The v1 brief's guide (modes, registers, mixing rules) is frozen in
prompts/prep_call/guide_v1.py, read by the v1 prompts only.
"""


# The balance of a Game Plan (PO): mostly applied selling, a measured share
# of persuasion.
PERSUASION_MIX = (
    'About 70% applied selling (discovery, qualification, the next step) and '
    '30% persuasion craft. The persuasion never shows as a technique: it is a '
    'concrete gesture — a question, a contrast, the client\'s own words.'
)

# The three ways a Game Plan convinces, named in sales words.
CONVICTION_LEVERS = (
    (
        'TRUST — earn the right to advise: show you understood their '
        'situation, and support a claim only with a reference, a '
        'certification or a fact that the seller profile or the deal '
        'actually gives.'
    ),
    (
        'FEELING — measured, never forced: bring back the urgent problems, '
        'the desire and the frustrations THEY expressed, in their words. '
        'Never dramatise, never assert a pain they did not state.'
    ),
    (
        'REASON — their own facts first: a figure, a delay or a cost is used '
        'only when it appears in the input; otherwise ask for it.'
    ),
)

# How the plan adapts to what the deal health says of the deal.
MATURITY_ADJUSTMENTS = (
    (
        'Credibility unclear or missing: lead with proof from the input (a '
        'reference, a case, a certification), never with enthusiasm.'
    ),
    (
        'Urgency missing: make the cost of the status quo visible through a '
        'question, without pressure.'
    ),
    (
        'Felt pain unproven: let the client say it — ask, do not assert.'
    ),
    (
        'A process actor (finance, procurement, legal): speak to THEIR '
        'decision criteria, not to product pains.'
    ),
)

# The hard rules of a Game Plan (on top of the output-language rule).
GUARDRAILS = (
    (
        'NEVER INVENT. No customer reference, no figure, no percentage, no '
        'delay, no product capability that is not in the input (the seller '
        'profile, the products, the deal health, the signals, the previous '
        'conversations). Without proof, build on what the client said, or '
        'turn the point into a discovery question. A saving such as "X% '
        'less maintenance saves N hours a week" is written ONLY when the '
        'input states it.'
    ),
    (
        'NO TECHNIQUE LABELS. Never name a rhetorical device or any classical '
        'Greek or Latin rhetoric term, nor an internal framework name: the '
        'technique shows as a gesture, never as a word.'
    ),
    (
        'FIRST NAMES ONLY. Refer to a person only by the label given in the '
        'input (a first name, or "P1 Marc (Finance)" for two people sharing '
        'a first name). Never write a last name, never invent a person.'
    ),
    (
        'THE NEXT STEP IS A COMMITMENT, AND WE KEEP CONTROL. A concrete '
        'action accepted during the conversation — which meeting, with whom, '
        'two date options — and who sends what: the seller keeps the lead. '
        'Never "I\'ll get back to you".'
    ),
    (
        'COACH TONE — DIRECT, BRIEF. Every sentence carries an action; no '
        'filler, no platitude ("ask open-ended questions" is banned).'
    ),
)


# =============================================================================
# v2.2 (sprint 2 Game Plan, G13f — PO decisions of 28/11), read by
# prompts/prep_call/system_v2_2.py. The rules above stay those of v2 / v2.1.
# =============================================================================

# Decision 1 — the next step and the closing: less precise, « closer ».
# Replaces, in v2.2, the v2 rule « THE NEXT STEP IS A COMMITMENT » (which
# asked for two date options).
NEXT_STEP_RULE = (
    'THE NEXT STEP IS THE NEXT LOGICAL STEP OF THEIR BUYING PROCESS: the one '
    'that validates the current step (its criteria, the missing information). '
    'The closing makes the rep get the person\'s agreement on that next step '
    'and lock it in during the conversation ("Get agreement on the security '
    'review and book it before hanging up"). No date, no time, no duration and '
    'no detailed content of the next meeting.'
)

# Decision 1 — the opening's time.
OPENING_TIME_RULE = (
    'THE TIME OF THE OPENING: confirm the time the person has; never invent a '
    'duration — reuse one only when the input gives it.'
)

# Decision 2 — readable in the middle of a meeting (the plan only).
def readability_rule(max_words):
    return (
        'READABLE AT A GLANCE: each item of a section is ONE short line, at most '
        f'{max_words} words, opening on an action verb (ask, confirm, get, show) — '
        'no paragraph. The context stays 2 to 3 short sentences.'
    )


# Decision 1 — the AI message.
MESSAGE_NEXT_EXCHANGE_RULE = (
    'THE MESSAGE PROPOSES TO AGREE ON A NEXT EXCHANGE, with no invented '
    'precision (no date, no time, no duration).'
)


# =============================================================================
# v2.3 (sprint 2 Game Plan, G13g — PO decision of 28/11), read by
# prompts/prep_call/system_v2_3.py: the rhetorical frame is EXPLICIT in the
# prompt as an INTERNAL reasoning tool — the right argumentative line, at the
# right moment, to the right person — and NEVER shown in the output (plain
# sales language). Rebuilt from the v1 guide (prompts/prep_call/guide_v1.py:
# its registers, maturity modulations and mixing rule), the brief modes left
# out. The v2 texts above (« HOW YOU CONVINCE », the guard rails) stay those
# of v2 / v2.1 / v2.2.
# =============================================================================

# The three levers — chosen per participant and per section.
RHETORIC_LEVERS = (
    (
        'ETHOS — credibility: proof and references from the input ONLY (the '
        'seller profile\'s references and certifications, the facts of the deal). '
        'Without proof, lean on what the client said.'
    ),
    (
        'PATHOS, measured — what the client expressed themselves (urgency, '
        'frustration, desire), brought back in their own words; never forced, '
        'never asserted for them.'
    ),
    (
        'LOGOS — facts and logic: the facts, the causal chain, the figures of '
        'the input ONLY.'
    ),
    (
        'BAC for each argument — the Benefit for them, the Advantage over their '
        'current way, the Characteristic that makes it possible (a capability of '
        'the input only).'
    ),
)

# The pivots — adapt them, never follow them to the letter (v1's registers:
# narrative contrast, deliberative call to act, analogy, short formula).
RHETORIC_PIVOTS = (
    'contrast their frustration today with the relief after — from what they '
    'feel to what changes;',
    '« endure or steer »: put the cost of the status quo against acting, to '
    'move to the next step;',
    'a short, concrete analogy to make a complex point simple — never alone;',
    'a short, memorable line to end a section — sparingly.',
)

# Adapt to the deal (v1's maturity modulations, in lever terms).
RHETORIC_ADJUSTMENTS = (
    'credibility weak or unknown: ethos first — proof from the input, never '
    'emphasis or enthusiasm;',
    'urgency missing: a light cost of the status quo, through a question, '
    'without pressure;',
    'felt pain unproven: let them say it — questions, not assertions;',
    'a process actor (finance, procurement, legal): logos on THEIR decision '
    'criteria, not product pains.',
)

# v1's mixing rule.
RHETORIC_MIX = (
    'One dominant lever per section, at most one secondary: beyond that the '
    'message blurs.'
)

# The output — plain sales language (G13g).
PLAIN_LANGUAGE_RULE = (
    'PLAIN SALES LANGUAGE: the output never names the frame — no ethos, pathos, '
    'logos, BAC, lever, register, pivot, nor any other jargon. Every line can be '
    'said as is in the meeting.'
)


# =============================================================================
# v3 (refonte v3, R3 — PO proposal B2 and decisions), read by
# prompts/prep_call/system_v3.py. The texts above stay those of v2 to v2.3.
# =============================================================================

# The close (B2): it ALWAYS pushes toward a next meeting — CONFIRM the one
# already in the agenda (the pack's PLANNED ACTIVITIES), else SCHEDULE one,
# from the next step of their buying process. Replaces, in v3, the v2.2
# NEXT_STEP_RULE.
CLOSE_RULE_V3 = (
    'THE CLOSE ALWAYS PUSHES TOWARD A NEXT MEETING: confirm the meeting already '
    'planned (PLANNED ACTIVITIES) when there is one, otherwise get the next '
    'meeting scheduled, starting from the next step of their buying process '
    '(the one that validates the current step). You may write "book the '
    'meeting"; never the type of the meeting nor its content, and no date, '
    'time or duration that is not in the input.'
)


def readability_rule_v3(max_words):
    """v3: every item — the context's included — is one short line."""
    return (
        'READABLE AT A GLANCE: every item is ONE short line, at most '
        f'{max_words} words, opening on an action verb (ask, confirm, get, show) — '
        'no paragraph.'
    )


# =============================================================================
# v3.1 (refonte v3, R3b — PO, after the real v3 matrix), read by
# prompts/prep_call/system_v3_1.py. The wording of three sections (and the
# optional fourth rule); the v3 texts above stay those of v3.
# =============================================================================

# A plan's success: the PROOF that its goal is reached, adding information.
SUCCESS_RULE_V3_1 = (
    'A SUCCESS IS THE PROOF, NOT THE GOAL AGAIN: each plan\'s success is the '
    'concrete, observable proof that its goal is reached, and it ADDS '
    'information to the goal — a written commitment, a date in a calendar, a '
    'document received, a name given. It never reuses the goal\'s words. Goal '
    '"Obtain Victor\'s acceptance of the quote" -> success "Victor confirms in '
    'writing who signs the order"; goal "Get the board review date" -> success '
    '"The board date is in Sarah\'s calendar, with its approval criteria".'
)

# A discovery question: said as is to the client.
QUESTION_RULE_V3_1 = (
    'A DISCOVERY QUESTION IS SAID AS IS: write each question exactly as the rep '
    'says it to the client — a real, natural question ("Who signs the order, '
    'and how does it work on your side?"). Never a prefix ("Ask:", "Ask Sarah:", '
    '"Victor,"); never a form wording ("Tell me which...", "Confirm whether...", '
    '"Name who...", "Describe..."). A wide-angle question stays open and '
    'natural ("How does it go when...?").'
)

# An expectation: the client's, from their point of view.
EXPECTATION_RULE_V3_1 = (
    'AN EXPECTATION IS THEIRS: each expectation\'s point is what the CLIENT '
    'wants to validate, written from their point of view ("They want to be '
    'sure the quote covers all five clinics") — never an action on our side '
    '("Review the quote...").'
)

# Optional (PO): the plans do not repeat the close.
PLANS_NOT_CLOSE_RULE_V3_1 = (
    'A PLAN IS NOT THE CLOSE: plans A / B / C are what this conversation must '
    'obtain; confirming or booking the next meeting belongs to the close — no '
    'plan repeats it.'
)


def readability_rule_v3_1(max_words):
    """v3.1: the v3 readability rule, without forcing an action verb on a
    discovery question (said as is to the client) nor on an expectation (the
    client's point of view) — v3's « opening on an action verb (ask, confirm,
    get, show) » invited « Ask: … », « Confirm whether … », « Review … »."""
    return (
        'READABLE AT A GLANCE: every item is ONE short line, at most '
        f'{max_words} words — no paragraph. An action item opens on an action '
        'verb (get, confirm, show); a discovery question is the question itself, '
        'an expectation is the client\'s point of view.'
    )


# =============================================================================
# v3.2 (refonte v3, R3c — PO, after the real v3.1 relaunch), read by
# prompts/prep_call/system_v3_2.py. The v3.1 texts above stay those of v3.1.
# =============================================================================

# The close's agreement: what the rep must GET — v3.1's readability rule had
# dropped its action verb (« Raj validates the business case… »: a statement).
AGREEMENT_RULE_V3_2 = (
    'THE AGREEMENT IS WHAT THE REP MUST GET: the close\'s agreement opens on an '
    'action verb (get, obtain, confirm) — what the rep must OBTAIN ("Get Raj\'s '
    'agreement on who validates the business case"), never a statement of fact '
    '("Raj validates the business case...").'
)


def signature_discovery_rule_v3_2(low, high):
    """v3.2: at a quote or closing meeting, only what unlocks the signature."""
    return (
        'AT A QUOTE OR CLOSING MEETING, ONLY WHAT UNLOCKS THE SIGNATURE: when the '
        'step is advanced and the need, the budget and the decision maker are '
        'already validated (a quote, a closing), keep only the discovery '
        f'questions that unlock the signature — usually {low} to {high} (who signs and '
        'how, when it starts, what could still block it). Never ask again what '
        'is already validated.'
    )


def readability_rule_v3_2(max_words):
    """v3.2: v3.1's rule, the action verb back on every action item — the
    close's agreement included; ONLY a discovery question and an
    expectation are exempt."""
    return (
        'READABLE AT A GLANCE: every item is ONE short line, at most '
        f'{max_words} words — no paragraph. Every action item — the close\'s '
        'agreement included — opens on an action verb (get, confirm, show). Only '
        'a discovery question (the question itself, as said) and an expectation '
        '(the client\'s point of view) do not.'
    )
