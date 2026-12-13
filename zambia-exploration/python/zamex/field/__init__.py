"""Stage 2: field and soil module.

* ``schema``   one definition of a field soil-sample record, shared by the
               mobile forms, field-data import and validation
* ``ids``      sample IDs with a check digit, to catch typos on bags and tags
* ``design``   soil-sampling plans over targets (grid geometry in Rust)
* ``forms``    XLSForm (ODK Collect / KoboToolbox) and QField GeoPackage
* ``ingest``   field records → validated hub layer, with a QA report
* ``geochem``  pXRF and laboratory assay import, calibration
* ``qaqc``     certified reference materials, blanks and duplicates
* ``anomaly``  soil anomalies, gridded maps, and new training labels for
               the prospectivity model
"""
