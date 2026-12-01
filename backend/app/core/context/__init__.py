"""Collect what is known about a visit before a draft is written.

The context is the only thing a sentence may cite (`Context.source_ids`), so
what is left out here cannot reach the entry:

- recent entries: approved ones only, because only approved entries are part of
  the record; newest first, at most `RECENT_ENTRIES`
- open tasks of the client
- findings: those whose period ends on or after the day the client's previous
  visit started, so what the last nurse already saw is not repeated; all
  findings when the client has no earlier visit; never one whose period
  starts after the day of this visit
"""

from __future__ import annotations

from datetime import date

from app.domain.models import Context, Dictation, EntryStatus, Visit
from app.ports import FindingSource, RecordStore

RECENT_ENTRIES = 5


def build_context(
    store: RecordStore,
    findings: FindingSource,
    visit: Visit,
    dictation: Dictation | None = None,
) -> Context:
    client = store.get_client(visit.client_id)
    recent = store.list_entries(client.id, EntryStatus.APPROVED)[:RECENT_ENTRIES]
    return Context(
        client=client,
        visit=visit,
        dictation=dictation,
        recent_entries=tuple(recent),
        open_tasks=tuple(store.list_open_tasks(client.id)),
        findings=tuple(
            f
            for f in findings.findings_for(client.id, _since(store, visit))
            # Nothing from after the visit: a draft written later for an
            # earlier visit must not see findings that did not exist then.
            # (Tester's defect D4; added by the Lead at the Wave 4 merge.)
            if f.period.start <= visit.started_at.date()
        ),
    )


def _since(store: RecordStore, visit: Visit) -> date | None:
    """The day the previous visit of this client started, or None if there was none."""
    earlier = [
        v
        for v in store.list_visits_for_client(visit.client_id)
        if v.id != visit.id and v.started_at < visit.started_at
    ]
    return max(earlier, key=lambda v: v.started_at).started_at.date() if earlier else None
