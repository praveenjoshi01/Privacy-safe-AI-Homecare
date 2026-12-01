"""Writes record.json and findings.json of the synthetic demo data set.

Run from the repository root:  python3 data/synthetic/generate.py

Everything here is invented. The names are made up, the dates are fixed and
the random choices use a fixed seed, so running it again gives the same files.
The output is checked in; this script is how to change it.

Layout of the data set (format: app/domain/seed.py):
  record.json    users, 10 clients, visits, tasks, approved entries
  findings.json  sensor and wound findings in the partner envelope format
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
CET = timezone(timedelta(hours=1))  # Austria in winter
rng = random.Random(2026)

USERS = [
    {"id": "n-01", "name": "ana", "display_name": "Ana Popescu", "role": "nurse", "language": "ro"},
    {"id": "n-02", "name": "maria", "display_name": "Maria Huber", "role": "nurse", "language": "de"},
    {"id": "r-01", "name": "ruth", "display_name": "Ruth Steiner", "role": "reviewer", "language": "de"},
    {"id": "a-01", "name": "admin", "display_name": "Admin Demo", "role": "admin", "language": "de"},
]

# Gender by given name (FHIR administrative-gender codes), so a draft says "der Klient" or "die Klientin" correctly.
GENDER = {"Gertrude": "female", "Josef": "male", "Elfriede": "female", "Walter": "male",
          "Margarete": "female", "Anton": "male", "Herta": "female", "Karl": "male",
          "Rosa": "female", "Friedrich": "male"}

# (given name, family name, birth date, nurse, has a wound, has a sensor)
# Every client has at least one finding dated 2026-12-01, the day before the open
# visit, so a draft for that visit always has fresh findings to cite.
CLIENTS = [
    ("Gertrude", "Hofer", "1938-02-11", "n-01", True, True),
    ("Josef", "Brandl", "1942-06-30", "n-02", False, True),
    ("Elfriede", "Kainz", "1936-11-05", "n-01", True, False),
    ("Walter", "Leitner", "1940-04-19", "n-02", False, True),
    ("Margarete", "Pichler", "1945-09-23", "n-01", False, True),
    ("Anton", "Moser", "1937-01-08", "n-02", True, True),
    ("Herta", "Wallner", "1943-12-02", "n-01", False, True),
    ("Karl", "Aigner", "1939-07-17", "n-02", True, False),
    ("Rosa", "Egger", "1941-03-29", "n-01", False, True),
    ("Friedrich", "Holzer", "1944-10-14", "n-02", True, True),
]

# Sentences the nurse dictates: (section, German, Romanian). The Romanian
# version is what Ana says; the German is what ends up in the entry.
GENERAL = [
    ("Allgemeinzustand", "Allgemeinzustand stabil, Stimmung ausgeglichen.",
     "Starea generală stabilă, dispoziție echilibrată."),
    ("Allgemeinzustand", "Hat nachts schlecht geschlafen und wirkt müde.",
     "A dormit prost noaptea și pare obosit(ă)."),
    ("Allgemeinzustand", "Appetit gut, das Frühstück wurde vollständig gegessen.",
     "Apetit bun, micul dejun a fost mâncat complet."),
    ("Allgemeinzustand", "Trinkmenge heute gering, zum Trinken motiviert.",
     "Cantitate mică de lichide astăzi, încurajat(ă) să bea."),
    ("Allgemeinzustand", "Mobilität unverändert, geht mit dem Rollator sicher.",
     "Mobilitate neschimbată, merge sigur cu rolatorul."),
    ("Allgemeinzustand", "Klagt über Schmerzen im Rücken, Schmerzstärke 4 von 10.",
     "Se plânge de dureri de spate, intensitate 4 din 10."),
]
MEASURES = [
    ("Durchgeführte Maßnahmen", "Medikamente gerichtet und die Einnahme kontrolliert.",
     "Medicamentele au fost pregătite și administrarea verificată."),
    ("Durchgeführte Maßnahmen", "Körperpflege am Waschbecken mit Unterstützung durchgeführt.",
     "Igiena corporală efectuată la chiuvetă, cu sprijin."),
    ("Durchgeführte Maßnahmen", "Blutdruck gemessen: 135 zu 80.",
     "Tensiune măsurată: 135 la 80."),
    ("Durchgeführte Maßnahmen", "Kompressionsstrümpfe angezogen.",
     "Ciorapii de compresie au fost puși."),
    ("Durchgeführte Maßnahmen", "Durch die Wohnung mobilisiert, Sturzprophylaxe besprochen.",
     "Mobilizat(ă) prin locuință, s-a discutat prevenirea căderilor."),
]
WOUND_CARE = (
    "Durchgeführte Maßnahmen",
    "Verbandwechsel durchgeführt, Wundrand reizlos.",
    "Pansament schimbat, marginea rănii fără iritații.",
)
TASKS = [
    "Hausarzt wegen der Schlafmedikation kontaktieren",
    "Rezept für Verbandsmaterial abholen",
    "Physiotherapie-Termin vereinbaren",
    "Angehörige über den Hilfsmittelbedarf informieren",
    "Blutzuckerprotokoll beim nächsten Besuch ansehen",
    "Fußpflege anfragen",
]
LOCATIONS = {
    "left_heel": "an der linken Ferse",
    "sacrum": "am Kreuzbein",
    "right_shin": "am rechten Schienbein",
}


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=CET)


# The demo story. These clients are built so that a nurse who adds one entry and
# opens the handover sees something under "changes" (the new entry), "open items"
# (open tasks) and "watch" (a sentence resting on an unreviewed finding):
#   c-01 Hofer: new findings since the last visit, one reviewed and one unreviewed
#   c-05 Pichler, c-09 Egger: an unreviewed finding cited in the second-to-last entry
SHOWCASE = {1, 5, 9}
# Clients (by number) that Maria also visits on 2026-12-02, besides their own nurse.
MARIA_COVERS = {1, 9}


def make_findings(cid: str, has_wound: bool, has_sensor: bool, showcase: bool) -> list[dict]:
    found: list[dict] = []
    n = 0

    def add(kind, end, payload, confidence, reviewed, record):
        nonlocal n
        n += 1
        start = end - timedelta(days=3 if kind == "sensor" else 0)
        found.append({
            "id": f"f-{cid}-{n}",
            "type": kind,
            "client_id": f"c-{cid}",
            "period": {"start": start.isoformat(), "end": end.isoformat()},
            "payload": payload,
            "confidence": confidence,
            "review": (
                {"status": "reviewed", "by": "r-01", "on": (end + timedelta(days=1)).isoformat()}
                if reviewed else {"status": "unreviewed", "by": None, "on": None}
            ),
            "source": {"system": f"{kind}_fixture", "record_id": f"{record}-{cid}{n}"},
        })

    if has_sensor:
        reviewed = rng.random() < 0.6
        add("sensor", date(2026, 11, 27 if showcase else 22), {"measure": "night_time_activity",
            "change_percent": rng.choice([20, 35, 40, 55]), "direction": "up"},
            rng.choice(["medium", "high"]), reviewed and not showcase, "s")
        add("sensor", date(2026, 12, 1), rng.choice([
            {"measure": "night_time_activity", "change_percent": rng.choice([30, 45]), "direction": "up"},
            {"measure": "bathroom_visits_per_night", "value": rng.choice([3, 4, 5]), "previous_value": 2},
            {"measure": "walking_speed_m_per_s", "value": 0.6, "previous_value": 0.8},
        ]), rng.choice(["low", "medium"]), rng.random() < 0.4 and not showcase, "s")
    if has_wound:
        loc = rng.choice(list(LOCATIONS))
        area = round(rng.uniform(3.0, 7.0), 1)
        add("wound", date(2026, 11, 20), {"location": loc, "measure": "area_cm2",
            "value": area, "previous_value": round(area + 1.0, 1)}, "high", True, "w")
        add("wound", date(2026, 12, 1), {"location": loc, "measure": "area_cm2",
            "value": round(area - 0.6, 1), "previous_value": area,
            "note": rng.choice(["wound edge clean", "slight redness", "less exudate"])},
            rng.choice(["medium", "high"]), rng.random() < 0.5 or showcase, "w")
    return found


def finding_sentence(f: dict) -> str:
    p = f["payload"]
    if f["type"] == "wound":
        where = LOCATIONS[p["location"]]
        smaller = p["value"] < p["previous_value"]
        return (f"Wunde {where}: Fläche {p['value']} cm², zuvor {p['previous_value']} cm², "
                f"{'kleiner' if smaller else 'größer'} geworden.")
    if p["measure"] == "night_time_activity":
        return f"Sensor: nächtliche Aktivität um {p['change_percent']} Prozent erhöht."
    if p["measure"] == "bathroom_visits_per_night":
        return f"Sensor: {p['value']} Toilettengänge pro Nacht, zuvor {p['previous_value']}."
    return f"Sensor: Gehgeschwindigkeit {p['value']} Meter pro Sekunde, zuvor {p['previous_value']}."


def main() -> None:
    clients, visits, tasks, entries, findings = [], [], [], [], []
    for index, (given, family, born, nurse, wound, sensor) in enumerate(CLIENTS, start=1):
        cid = f"{index:02d}"
        clients.append({"id": f"c-{cid}", "given_name": given, "family_name": family,
                        "birth_date": born, "gender": GENDER[given]})
        client_findings = make_findings(cid, wound, sensor, index in SHOWCASE)
        findings += client_findings

        open_task_ids = []
        for j, text in enumerate(rng.sample(TASKS, 2), start=1):
            done = j == 2 and index % 2 == 0
            tasks.append({"id": f"t-{cid}-{j}", "client_id": f"c-{cid}", "description": text,
                          "status": "done" if done else "open"})
            if not done:
                open_task_ids.append(f"t-{cid}-{j}")

        # four to six earlier visits, ending the day before the open visit
        days = sorted(rng.sample(range(16, 31), rng.randint(4, 6)))
        if index in SHOWCASE:  # the unreviewed finding (ends 11-27) is cited on 11-28
            days = sorted(rng.sample(range(16, 27), 2)) + [28, 30]
        previous_entry = None
        cited_findings: set[str] = set()
        for k, day_of_month in enumerate(days, start=1):
            day = date(2026, 11, day_of_month)
            start = at(day, rng.choice([8, 9, 10]), rng.choice([0, 15, 30]))
            end = start + timedelta(minutes=rng.choice([35, 45, 60]))
            vid = f"v-{cid}-{k:02d}"
            visits.append({"id": vid, "client_id": f"c-{cid}", "nurse_id": nurse,
                           "started_at": start.isoformat(), "ended_at": end.isoformat()})
            if k == len(days) and index % 5 == 0:
                continue  # a visit whose entry was never written: gaps happen

            picked = [rng.choice(GENERAL), rng.choice(GENERAL)]
            picked = list(dict.fromkeys(picked))
            picked += rng.sample(MEASURES, 2)
            dictation_id = f"d-{cid}-{k:02d}"
            dictation_ref = [{"kind": "dictation", "id": dictation_id}]
            sentences = [
                {"section": s, "text": de, "sources": dictation_ref, "preliminary": False}
                for s, de, _ in picked
            ]
            ro = " ".join(r for *_, r in picked)
            de_text = " ".join(de for _, de, _ in picked)

            new = [f for f in client_findings
                   if f["id"] not in cited_findings and date.fromisoformat(f["period"]["end"]) <= day]
            for f in new:
                cited_findings.add(f["id"])
                unreviewed = f["review"]["status"] == "unreviewed"
                sentences.append({"section": "Beobachtungen und Befunde",
                                  "text": finding_sentence(f),
                                  "sources": [{"kind": "finding", "id": f["id"]}],
                                  "preliminary": unreviewed})
                if f["type"] == "wound":
                    s, de, r = WOUND_CARE
                    sentences.append({"section": s, "text": de, "sources": dictation_ref,
                                      "preliminary": False})
                    de_text += " " + de
                    ro += " " + r
            if previous_entry is not None and rng.random() < 0.6:
                sentences.append({"section": "Allgemeinzustand",
                                  "text": "Verlauf gegenüber dem letzten Besuch ohne Auffälligkeit.",
                                  "sources": [{"kind": "entry", "id": previous_entry}],
                                  "preliminary": False})
            if open_task_ids and k == len(days):
                sentences.append({"section": "Offene Punkte",
                                  "text": next(t["description"] for t in tasks
                                               if t["id"] == open_task_ids[0]) + " (weiterhin offen).",
                                  "sources": [{"kind": "task", "id": open_task_ids[0]}],
                                  "preliminary": False})

            order = ["Allgemeinzustand", "Beobachtungen und Befunde", "Durchgeführte Maßnahmen",
                     "Offene Punkte"]
            sentences.sort(key=lambda s: order.index(s["section"]))
            eid = f"e-{cid}-{k:02d}"
            created = end + timedelta(minutes=10)
            entries.append({
                "id": eid, "visit_id": vid, "client_id": f"c-{cid}", "author_id": nurse,
                "sentences": sentences,
                "created_at": created.isoformat(),
                "dictation_id": dictation_id,
                "transcript": ro if nurse == "n-01" else de_text,
                "transcript_language": "ro" if nurse == "n-01" else "de",
                "model": "gemma3:27b",
                "approved_by": nurse,
                "approved_at": (created + timedelta(minutes=6)).isoformat(),
            })
            previous_entry = eid

        # the visit that is still to come: no entry yet
        visits.append({"id": f"v-{cid}-99", "client_id": f"c-{cid}", "nurse_id": nurse,
                       "started_at": at(date(2026, 12, 2), 8 + index % 4, 15 * (index % 3)).isoformat()})
        if index in MARIA_COVERS:
            # Maria also has an open visit with this client later the same day, so
            # a second nurse can open the handover from her own visit list.
            visits.append({"id": f"v-{cid}-98", "client_id": f"c-{cid}", "nurse_id": "n-02",
                           "started_at": at(date(2026, 12, 2), 14, 0).isoformat()})

    record = {
        "_about": "Synthetic demo data set: 10 invented clients with visit histories. "
                  "Generated by generate.py; do not edit by hand.",
        "users": USERS, "clients": clients, "visits": visits, "tasks": tasks, "entries": entries,
    }
    (HERE / "record.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "findings.json").write_text(
        json.dumps(findings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(clients)} clients, {len(visits)} visits, {len(entries)} entries, "
          f"{len(tasks)} tasks, {len(findings)} findings")


if __name__ == "__main__":
    main()
