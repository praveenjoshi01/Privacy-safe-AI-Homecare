"""Runs every business scenario in features/ (BO1 to BO8 and governance)."""

from __future__ import annotations

import pytest
from pytest_bdd import scenarios

from tests.acceptance.harness import FEATURES_DIR
from tests.acceptance.steps import *  # noqa: F403  (step definitions)

# Every scenario gets the driver parameter, so it runs directly and over HTTP.
pytestmark = pytest.mark.usefixtures("driver_kind")

scenarios(str(FEATURES_DIR))
