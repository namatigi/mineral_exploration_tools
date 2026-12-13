from pathlib import Path

import pytest

from zamex.config import Config

PROJECT = Path(__file__).resolve().parents[1]
DEMO_YAML = PROJECT / "config" / "demo.yaml"


@pytest.fixture
def small_demo_cfg(tmp_path) -> Config:
    """The demo config, coarse and fast, writing into a temp folder."""
    return Config.load(DEMO_YAML, overrides={
        "root": str(tmp_path),
        "area": {"resolution_m": 400},
        "model": {"n_bags": 4, "n_estimators": 60, "n_folds": 4},
        "survey": {"max_targets": 2, "line_spacing_m": 200},
    })
