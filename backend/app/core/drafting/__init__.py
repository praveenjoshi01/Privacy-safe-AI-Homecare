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

LANGUAGE_NAMES = {
    "de": "German", "ro": "Romanian", "sk": "Slovak", "hu": "Hungarian",
    "bs": "Bosnian", "hr": "Croatian", "sr": "Serbian", "en": "English",
}


# German term -> the same body part in each language, for the parts a wound or
# skin check usually concerns. Models confuse close neighbours (heel and ankle).
BODY_PARTS: dict[str, dict[str, str]] = {
    "Ferse (heel)": {
        "en": "heel", "ro": "călcâi", "sk": "päta", "hu": "sarok", "hr": "peta", "bs": "peta", "sr": "peta",
    },
    "Knöchel (ankle, NOT heel)": {
        "en": "ankle", "ro": "gleznă", "sk": "členok", "hu": "boka", "hr": "gležanj", "bs": "gležanj",
        "sr": "članak",
    },
    "Schienbein (shin)": {
        "en": "shin", "ro": "tibie", "sk": "holeň", "hu": "sípcsont", "hr": "cjevanica", "bs": "cjevanica",
        "sr": "cevanica",
    },
    "Wade (calf)": {
        "en": "calf", "ro": "pulpă", "sk": "lýtko", "hu": "vádli", "hr": "list", "bs": "list", "sr": "list",
    },
    "Unterschenkel (lower leg)": {
        "en": "lower leg", "ro": "gambă", "sk": "predkolenie", "hu": "lábszár", "hr": "potkoljenica",
        "bs": "potkoljenica", "sr": "potkolenica",
    },
    "Kreuzbein (sacrum)": {
        "en": "sacrum", "ro": "sacrum", "sk": "krížová oblasť", "hu": "keresztcsont", "hr": "križna kost",
        "bs": "križna kost", "sr": "krsta",
    },
    "Hüfte (hip)": {
        "en": "hip", "ro": "șold", "sk": "bedro", "hu": "csípő", "hr": "kuk", "bs": "kuk", "sr": "kuk",
    },
    "Unterarm (forearm)": {
        "en": "forearm", "ro": "antebraț", "sk": "predlaktie", "hu": "alkar", "hr": "podlaktica",
        "bs": "podlaktica", "sr": "podlaktica",
    },
}
SIDES = {
    "links (left)": "en left, ro stâng, sk ľavý, hu bal, hr/bs lijevi, sr levi",
    "rechts (right)": "en right, ro drept, sk pravý, hu jobb, hr/bs desni, sr desni",
}


def glossary_for(language: str | None = None) -> str:
    """The body-part list as text: all languages, or only `language`."""
    lines = []
    for german, terms in BODY_PARTS.items():
        shown = (
            f"{terms[language]}" if language in terms
            else "; ".join(f"{code} {word}" for code, word in terms.items())
        )
        lines.append(f"- {german}: {shown}")
    for german, forms in SIDES.items():
        lines.append(f"- {german}: {forms}")
    return "\n".join(lines)


GENDER_RULE = """Gender of the client. The name is hidden from you, so the only source is `client_gender` in the context. Never guess it from the dictation, the wording, the findings or the earlier entries: many languages (Hungarian for example) do not mark gender at all, and "female" is not a default.
- "female": "die Klientin", "sie", "Frau".
- "male": "der Klient", "er", "Herr".
- "other" or "unknown": "die betreute Person"; use neither "er" nor "sie" (repeat "die betreute Person", or word the sentence without a pronoun, for example "Es bestanden keine Schmerzen.")."""

DRAFT_SYSTEM = """You write nursing documentation entries for mobile home care in Austria.

Task: turn the nurse's dictation and the known findings into a short entry in German. The nurse will check it against what she said, so meaning must survive exactly.

Faithfulness (most important):
1. Use only facts that appear in the context. Never add a diagnosis, cause, advice, judgement or measurement that is not there. If something is missing or unclear, leave it out.
2. The dictation may be in another language. Translate each dictated sentence literally into German first, then write the entry sentence. Do not smooth, soften or summarise.
3. Negation must survive. "nu a mâncat", "nem volt láza", "nije ozlijedio" are negative: write "hat nicht gegessen", "hatte kein Fieber", "hat sich nicht verletzt". Words like "prost / schlecht / rosszul / zle" mean bad, not good.
4. Direction words must survive: better, worse, more, less, bigger, smaller, up, down, increased, decreased. If the dictation says a wound looks worse, the entry says it looks worse.
5. Copy numbers and units exactly as dictated or given (4,2 cm², 130/80 mmHg, 2 Liter). Never round, convert or invent a number.
6. Use everyday home-care words: kupaonica / kupatilo / fürdőszoba / baie / kúpeľňa = Badezimmer (never Waschküche), spavaća soba / hálószoba / dormitor = Schlafzimmer, kuhinja / konyha / bucătărie = Küche, pansament / obväz / kötés / zavoj = Verband. Body parts and sides must be exact: never swap a part for a neighbouring one (a heel is not an ankle; "Fußfessel" is never right) and never swap left and right. Glossary (German term: the same word in the dictation languages):
{GLOSSARY}
Who did or said what must survive: if the client said something, write "laut Klientin" or "laut Klient" (see the gender rule); if the nurse did something, write it as done ("wurde gewechselt").
7. A finding is given as structured data. State its value, the previous value if given, the direction and the period correctly. Use `derived.direction` ("smaller", "larger") and `derived.difference` when present; a wound area that went from 5,0 to 4,2 cm² became smaller, by 0,8 cm². For `direction` "up" or "down" say the measure rose or fell by `change_percent` percent in the period (give the dates).
8. A finding with "reviewed": false has not been checked by a person. You may mention it, but word it as preliminary (for example "laut Sensor vorläufig ..."), and cite it.

{GENDER}

Completeness and conflicts:
9. Every item of `dictation.sentences` must appear in the entry, in the order dictated, before any finding. Never drop a dictated sentence, and never let a finding replace what the nurse said. Dictated facts come first, findings and tasks after them.
10. If the dictation and a finding disagree (for example the nurse says the wound is bigger, the finding says it got smaller), write both as separate sentences, each with its own source and wording ("laut Dokumentation" for a finding). Never decide which one is right.
11. Add a finding only when it is about the client's current condition. Open tasks are not part of the entry; they reach the next nurse through the handover.

Form:
12. German, plain professional nursing language, short factual sentences in the past tense, one fact per sentence.
13. Every sentence cites the sources it rests on, using the exact `id` values from the context and the matching `kind`: "dictation", "finding" (items of `findings`), "entry" (items of `recent_entries`). Never invent an id. A sentence about a finding cites that finding, not the dictation.
14. `section` must be copied exactly from the list `sections`. Choose by each section's hint when given, otherwise by meaning.
15. Names appear as placeholders such as [[PERSON_1]]. Copy a placeholder exactly as written, with both pairs of square brackets. Never write a real name and never invent a placeholder.
16. Style: write dates as TT.MM.JJJJ (28.11.2026, never 2026-11-28), blood pressure as "150 zu 90 mmHg" (not "150 aus 90" or "150 mit 90"), and amounts as numbers with units ("2 Liter"). Never write ids (such as d-3b41 or f-001) or the word "id" in the sentence text; ids belong in `sources` only.
17. No greetings, headings or explanations. Return only the JSON object.

Examples (invented ids). The same Romanian dictation, "Nu a mâncat la prânz. Rana arată mai rău.", gives for client_gender "female":
{"sentences": [
 {"section": "Allgemeinzustand", "text": "Die Klientin hat mittags nicht gegessen.", "sources": [{"kind": "dictation", "id": "d-example"}]},
 {"section": "Beobachtungen und Befunde", "text": "Die Wunde sieht schlechter aus.", "sources": [{"kind": "dictation", "id": "d-example"}]}]}
for client_gender "male": "Der Klient hat mittags nicht gegessen." (second sentence unchanged),
for client_gender "unknown": "Die betreute Person hat mittags nicht gegessen." (second sentence unchanged)."""

DRAFT_SYSTEM = DRAFT_SYSTEM.replace("{GLOSSARY}", glossary_for()).replace("{GENDER}", GENDER_RULE)

BACK_TRANSLATION_SYSTEM = """You translate German nursing documentation into the requested language so that a nurse can check whether the German says what she meant.
Translate literally and completely. Keep negation ("nicht", "kein"), direction words (besser, schlechter, mehr, weniger, gestiegen, gesunken), numbers, units and names exactly. Do not improve, explain or shorten.
Return exactly one translated sentence for each input sentence, in the same order. Do not merge, split, add or drop sentences. Copy placeholders such as [[PERSON_1]] exactly as written. Start every line directly with the translated sentence: no language code ("ro:"), no number, no label. Keep body parts and sides exact (Ferse = heel, Knöchel = ankle, links = left, rechts = right).
Keep the gender of persons exactly as the German marks it: "der Klient", "er", "Herr" are masculine forms; "die Klientin", "sie", "Frau" are feminine forms; "die betreute Person" is neutral, so use a neutral expression (for example "persoana îngrijită", "ošetrovaná osoba", "gondozott személy") and do not pick a gender, even where the target language would force one. Translate "laut Klient" and "laut Klientin" with the matching form."""

def wrap_context(data: dict[str, Any]) -> str:
    return "<context>\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n</context>"


def known_ids(context: Context) -> tuple[str, ...]:
    """Every id that context_to_data puts into the prompt."""
    ids = [f.id for f in context.findings] + [e.id for e in context.recent_entries]
    if context.dictation is not None:
        ids.append(context.dictation.id)
    return tuple(ids)


def context_to_data(context: Context, sections: list[str]) -> dict[str, Any]:
    dictation = context.dictation
    return {
        "sections": sections,
        "client": f"{context.client.given_name} {context.client.family_name}",
        "client_gender": context.client.gender.value,
        "dictation": None
        if dictation is None
        else {
            "id": dictation.id,
            "language": dictation.language,
            "text": dictation.text,
            # The same text cut into numbered sentences, so none can be skipped unnoticed.
            "sentences": _split(dictation.text),
        },
        "findings": [
            {
                "id": f.id,
                "type": f.type.value,
                "period": {"start": f.period.start.isoformat(), "end": f.period.end.isoformat()},
                "payload": f.payload,
                "derived": _derived(f.payload),
                "confidence": f.confidence.value,
                "reviewed": f.reviewed,
            }
            for f in context.findings
        ],
        "recent_entries": [
            {"id": e.id, "sentences": [s.text for s in e.sentences]}
            for e in context.recent_entries
        ],
    }


def _split(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]


def _derived(payload: dict[str, Any]) -> dict[str, Any]:
    """Spell out what a reader would otherwise have to compute: direction and size of a change."""
    value, previous = payload.get("value"), payload.get("previous_value")
    numbers = (int, float)
    if isinstance(value, numbers) and isinstance(previous, numbers) and value != previous:
        return {
            "direction": "smaller" if value < previous else "larger",
            "difference": round(abs(value - previous), 2),
        }
    return {}


def draft_sentences(
    context: Context, model: LanguageModel, sections: list[str], masker: Masker
) -> Drafted:
    """Ask the model for a draft. The result is NOT yet checked for sources."""
    prompt = (
        "Write the entry for this visit from the context below.\n"
        + masker.mask(wrap_context(context_to_data(context, sections)))
    )
    ids = known_ids(context)
    reply = model.generate(ModelRequest(system=DRAFT_SYSTEM, prompt=prompt, schema=DRAFT_SCHEMA))
    sentences = tuple(
        Sentence(
            section=str(item.get("section", "")),
            text=_restore(masker, str(item.get("text", "")), ids),
            sources=tuple(_source_refs(item.get("sources", []))),
        )
        for item in reply.data.get("sentences", [])
    )
    return Drafted(sentences, reply.info)


# Written by an AI: to be checked by native speakers before any real use.
PRELIMINARY_MARKERS: dict[str, str] = {
    "de": "vorläufig, noch nicht geprüft",
    "ro": "provizoriu, încă neverificat",
    "sk": "predbežné, zatiaľ nekontrolované",
    "hu": "előzetes, még nem ellenőrzött",
    "hr": "privremeno, još nije provjereno",
    "bs": "privremeno, još nije provjereno",
    "sr": "privremeno, još nije provereno",
    "en": "preliminary, not yet reviewed",
}
_SAYS_PRELIMINARY = {
    "de": r"vorläufig|noch nicht geprüft|ungeprüft",
    "ro": r"provizori|preliminar|neverificat|nevalidat|încă nu (?:a fost )?verific",
    "sk": r"predbež|nekontrol|neoverené|zatiaľ ne",
    "hu": r"előzetes|ideiglenes|még nem ellenőrz|ellenőrizetlen",
    "hr": r"privremen|preliminarn|nije provjer|neprovjer|još nije",
    "bs": r"privremen|preliminarn|nije provjer|neprovjer|još nije",
    "sr": r"privremen|preliminarn|nije provere|neprovere|nije provjer|još nije",
    "en": r"preliminar|provisional|not yet (?:been )?(?:reviewed|checked|verified)|unreviewed|unverified",
}


def mark_translation(line: str, language: str) -> str:
    """Add the translated marker to a line of a preliminary sentence that lost it."""
    pattern = _SAYS_PRELIMINARY.get(language)
    marker = PRELIMINARY_MARKERS.get(language)
    if pattern is None or marker is None or re.search(pattern, line, re.IGNORECASE):
        return line
    text = line.rstrip()
    stop = text[-1] if text[-1:] in ".!?" else ""
    return f"{text[: len(text) - len(stop)]} ({marker}){stop}" if text else line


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
    name = LANGUAGE_NAMES.get(language, language)
    prompt = (
        f"Translate each German sentence into {name}. Do not write the code '{language}' "
        f"or any label before a line.\nBody parts in {name}:\n{glossary_for(language)}\n"
    ) + masker.mask(
        wrap_context(data)
    )
    reply = model.generate(
        ModelRequest(system=BACK_TRANSLATION_SYSTEM, prompt=prompt, schema=BACK_TRANSLATION_SCHEMA)
    )
    lines = tuple(
        strip_language_prefix(_restore(masker, str(t))) for t in reply.data.get("sentences", [])
    )
    if len(lines) != len(sentences):
        return Translated((), reply.info)
    lines = tuple(
        mark_translation(line, language) if s.preliminary else line
        for s, line in zip(sentences, lines)
    )
    return Translated(lines, reply.info)


_MANGLED_PLACEHOLDER = re.compile(r"\[{1,2}\s*PERSON[_ ]?(\d+)\s*\]{1,2}", re.IGNORECASE)


# Second net: the shape of the ids in use (f-001, ef-21, f-01-1, e-09-04, e-43206947b8).
_ID_SHAPE = r"[a-z]{1,2}-(?=[0-9a-f]*\d)[0-9a-f]{1,12}(?:-\d{1,4})*"
_LEAD_IN = r"(?:ids?|befunde?|eintrag|eintr\u00e4ge|diktat|aufgabe|quellen?|sources?|siehe|laut|und)"


def _id_pattern(known: tuple[str, ...]) -> str:
    """One id: a string the code sent to the model, or else anything shaped like one."""
    exact = [re.escape(k) for k in sorted({k for k in known if k}, key=len, reverse=True)]
    return "|".join([*exact, _ID_SHAPE])


def strip_ids(text: str, known_ids: tuple[str, ...] | list[str] = ()) -> str:
    """Remove record ids a model wrote into a sentence; they belong in `sources` only.

    `known_ids` are the ids the code sent in the prompt; those are removed exactly,
    together with the brackets, "#", "id:" label or "Befund" lead-in that carried them.
    Anything shaped like an id goes too. Ordinary words, numbers and dates stay.
    """
    one = rf"(?<![\w-])(?:#\s*)?(?:{_id_pattern(tuple(known_ids))})(?![\w]|-\w)"
    label = rf"(?:(?:{_LEAD_IN})\s*[:=]?\s*)*"
    group = re.compile(
        rf"\s*[(\[]\s*{label}{one}(?:\s*[,;/]\s*{label}{one})*\s*[)\]]", re.IGNORECASE
    )
    bare = re.compile(rf"\s*(?:(?<![\w-])ids?\s*[:=]\s*)?{one}")
    text = bare.sub("", group.sub("", text))
    text = re.sub(r"[(\[]\s*[)\]]", "", text)
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    text = re.sub(r"([,;])\s*(?=[,;.])", "", text)
    return re.sub(r"\s{2,}", " ", text).strip()


_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def normalize_dates(text: str) -> str:
    """2026-11-28 becomes 28.11.2026."""
    return _ISO_DATE.sub(lambda m: f"{m[3]}.{m[2]}.{m[1]}", text)


_LANGUAGE_PREFIX = re.compile(r"^\s*(?:[a-z]{2,3}(?:[-_][A-Za-z]{2})?)\s*:\s+")


def strip_language_prefix(line: str) -> str:
    """Remove a leading "ro: " (any language code) that some models put before a translation."""
    return _LANGUAGE_PREFIX.sub("", line)


def _restore(masker: Masker, text: str, known_ids: tuple[str, ...] = ()) -> str:
    """Put names back. Models sometimes write [PERSON_1] or [[Person 1]]; fix those first.

    Record ids a model wrote into the text are removed.
    """
    return masker.unmask(
        _MANGLED_PLACEHOLDER.sub(r"[[PERSON_\1]]", normalize_dates(strip_ids(text, known_ids)))
    )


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
