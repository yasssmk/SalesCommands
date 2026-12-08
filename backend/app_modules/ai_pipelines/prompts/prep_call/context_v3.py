# app_modules/ai_pipelines/prompts/prep_call/context_v3.py
"""
Context layer v3 of the Game Plan (the PLAN) — refonte v3, R3.

The context v2 (context_v2.py, unchanged — the AI message keeps it) plus the
cycle's PLANNED ACTIVITIES (the pack's planned_activities, R1): each by its
ref PA1..PAn (planned_activity_refs — the close CONFIRMS one by that ref),
its type, date, step, status and description; never its id. Without any,
the section says so: the close then SCHEDULES the next meeting.
"""

from .context_v2 import build_context_layer as _build_context_v2
from .game_plan_v3 import planned_activity_refs


__all__ = ['CONTEXT_VERSION', 'build_context_layer']

CONTEXT_VERSION = 'v3'


def _planned_text(ref, activity):
    parts = [ref, activity.get('type') or 'ACTIVITY', f"on {activity.get('date') or 'unscheduled'}"]
    if activity.get('step'):
        parts.append(f"(step: {activity['step']})")
    if activity.get('status'):
        parts.append(f"[{activity['status']}]")
    text = ' '.join(parts)
    if activity.get('description'):
        text += f" — {activity['description']}"
    return text


def planned_activities_section(planned_activities):
    """The PLANNED ACTIVITIES section: one line per activity, by its ref."""
    refs = planned_activity_refs(planned_activities)
    if not refs:
        return 'PLANNED ACTIVITIES: none planned in this deal yet.'
    return '\n'.join(
        ['PLANNED ACTIVITIES (nearest first; ref = the activity, exactly as written here)']
        + [f"  {_planned_text(ref, activity)}" for ref, activity in refs.items()]
    )


def build_context_layer(input_pack):
    """
    Assemble the context block of the Game Plan v3.

    Args:
        input_pack: dict returned by PrepInputPackAssembler.build().

    Returns:
        str
    """
    return '\n\n'.join([
        _build_context_v2(input_pack),
        planned_activities_section(input_pack.get('planned_activities') or []),
    ])
