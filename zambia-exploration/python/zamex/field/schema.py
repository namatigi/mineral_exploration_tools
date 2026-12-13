"""The field soil-sample record: one definition used by the mobile forms
(``forms.py``), field-data import (``ingest.py``) and validation.

Field names are the column names in ODK Central / KoboToolbox exports and in
the QField GeoPackage. Forms must stay flat (no groups) so the names do not
get group prefixes.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    name: str
    #: text | integer | decimal | select_one | select_multiple | geopoint | barcode | image
    kind: str
    label: str
    required: bool = False
    choices: str | None = None  # key into CHOICES for select types
    min: float | None = None
    max: float | None = None
    hint: str = ""
    #: XLSForm relevance expression; the field only applies when it is true
    relevant: str | None = None
    #: regular expression the value must match (text fields)
    pattern: str | None = None


CHOICES: dict[str, list[tuple[str, str]]] = {
    "sample_type": [
        ("soil", "Soil"),
        ("termite_mound", "Termite mound (termitaria)"),
        ("stream_sediment", "Stream sediment"),
        ("rock_chip", "Rock chip"),
    ],
    "qc_type": [("routine", "Routine sample"), ("field_duplicate", "Field duplicate")],
    "horizon": [
        ("A", "A horizon (topsoil)"),
        ("B", "B horizon (subsoil)"),
        ("C", "C horizon (weathered parent rock)"),
        ("laterite", "Laterite"),
        ("ferricrete", "Ferricrete"),
        ("saprolite", "Saprolite"),
        ("kalahari_sand", "Kalahari sand"),
        ("alluvium", "Alluvium / colluvium"),
        ("mound", "Termite mound material"),
    ],
    "texture": [
        ("sand", "Sand"),
        ("loamy_sand", "Loamy sand"),
        ("sandy_loam", "Sandy loam"),
        ("loam", "Loam"),
        ("silt_loam", "Silt loam"),
        ("silt", "Silt"),
        ("sandy_clay_loam", "Sandy clay loam"),
        ("clay_loam", "Clay loam"),
        ("silty_clay_loam", "Silty clay loam"),
        ("sandy_clay", "Sandy clay"),
        ("silty_clay", "Silty clay"),
        ("clay", "Clay"),
    ],
    "moisture": [("dry", "Dry"), ("moist", "Moist"), ("wet", "Wet")],
    "landform": [
        ("crest", "Crest / ridge"),
        ("upper_slope", "Upper slope"),
        ("mid_slope", "Mid slope"),
        ("lower_slope", "Lower slope"),
        ("valley", "Valley floor"),
        ("dambo", "Dambo (seasonal wetland)"),
        ("flat", "Flat / plateau"),
    ],
    "vegetation": [
        ("miombo", "Miombo woodland"),
        ("grassland", "Grassland"),
        ("cultivated", "Cultivated"),
        ("cleared", "Cleared / burnt"),
        ("wetland", "Wetland"),
        ("other", "Other"),
    ],
    "contamination": [
        ("none", "None seen"),
        ("road", "Road or track"),
        ("mine_waste", "Mine waste / tailings"),
        ("smelter_fallout", "Smelter fallout area"),
        ("village", "Village / dwelling"),
        ("cultivation", "Fertiliser / cultivation"),
        ("other", "Other"),
    ],
    "sieve_fraction": [("lt2mm", "< 2 mm"), ("lt180um", "< 180 µm (-80 mesh)")],
}

#: Munsell notation such as "10YR 4/6", "7.5YR 5/8", "2.5Y 6/4" or neutral "N 5/0".
MUNSELL_PATTERN = r"^((10|[0-9](\.[05])?)(R|YR|Y|GY|G|BG|B|PB|P|RP)|N) ?[0-9](\.[0-9])?/[0-9]{1,2}$"

FIELDS: list[Field] = [
    Field("sample_id", "barcode", "Sample ID (scan the bag tag)", required=True,
          hint="Format like ZS0001275; the last digit is a check digit"),
    Field("target_id", "text", "Target ID", hint="e.g. T014; leave blank for background samples"),
    Field("sample_type", "select_one", "Sample type", required=True, choices="sample_type"),
    Field("qc_type", "select_one", "QC type", required=True, choices="qc_type"),
    Field("duplicate_of", "text", "Duplicate of sample ID", required=True,
          relevant="${qc_type} = 'field_duplicate'", hint="The routine sample this duplicates"),
    Field("gps", "geopoint", "GPS position", required=True, hint="Wait until accuracy is better than 10 m"),
    Field("collector", "text", "Collector", required=True),
    Field("horizon", "select_one", "Horizon sampled", required=True, choices="horizon"),
    Field("depth_cm", "integer", "Sample depth (cm)", required=True, min=0, max=300),
    Field("munsell", "text", "Munsell colour (moist), e.g. 7.5YR 5/6", pattern=MUNSELL_PATTERN),
    Field("texture", "select_one", "Texture (hand test)", choices="texture"),
    Field("moisture", "select_one", "Moisture", choices="moisture"),
    Field("coarse_fragments_pct", "integer", "Coarse fragments (%)", min=0, max=100),
    Field("landform", "select_one", "Landform position", choices="landform"),
    Field("slope_deg", "integer", "Slope (degrees)", min=0, max=90),
    Field("vegetation", "select_one", "Vegetation", choices="vegetation"),
    Field("contamination", "select_multiple", "Possible contamination nearby", required=True, choices="contamination"),
    Field("sieve_fraction", "select_one", "Sieve fraction", choices="sieve_fraction"),
    Field("weight_g", "decimal", "Sample weight (g)", min=0, max=5000),
    Field("photo_site", "image", "Photo: site or pit"),
    Field("photo_sample", "image", "Photo: sample in bag"),
    Field("notes", "text", "Notes"),
]

FIELDS_BY_NAME = {f.name: f for f in FIELDS}

#: Field records with worse GPS accuracy than this are flagged.
GPS_ACCURACY_MAX_M = 10.0
#: Samples further than this from their planned position are flagged.
LOCATION_TOLERANCE_M = 30.0


def choice_values(key: str) -> list[str]:
    return [v for v, _ in CHOICES[key]]
