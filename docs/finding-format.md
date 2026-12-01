# Finding format for sensor and wound partners

This is what the sensor and wound teams deliver to the nursing documentation MVP. One envelope for every finding; only `payload` differs by type. The MVP reads findings from files in this format (decision in `docs/SPEC.md` section 3). A live service later replaces the file reader and nothing else.

Synthetic examples: `data/synthetic/findings.json` (24 findings for 10 invented clients) and `data/scenario/findings.json`. Every client in them is invented.

## File

A JSON file holding a list of envelopes, named `findings.json`, UTF-8.

## Envelope

```json
{
  "id": "f-01-2",
  "type": "sensor",
  "client_id": "c-01",
  "period": { "start": "2026-11-27", "end": "2026-11-29" },
  "payload": { "measure": "night_time_activity", "change_percent": 40, "direction": "up" },
  "confidence": "medium",
  "review": { "status": "unreviewed", "by": null, "on": null },
  "source": { "system": "sensor_fixture", "record_id": "s-0102" }
}
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Unique id of this finding. Letters, digits, `.` and `-`, at most 64 characters. A nurse's entry cites it, so it must not change or be reused |
| `type` | yes | `sensor` or `wound` |
| `client_id` | yes | The client the finding is about; the same id the record store uses |
| `period.start`, `period.end` | yes | Dates (`YYYY-MM-DD`) the finding covers. A one-day finding has the same date twice. The system selects findings by `period.end` |
| `payload` | yes | A JSON object. Contents are yours (see below). The system shows it to the model and the nurse as given, and does not interpret it |
| `confidence` | yes | `low`, `medium` or `high`: how sure your system is |
| `review.status` | yes | `unreviewed` or `reviewed`. Only a person in your system sets `reviewed` |
| `review.by`, `review.on` | when reviewed | Who reviewed (a user id) and the date. `null` when unreviewed |
| `source.system`, `source.record_id` | yes | Which of your systems produced it and the id there, so that it can be traced |

## What the system does with the review status

- A **reviewed** finding can support a sentence in a nursing entry.
- An **unreviewed** finding can still be used, but every sentence resting on it is marked **preliminary** and the nurse sees that (decision G6). It is never shown as settled fact.
- This system never changes the review status. If a finding gets reviewed in your system, deliver it again with the same `id` and `review.status: "reviewed"`.

## Payload suggestions

The payload is free, but the model writes better sentences from clear names and units. The fixtures use:

| Type | Payload |
|---|---|
| Sensor, activity | `{"measure": "night_time_activity", "change_percent": 40, "direction": "up"}` |
| Sensor, bathroom | `{"measure": "bathroom_visits_per_night", "value": 4, "previous_value": 2}` |
| Sensor, gait | `{"measure": "walking_speed_m_per_s", "value": 0.6, "previous_value": 0.8}` |
| Wound | `{"location": "left_heel", "measure": "area_cm2", "value": 4.2, "previous_value": 5.0, "note": "wound edge clean"}` |

Do not put names or other identifying text of a person into a payload.

## How the fixtures were made

`data/synthetic/generate.py` writes the synthetic files with a fixed random seed, so the same command gives the same files.
