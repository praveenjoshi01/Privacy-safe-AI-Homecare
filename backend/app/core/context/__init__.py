"""Collect what is known about a visit. Wave 0 skeleton; Developer A owns it."""

from __future__ import annotations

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
    # Only approved entries are part of the record, so only they are context.
    recent = store.list_entries(client.id, EntryStatus.APPROVED)[:RECENT_ENTRIES]
    return Context(
        client=client,
        visit=visit,
        dictation=dictation,
        recent_entries=tuple(recent),
        open_tasks=tuple(store.list_open_tasks(client.id)),
        findings=tuple(findings.findings_for(client.id)),
    )
