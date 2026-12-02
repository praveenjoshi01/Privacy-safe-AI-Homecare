"""Summarise approved entries for the next nurse.

Rule 4 of the spec: built from approved entries only. Three lists:
changes, open items, watch items. Part of each is written by code, so it is
exact and traceable: open tasks word for word, and every preliminary
sentence word for word. The model adds what needs reading across entries
(what changed, to-dos an entry mentions, worsening trends, conflicts between
a dictated observation and a finding). Its items are kept only when they can
be traced to the text it was given.
"""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime
from typing import Any

from app.core.drafting import GENDER_RULE, normalize_dates, strip_ids, wrap_context
from app.core.placeholders import Masker
from app.domain.errors import InvalidState, NotAllowed
from app.domain.models import AuditRecord, Entry, EntryStatus, Handover, Role, SourceKind, User
from app.ports import AuditLog, LanguageModel, ModelRequest, RecordStore

RECENT_ENTRIES = 5
PRELIMINARY_PREFIX = "Vorläufig, noch nicht geprüft: "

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

HANDOVER_SYSTEM = """You write the shift handover for the next nurse in mobile home care in Austria. Write in German, in short factual sentences.

You get the approved entries of one client (`entries`, newest first, each sentence with `from`: what it rests on - "dictation" is what a nurse observed or did, "finding" is a sensor or wound measurement, "nurse" is typed by a nurse), and the open tasks (`open_tasks`).

Work in three steps before you answer.
Step 1, compare (an entry marked "older" describes the past, the "newest" one the present; never say the older state is the current one): for every topic (wound, eating, sleeping, pain, blood pressure, mobility ...) put what the older entries say next to what the newest entry says.
Step 2, check conflicts: inside one entry, compare each sentence from "dictation" with each sentence from "finding" on the same topic. If they point in opposite directions (the nurse saw the wound getting bigger, the measurement says it got smaller), that is a conflict.
Step 3, write the three lists:
- changes: what is different in the newest entry compared with the older ones, named with both sides ("Die Wunde war größer als zuvor, jetzt sieht sie besser aus"; "hat nicht gegessen, jetzt gut gegessen"). If there is only one entry, what it reports as notable. One fact per item.
- open_items: things an entry says are still to be done or followed up ("muss noch geholt werden", "morgen anrufen"). Do NOT list the open tasks given in `open_tasks`; the system adds them.
- watch_items: (a) every conflict from step 2: name both sides in one item, say that they disagree, and do not decide which is right ("Widerspruch: Eine Pflegekraft beobachtete eine größere Wunde, die Messung zeigt eine kleinere Fläche."); (b) trends that are getting worse; (c) a topic where two entries disagree about the client's condition. Do NOT list preliminary sentences; the system adds them.

{GENDER}

Rules:
1. Use only what is in the entries and tasks. Never add a fact, a number, a cause or advice. If nothing fits a list, return an empty list.
2. Copy numbers, units and dates exactly. Write dates as TT.MM.JJJJ.
3. Never write ids (such as e-123 or f-001) or entry numbers. Refer to "der letzte Eintrag" or give the date instead.
4. Names appear as placeholders such as [[PERSON_1]]; copy them exactly.
5. Return only the JSON object."""

HANDOVER_SYSTEM = HANDOVER_SYSTEM.replace("{GENDER}", GENDER_RULE)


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

    open_tasks = store.list_open_tasks(client_id)
    tasks = [t.description for t in open_tasks]
    ids = (*entry_ids, *(t.id for t in open_tasks))
    data = {
        "client_gender": store.get_client(client_id).gender.value,
        "entries": [_entry_data(e, newest=i == 0) for i, e in enumerate(entries)],
        "open_tasks": tasks,
    }
    prompt = "Write the handover for the next nurse.\n" + masker.mask(wrap_context(data))
    reply = model.generate(
        ModelRequest(system=HANDOVER_SYSTEM, prompt=prompt, schema=HANDOVER_SCHEMA)
    ).data

    known = _Known(entries, tasks, _conflict_topics(entries))
    preliminary = [
        PRELIMINARY_PREFIX + normalize_dates(s.text) for e in entries for s in e.sentences if s.preliminary
    ]
    handover = Handover(
        id=handover_id,
        client_id=client_id,
        created_at=now,
        entry_ids=entry_ids,
        changes=_merge([], _model_items(reply, "changes", masker, known, ids)),
        open_items=_merge(tasks, _model_items(reply, "open_items", masker, known, ids)),
        watch_items=_merge(preliminary, _model_items(reply, "watch_items", masker, known, ids)),
    )
    store.save_handover(handover)
    return handover


def _entry_data(entry: Entry, newest: bool) -> dict[str, Any]:
    return {
        "id": entry.id,
        "age": "newest entry (the current state)" if newest else "older entry (the past)",
        "approved_on": entry.approved_at.date().isoformat() if entry.approved_at else None,
        "sentences": [
            {
                "text": s.text,
                "from": sorted({r.kind.value for r in s.sources if r.kind is not SourceKind.TASK}
                               | {"task" for r in s.sources if r.kind is SourceKind.TASK}),
                "preliminary": s.preliminary,
            }
            for s in entry.sentences
        ],
    }


# Topics a dictated observation and a measurement can both be about. A stem
# is matched inside lower-case German text.
TOPICS: dict[str, tuple[str, ...]] = {
    "wound": ("wund", "ferse", "dekubitus", "geschwür", "fläche", "wundrand"),
    "activity": ("aktivität", "bewegung", "unruhe"),
    "blood pressure": ("blutdruck", "mmhg"),
    "temperature": ("temperatur", "fieber"),
    "pulse": ("puls", "herzfrequenz"),
    "weight": ("gewicht", "kilogramm"),
    "sleep": ("schlaf",),
}
_CONFLICT_WORDS = ("widerspruch", "widerspricht", "widersprüchlich", "konflikt", "uneinig")


def _topics_in(text: str) -> set[str]:
    lowered = text.lower()
    return {t for t, stems in TOPICS.items() if any(stem in lowered for stem in stems)}


def _conflict_topics(entries: list[Entry]) -> set[str]:
    """Topics on which the entries hold both a nurse's sentence and a finding's sentence."""
    from_nurse: set[str] = set()
    from_finding: set[str] = set()
    for entry in entries:
        for s in entry.sentences:
            kinds = {r.kind for r in s.sources}
            topics = _topics_in(s.text)
            if kinds & {SourceKind.DICTATION, SourceKind.NURSE}:
                from_nurse |= topics
            if SourceKind.FINDING in kinds:
                from_finding |= topics
    return from_nurse & from_finding


def _is_conflict(item: str) -> bool:
    return any(word in item.lower() for word in _CONFLICT_WORDS)


class _Known:
    """The text a handover item may be traced to."""

    _NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
    _WORD = re.compile(r"[A-Za-zÄÖÜäöüß]{5,}")

    def __init__(self, entries: list[Entry], tasks: list[str], conflict_topics: set[str]) -> None:
        self.conflict_topics = conflict_topics
        corpus = [s.text for e in entries for s in e.sentences] + tasks
        for e in entries:
            if e.approved_at:
                day = e.approved_at.date()
                corpus.append(f"{day.day} {day.month} {day.year}")
        text = " ".join(corpus)
        self.numbers = {self._num(n) for n in self._NUMBER.findall(text)}
        self.words = {w.lower() for w in self._WORD.findall(text)}

    @staticmethod
    def _num(token: str) -> float:
        return round(float(token.replace(",", ".")), 2)

    def traceable(self, item: str) -> bool:
        """Every number in the item is in the source text, and it shares a word with it.

        An item that reports a conflict is kept only when the entries really hold
        a nurse's sentence and a finding's sentence on the topic it names.
        """
        if _is_conflict(item) and not (_topics_in(item) & self.conflict_topics):
            return False
        if any(self._num(n) not in self.numbers for n in self._NUMBER.findall(item)):
            return False
        stems = {w.lower()[:5] for w in self._WORD.findall(item)}
        return not stems or any(w.startswith(stem) for stem in stems for w in self.words)


def _model_items(
    reply: dict[str, Any], key: str, masker: Masker, known: _Known, ids: tuple[str, ...] = ()
) -> list[str]:
    items = []
    for raw in reply.get(key, []):
        text = masker.unmask(normalize_dates(strip_ids(str(raw), ids))).strip()
        if text and known.traceable(text):
            items.append(text)
    return items


def _merge(first: list[str], more: list[str]) -> tuple[str, ...]:
    """`first` stays as written; items of `more` that repeat something already there are dropped."""
    result: list[str] = []
    for item in [*first, *more]:
        if any(_same(item, kept) for kept in result):
            continue
        result.append(item)
    return tuple(result)


def _same(a: str, b: str) -> bool:
    """One contains the other, or they share most of their words."""
    a, b = a.lower().rstrip(". "), b.lower().rstrip(". ")
    if a in b or b in a:
        return True
    words_a, words_b = set(re.findall(r"\w+", a)), set(re.findall(r"\w+", b))
    return bool(words_a and words_b) and len(words_a & words_b) / min(
        len(words_a), len(words_b)
    ) >= 0.75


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
