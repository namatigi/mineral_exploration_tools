"""``zamex-desktop --selftest``: prove the installed app's scientific stack works.

Runs a tiny but real pipeline (synthetic data → hub → features → model →
targets → drone plans) in a temporary folder. It exercises the bundled
GDAL/PROJ data, geopandas, scikit-learn, matplotlib and the Rust extension,
which are the usual casualties of packaging. Prints ``SELFTEST OK`` on
success and returns a process exit code.
"""

from __future__ import annotations

import sys
import tempfile
import time
import traceback
from pathlib import Path


def run() -> int:
    t0 = time.time()
    try:
        import numpy as np

        from zamex import kernels

        d = kernels.distance_transform(np.eye(4, dtype=bool), 10.0)
        assert abs(d[0, 3] - 10 * 5**0.5) < 1e-9, d  # nearest diagonal cell to (0,3) is (1,1)
        print("rust kernels: ok", flush=True)

        import pyproj
        import rasterio

        t = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32735", always_xy=True)
        x, _ = t.transform(27.85, -12.55)
        assert 580_000 < x < 600_000, x
        print(f"proj {pyproj.proj_version_str}, gdal {rasterio.__gdal_version__}: ok", flush=True)

        from zamex.app.resources import gcs_binary, template
        from zamex.config import Config
        from zamex.demo.synthetic import generate
        from zamex.pipeline import run_all

        with tempfile.TemporaryDirectory() as tmp:
            cfg = Config.load(template("demo.yaml"), overrides={
                "root": tmp,
                "area": {"resolution_m": 1000},
                "model": {"n_bags": 2, "n_estimators": 20, "n_folds": 2},
                "survey": {"max_targets": 1, "line_spacing_m": 400},
            })
            generate(cfg, seed=3)
            result = run_all(cfg)
            assert result["model"]["targets"]["count"] > 0, "no targets"
            assert Path(result["model"]["outputs"]["map"]).exists(), "no map"
            assert (cfg.path("missions") / "mission_summary.csv").exists(), "no drone plans"
        print("pipeline (synthetic): ok", flush=True)
        gcs = gcs_binary()
        print(f"zamex-gcs: {gcs if gcs else 'not found (drone checks unavailable)'}", flush=True)
        print(f"SELFTEST OK in {time.time() - t0:.1f} s", flush=True)
        return 0
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print("SELFTEST FAILED", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(run())
