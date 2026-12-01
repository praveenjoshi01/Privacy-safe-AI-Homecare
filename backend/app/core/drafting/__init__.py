"""Write the German draft and its back-translation.

Wave 0 skeleton; Developer B owns it and replaces the prompts. The shape
that must stay: input goes to the model as a JSON block between
<context> tags, and the reply matches one of the schemas below.
"""

from __future__ import annotations

import json
from typing import Any

from app.core.placeholders import Masker
from app.domain.models import Context, Sentence, SourceKind, SourceRef
from app.ports import LanguageModel, ModelRequest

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

DRAFT_SYSTEM = (
    "You write nursing documentation for home care in Austria. Write in German. "
    "Use only facts given in the context. Every sentence must name the source it "
    "rests on. If a fact is not in the context, leave it out."
)

BACK_TRANSLATION_SYSTEM = (
    "You translate German nursing documentation faithfully, sentence by sentence. "
    "Return exactly one translated sentence per input sentence, in the same order."
)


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
) -> tuple[Sentence, ...]:
    """Ask the model for a draft. The result is NOT yet checked for sources."""
    prompt = (
        "Write the entry for this visit. Put each sentence in one of the given sections.\n"
        + masker.mask(wrap_context(context_to_data(context, sections)))
    )
    reply = model.generate(ModelRequest(system=DRAFT_SYSTEM, prompt=prompt, schema=DRAFT_SCHEMA))
    return tuple(
        Sentence(
            section=str(item.get("section", "")),
            text=masker.unmask(str(item.get("text", ""))),
            sources=tuple(_source_refs(item.get("sources", []))),
        )
        for item in reply.get("sentences", [])
    )


def back_translate(
    sentences: tuple[Sentence, ...], language: str, model: LanguageModel, masker: Masker
) -> tuple[str, ...]:
    """One translated sentence per draft sentence. Empty when it does not line up."""
    if not sentences:
        return ()
    data = {"target_language": language, "sentences": [s.text for s in sentences]}
    prompt = f"Translate each sentence into the language '{language}'.\n" + masker.mask(
        wrap_context(data)
    )
    reply = model.generate(
        ModelRequest(system=BACK_TRANSLATION_SYSTEM, prompt=prompt, schema=BACK_TRANSLATION_SCHEMA)
    )
    translated = tuple(masker.unmask(str(t)) for t in reply.get("sentences", []))
    return translated if len(translated) == len(sentences) else ()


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
