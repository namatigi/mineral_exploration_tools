"""Storage for the data hub.

* Vector layers go to a GeoPackage (default) or to PostGIS when
  ``hub.postgis_url`` is set in the config.
* Rasters, already resampled onto the model grid, go to GeoTIFFs.
* ``catalog.csv`` records where every layer came from, its licence, a
  checksum of the source file and when it was ingested, so results can be
  traced back to GSD or other sources.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import pandas as pd

from zamex.config import Config

CATALOG_COLUMNS = [
    "name", "kind", "source_path", "stored_as", "crs", "summary",
    "source", "licence", "sha256", "ingested_utc",
]


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


class Hub:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.gpkg = cfg.path("hub")
        self.catalog_path = cfg.path("catalog")
        self.grid_dir = cfg.path("grids")
        self.postgis_url = cfg.postgis_url
        self._engine = None

    # ---- vectors -------------------------------------------------------
    def _pg(self):
        if self._engine is None:
            try:
                from sqlalchemy import create_engine
            except ImportError as exc:
                raise ImportError("PostGIS needs: pip install '.[postgis]'") from exc
            self._engine = create_engine(self.postgis_url)
        return self._engine

    def write_vector(self, gdf: gpd.GeoDataFrame, name: str) -> str:
        if self.postgis_url:
            gdf.to_postgis(name, self._pg(), if_exists="replace", index=False)
            return f"postgis:{name}"
        self.gpkg.parent.mkdir(parents=True, exist_ok=True)
        gdf.to_file(self.gpkg, layer=name, driver="GPKG")
        return f"{self.gpkg.name}:{name}"

    def read_vector(self, name: str) -> gpd.GeoDataFrame:
        if not self.has_vector(name):
            raise FileNotFoundError(f"layer '{name}' is not in the hub; run `zamex ingest` first")
        if self.postgis_url:
            return gpd.read_postgis(f'SELECT * FROM "{name}"', self._pg(), geom_col="geometry")
        return gpd.read_file(self.gpkg, layer=name)

    def has_vector(self, name: str) -> bool:
        if self.postgis_url:
            from sqlalchemy import inspect

            return inspect(self._pg()).has_table(name)
        return self.gpkg.exists() and name in set(gpd.list_layers(self.gpkg)["name"])

    # ---- rasters -------------------------------------------------------
    def raster_path(self, name: str) -> Path:
        return self.grid_dir / f"{name}.tif"

    # ---- tables (pXRF readings, lab assays): CSV next to the hub -------
    def table_path(self, name: str) -> Path:
        return self.gpkg.parent / "tables" / f"{name}.csv"

    def has_table(self, name: str) -> bool:
        return self.table_path(name).exists()

    def read_table(self, name: str) -> pd.DataFrame:
        if not self.has_table(name):
            raise FileNotFoundError(f"table '{name}' is not in the hub yet")
        return pd.read_csv(self.table_path(name), dtype={"sample_id": str, "reading_id": str})

    def write_table(self, df: pd.DataFrame, name: str) -> Path:
        path = self.table_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)
        return path

    # ---- provenance ----------------------------------------------------
    def catalog(self) -> pd.DataFrame:
        if self.catalog_path.exists():
            return pd.read_csv(self.catalog_path)
        return pd.DataFrame(columns=CATALOG_COLUMNS)

    def register(self, **row) -> None:
        row = {c: row.get(c, "") for c in CATALOG_COLUMNS}
        row["ingested_utc"] = row["ingested_utc"] or datetime.now(timezone.utc).isoformat(timespec="seconds")
        cat = self.catalog()
        cat = cat[cat["name"] != row["name"]]
        new = pd.DataFrame([row], columns=CATALOG_COLUMNS)
        cat = new if cat.empty else pd.concat([cat, new], ignore_index=True)
        self.catalog_path.parent.mkdir(parents=True, exist_ok=True)
        cat.to_csv(self.catalog_path, index=False)
