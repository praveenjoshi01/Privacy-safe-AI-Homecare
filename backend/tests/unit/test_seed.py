from app.adapters.common import SCENARIO_DIR, seed_from_options
from app.domain.seed import finding_from_envelope, finding_to_envelope, load_seed


def test_the_scenario_set_loads():
    seed = load_seed(SCENARIO_DIR)
    assert {u.name for u in seed.users} == {"ana", "maria", "ruth", "admin"}
    assert len(seed.clients) == 2 and len(seed.visits) == 3 and len(seed.findings) == 2
    assert all(v.started_at.tzinfo is not None for v in seed.visits)


def test_the_default_seed_is_the_scenario_set():
    assert seed_from_options({}) == load_seed(SCENARIO_DIR)
    assert seed_from_options({"seed": "data/scenario"}) == load_seed(SCENARIO_DIR)


def test_a_finding_survives_the_partner_format():
    for finding in load_seed(SCENARIO_DIR).findings:
        assert finding_from_envelope(finding_to_envelope(finding)) == finding
