"""Queue committed server outcomes for the next HTML response (no PII)."""
from flask import session


def queue_event(name, **params):
    events = session.get('analytics_events', [])
    events.append(dict(name=name, params=params))
    session['analytics_events'] = events[-10:]


def clear_draft(feature, group):
    session['clear_guest_draft'] = f'spcolle-draft-v1:{feature}:{group}'
