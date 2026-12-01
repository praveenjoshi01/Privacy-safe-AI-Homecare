"""Hold drafts, apply edits, approve or discard.

Wave 0 skeleton; Developer A owns it. The store enforces the approval
rule as well; these functions add who-may-do-what and the audit trail.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from app.domain.errors import InvalidState, NotAllowed
from app.domain.models import AuditRecord, Entry, EntryStatus, Role, Sentence, User
from app.ports import AuditLog, RecordStore


def save_draft(store: RecordStore, audit: AuditLog, entry: Entry, now: datetime) -> Entry:
    if entry.status is not EntryStatus.DRAFT:
        raise InvalidState("a new entry starts as a draft")
    store.save_entry(entry)
    audit.record(AuditRecord(entry.author_id, "create", f"entry:{entry.id}", now))
    return entry


def edit_draft(
    store: RecordStore,
    audit: AuditLog,
    entry_id: str,
    user: User,
    sentences: tuple[Sentence, ...],
    back_translation: tuple[str, ...],
    now: datetime,
) -> Entry:
    entry = _own_draft(store, entry_id, user)
    updated = replace(entry, sentences=sentences, back_translation=back_translation)
    store.save_entry(updated)
    audit.record(AuditRecord(user.id, "update", f"entry:{entry.id}", now))
    return updated


def approve(
    store: RecordStore, audit: AuditLog, entry_id: str, user: User, now: datetime
) -> Entry:
    entry = _own_draft(store, entry_id, user)
    if not entry.sentences:
        raise InvalidState("an empty entry cannot be approved")
    approved = replace(
        entry, status=EntryStatus.APPROVED, approved_by=user.id, approved_at=now
    )
    store.save_entry(approved)
    audit.record(AuditRecord(user.id, "approve", f"entry:{entry.id}", now))
    return approved


def discard(
    store: RecordStore, audit: AuditLog, entry_id: str, user: User, now: datetime
) -> Entry:
    entry = _own_draft(store, entry_id, user)
    discarded = replace(entry, status=EntryStatus.DISCARDED)
    store.save_entry(discarded)
    audit.record(AuditRecord(user.id, "discard", f"entry:{entry.id}", now))
    return discarded


def _own_draft(store: RecordStore, entry_id: str, user: User) -> Entry:
    entry = store.get_entry(entry_id)
    if user.role is not Role.NURSE:
        raise NotAllowed("only a nurse can change or approve an entry")
    if entry.author_id != user.id:
        raise NotAllowed("a nurse can only change or approve their own entries")
    if entry.status is not EntryStatus.DRAFT:
        raise InvalidState(f"entry is {entry.status.value}; only a draft can be changed")
    return entry
