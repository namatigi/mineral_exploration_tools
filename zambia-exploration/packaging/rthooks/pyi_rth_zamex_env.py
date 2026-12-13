# PyInstaller runtime hook for zamex Desktop (runs before the app's own code).
#
# 1. Keep the frozen app self-contained. rasterio, pyogrio and pyproj each ship
#    their own GDAL/PROJ build plus matching data (gdal_data, proj_data,
#    proj_dir) and find it next to their own modules. GDAL_DATA / PROJ_DATA /
#    PROJ_LIB inherited from the user's shell (conda, Homebrew, QGIS, OSGeo4W...)
#    would take precedence and point the bundled libraries at data from another
#    GDAL/PROJ version, which breaks CRS handling ("proj.db ... version" errors).
#    Set ZAMEX_KEEP_GEO_ENV=1 to keep them anyway.
# 2. Point OpenSSL (urllib/ssl) and libcurl (GDAL /vsicurl/) at certifi's CA
#    bundle when nothing else is configured; a frozen python.org build has no
#    usable system certificate store of its own.
import os

if not os.environ.get("ZAMEX_KEEP_GEO_ENV"):
    for _var in ("GDAL_DATA", "PROJ_DATA", "PROJ_LIB", "GDAL_DRIVER_PATH"):
        os.environ.pop(_var, None)

try:
    import certifi

    _ca = certifi.where()
    if os.path.isfile(_ca):
        os.environ.setdefault("SSL_CERT_FILE", _ca)
        os.environ.setdefault("CURL_CA_BUNDLE", _ca)
except Exception:  # noqa: BLE001 - never stop the app from starting over this
    pass
