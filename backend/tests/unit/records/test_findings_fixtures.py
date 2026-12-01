"""The fixture finding source behaves like the fake one on the same data."""

from __future__ import annotations

from datetime import date

import pytest

from app.adapters.findings import fake, fixtures


def test_same_answers_as_the_fake_source_on_the_scenario_set():
    real, stand_in = fixtures.build({}), fake.build({})
    for client in ("c-01", "c-02", "c-unknown"):
        for since in (None, date(2026, 11, 30), date(2027, 1, 1)):
            assert real.findings_for(client, since) == stand_in.findings_for(client, since)


def test_reads_a_findings_file_in_the_envelope_format(tmp_path):
    path = tmp_path / "findings.json"
    path.write_text(
        '[{"id": "f-9", "type": "sensor", "client_id": "c-9",'
        ' "period": {"start": "2026-11-28", "end": "2026-11-30"}, "payload": {"x": 1},'
        ' "confidence": "low", "review": {"status": "unreviewed", "by": null, "on": null},'
        ' "source": {"system": "sensor_fixture", "record_id": "s-1"}}]'
    )
    (finding,) = fixtures.build({"file": str(path)}).findings_for("c-9")
    assert finding.id == "f-9" and not finding.reviewed and finding.payload == {"x": 1}


def test_a_broken_file_is_an_error_not_an_empty_list(tmp_path):
    path = tmp_path / "findings.json"
    path.write_text('[{"id": "f-9"}]')
    with pytest.raises(KeyError):
        fixtures.build({"file": str(path)})
