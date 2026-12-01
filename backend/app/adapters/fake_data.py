"""Small invented data set shared by the fake adapters. All people are fictional."""

from __future__ import annotations

from datetime import UTC, date, datetime

from app.domain.models import (
    CareTask,
    Client,
    Confidence,
    Finding,
    FindingType,
    Origin,
    Period,
    Review,
    ReviewStatus,
    Role,
    User,
    Visit,
)

USERS = [
    User("n-01", "ana", Role.NURSE, language="ro"),
    User("n-02", "maria", Role.NURSE, language="de"),
    User("r-01", "ruth", Role.REVIEWER, language="de"),
    User("a-01", "admin", Role.ADMIN, language="de"),
]

CLIENTS = [
    Client("c-01", "Hilde", "Musterfrau", date(1941, 3, 14)),
    Client("c-02", "Franz", "Beispiel", date(1938, 9, 2)),
]

VISITS = [
    Visit("v-01", "c-01", "n-01", datetime(2026, 12, 1, 8, 30, tzinfo=UTC)),
    Visit("v-02", "c-02", "n-01", datetime(2026, 12, 1, 10, 0, tzinfo=UTC)),
    Visit("v-03", "c-01", "n-02", datetime(2026, 12, 2, 8, 30, tzinfo=UTC)),
]

TASKS = [
    CareTask("t-01", "c-01", "Hausarzt wegen Schlafmedikation kontaktieren"),
    CareTask("t-02", "c-02", "Rezept für Verbandsmaterial abholen"),
]

FINDINGS = [
    Finding(
        id="f-001",
        type=FindingType.SENSOR,
        client_id="c-01",
        period=Period(date(2026, 11, 28), date(2026, 11, 30)),
        payload={"measure": "night_time_activity", "change_percent": 40, "direction": "up"},
        confidence=Confidence.MEDIUM,
        review=Review(ReviewStatus.UNREVIEWED),
        origin=Origin("sensor_fixture", "s-118"),
    ),
    Finding(
        id="f-002",
        type=FindingType.WOUND,
        client_id="c-01",
        period=Period(date(2026, 11, 29), date(2026, 11, 29)),
        payload={
            "location": "left_heel",
            "measure": "area_cm2",
            "value": 4.2,
            "previous_value": 5.0,
        },
        confidence=Confidence.HIGH,
        review=Review(ReviewStatus.REVIEWED, by="r-01", on=date(2026, 11, 29)),
        origin=Origin("wound_fixture", "w-042"),
    ),
]
