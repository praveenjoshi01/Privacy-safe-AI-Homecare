"""Write the German draft and its back-translation.

Wave 0 skeleton; Developer B owns it and replaces the prompts. The shape
that must stay: input goes to the model as a JSON block between
<context> tags, and the reply matches one of the schemas below.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.core.placeholders import Masker
from app.domain.models import Context, Sentence, SourceKind, SourceRef
from app.ports import CallInfo, LanguageModel, ModelRequest


@dataclass(frozen=True)
class Drafted:
    sentences: tuple[Sentence, ...]  # NOT yet checked for sources
    call: CallInfo


@dataclass(frozen=True)
class Translated:
    lines: tuple[str, ...]  # one per sentence; empty when it did not line up
    call: CallInfo | None  # None when there was nothing to translate

DRAFT_SCHEMA: dict[str, Any] = {
    "title": "Draft",
    "type": "object",
    "additionalProperties": False,
    "required": ["sentences"],
    "properties": {
        "sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["section", "text", "sources"],
                "properties": {
                    "section": {"type": "string"},
                    "text": {"type": "string"},
                    "sources": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["kind", "id"],
                            "properties": {
                                "kind": {
                                    "type": "string",
                                    "enum": ["dictation", "finding", "entry", "task"],
                                },
                                "id": {"type": "string"},
                            },
                        },
                    },
                },
            },
        }
    },
}

BACK_TRANSLATION_SCHEMA: dict[str, Any] = {
    "title": "BackTranslation",
    "type": "object",
    "additionalProperties": False,
    "required": ["sentences"],
    "properties": {"sentences": {"type": "array", "items": {"type": "string"}}},
}

DRAFT_SYSTEM = """You write nursing documentation entries for mobile home care in Austria.

Task: turn the nurse's dictation and the known findings into a short entry in German.

Rules:
1. Write in German, in plain professional nursing language: short factual sentences in the past tense, one fact per sentence.
2. Use only facts that appear in the context. Never add a diagnosis, a cause, advice or a measurement the context does not contain. If something is unclear or missing, leave it out.
3. The dictation may be in another language. Translate its content faithfully into German. Do not copy the original language into the entry.
4. Every sentence must cite the sources it rests on, using the exact `id` values from the context and the matching `kind`: "dictation" for the dictation, "finding" for an item in `findings`, "task" for an item in `open_tasks`, "entry" for an item in `recent_entries`. Never invent an id.
5. A finding with "reviewed": false has not been checked by a person. You may mention it, but word it as preliminary (for example "laut Sensor vorläufig ..."), and still cite it.
6. `section` must be copied exactly from the list `sections`. Put each sentence in the section that fits.
7. Names appear as placeholders such as [[PERSON_1]]. Copy a placeholder exactly as written, with both pairs of square brackets. Never write a real name and never make up a placeholder.
8. Do not write greetings, headings or explanations. Return only the JSON object."""

BACK_TRANSLATION_SYSTEM = """You translate German nursing documentation faithfully into the requested language.
Return exactly one translated sentence for each input sentence, in the same order. Do not merge, split, add or drop sentences. Do not add comments. Copy placeholders such as [[PERSON_1]] exactly as written."""

def wrap_context(data: dict[str, Any]) -> str:
    return "<context>\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n</context>"


def context_to_data(context: Context, sections: list[str]) -> dict[str, Any]:
    dictation = context.dictation
    return {
        "sections": sections,
        "client": f"{context.client.given_name} {context.client.family_name}",
        "dictation": None
        if dictation is None
        else {"id": dictation.id, "language": dictation.language, "text": dictation.text},
        "findings": [
            {
                "id": f.id,
                "type": f.type.value,
                "period": {"start": f.period.start.isoformat(), "end": f.period.end.isoformat()},
                "payload": f.payload,
                "confidence": f.confidence.value,
                "reviewed": f.reviewed,
            }
            for f in context.findings
        ],
        "open_tasks": [{"id": t.id, "description": t.description} for t in context.open_tasks],
        "recent_entries": [
            {"id": e.id, "sentences": [s.text for s in e.sentences]}
            for e in context.recent_entries
        ],
    }


def draft_sentences(
    context: Context, model: LanguageModel, sections: list[str], masker: Masker
) -> Drafted:
    """Ask the model for a draft. The result is NOT yet checked for sources."""
    prompt = (
        "Write the entry for this visit from the context below.\n"
        + masker.mask(wrap_context(context_to_data(context, sections)))
    )
    reply = model.generate(ModelRequest(system=DRAFT_SYSTEM, prompt=prompt, schema=DRAFT_SCHEMA))
    sentences = tuple(
        Sentence(
            section=str(item.get("section", "")),
            text=_restore(masker, str(item.get("text", ""))),
            sources=tuple(_source_refs(item.get("sources", []))),
        )
        for item in reply.data.get("sentences", [])
    )
    return Drafted(sentences, reply.info)


def back_translate(
    sentences: tuple[Sentence, ...], language: str, model: LanguageModel, masker: Masker
) -> Translated:
    """One translated sentence per draft sentence, in the same order.

    When the model returns a different number of lines the result is empty,
    and the entry cannot be approved until a translation lines up.
    """
    if not sentences:
        return Translated((), None)
    data = {"target_language": language, "sentences": [s.text for s in sentences]}
    prompt = f"Translate each sentence into the language '{language}'.\n" + masker.mask(
        wrap_context(data)
    )
    reply = model.generate(
        ModelRequest(system=BACK_TRANSLATION_SYSTEM, prompt=prompt, schema=BACK_TRANSLATION_SCHEMA)
    )
    lines = tuple(_restore(masker, str(t)) for t in reply.data.get("sentences", []))
    return Translated(lines if len(lines) == len(sentences) else (), reply.info)


_MANGLED_PLACEHOLDER = re.compile(r"\[{1,2}\s*PERSON[_ ]?(\d+)\s*\]{1,2}", re.IGNORECASE)


def _restore(masker: Masker, text: str) -> str:
    """Put names back. Models sometimes write [PERSON_1] or [[Person 1]]; fix those first."""
    return masker.unmask(_MANGLED_PLACEHOLDER.sub(r"[[PERSON_\1]]", text))


def _source_refs(items: list[dict[str, Any]]) -> list[SourceRef]:
    refs = []
    for item in items:
        try:
            refs.append(SourceRef(kind=SourceKind(item["kind"]), id=str(item["id"])))
        except (KeyError, ValueError, TypeError):
            # An unreadable source is dropped; the source check then rejects
            # the sentence if nothing valid is left.
            continue
    return refs
