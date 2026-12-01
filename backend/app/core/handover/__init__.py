"""Summarise approved entries for the next nurse.

Rule 4 of the spec: built from approved entries only. Wave 0 skeleton;
Developer B owns it.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

from app.core.drafting import wrap_context
from app.core.placeholders import Masker
from app.domain.errors import InvalidState, NotAllowed
from app.domain.models import AuditRecord, EntryStatus, Handover, Role, User
from app.ports import AuditLog, LanguageModel, ModelRequest, RecordStore

RECENT_ENTRIES = 5

HANDOVER_SCHEMA: dict[str, Any] = {
    "title": "Handover",
    "type": "object",
    "additionalProperties": False,
    "required": ["changes", "open_items", "watch_items"],
    "properties": {
        "changes": {"type": "array", "items": {"type": "string"}},
        "open_items": {"type": "array", "items": {"type": "string"}},
        "watch_items": {"type": "array", "items": {"type": "string"}},
    },
}

HANDOVER_SYSTEM = (
    "You write shift handovers for home care in Austria, in German. Use only the "
    "approved entries and open tasks given in the context. Say what changed, what "
    "is still open, and what the next nurse should watch."
)


def build_handover(
    store: RecordStore,
    model: LanguageModel,
    masker: Masker,
    client_id: str,
    handover_id: str,
    now: datetime,
) -> Handover:
    """Return the current handover, building a new one when entries changed."""
    entries = store.list_entries(client_id, EntryStatus.APPROVED)[:RECENT_ENTRIES]
    entry_ids = tuple(e.id for e in entries)

    latest = store.latest_handover(client_id)
    if latest is not None and latest.entry_ids == entry_ids:
        return latest

    data = {
        "entries": [
            {
                "id": e.id,
                "approved_at": e.approved_at.isoformat() if e.approved_at else None,
                "sentences": [
                    {"text": s.text, "preliminary": s.preliminary} for s in e.sentences
                ],
            }
            for e in entries
        ],
        "open_tasks": [t.description for t in store.list_open_tasks(client_id)],
    }
    prompt = "Write the handover for the next nurse.\n" + masker.mask(wrap_context(data))
    reply = model.generate(
        ModelRequest(system=HANDOVER_SYSTEM, prompt=prompt, schema=HANDOVER_SCHEMA)
    ).data
    handover = Handover(
        id=handover_id,
        client_id=client_id,
        created_at=now,
        entry_ids=entry_ids,
        changes=_texts(reply, "changes", masker),
        open_items=_texts(reply, "open_items", masker),
        watch_items=_texts(reply, "watch_items", masker),
    )
    store.save_handover(handover)
    return handover


def acknowledge(
    store: RecordStore, audit: AuditLog, handover_id: str, user: User, now: datetime
) -> Handover:
    if user.role is not Role.NURSE:
        raise NotAllowed("only a nurse can acknowledge a handover")
    handover = store.get_handover(handover_id)
    if handover.acknowledged_by is not None:
        raise InvalidState("handover is already acknowledged")
    acknowledged = replace(handover, acknowledged_by=user.id, acknowledged_at=now)
    store.save_handover(acknowledged)
    audit.record(AuditRecord(user.id, "acknowledge", f"handover:{handover.id}", now))
    return acknowledged


def _texts(reply: dict[str, Any], key: str, masker: Masker) -> tuple[str, ...]:
    return tuple(masker.unmask(str(t)) for t in reply.get(key, []))
