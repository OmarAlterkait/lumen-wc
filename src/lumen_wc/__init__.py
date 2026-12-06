"""lumen for water Cherenkov detectors (WCSim: Super-K, WCTE, ANNIE, Hyper-K, IWCD).

    import lumen
    path = lumen.convert("lumen_wc:sk", out="sk.lumen")   # the recipe and its GDML (shipped), once
    det = lumen.load(path)

The recipes are ``lumen_wc.wcsim``; the PMT value sets are ``lumen_wc:<set>`` (``sensor_values/<set>.json``); the
reference manifest of the comparisons is ``REFERENCES`` (``python -m lumen.compare ... --package lumen_wc``).
"""

from __future__ import annotations

from pathlib import Path

from lumen import DetectorEntry
from lumen.inputs import package
from lumen_wc import wcsim, wcsim_tool

# the release (pyproject.toml reads it): known without the installed metadata, as with a checkout on PYTHONPATH
__version__ = "0.2.4"
REFERENCES = Path(__file__).parent / "references.json"
GDML_DIR = Path(__file__).parent / "gdml"  # the shipped GDMLs, with their sources (SOURCES.json)
# the reference tools this package's recipes name beside lumen's g4ref (python -m lumen.compare reference build)
REFERENCE_TOOLS = {"wcsim": wcsim_tool}
# name: lumen.DetectorEntry (the recipe, made from its GDML at conversion: wcsim.gated; its GDML). Every GDML is the
# repaired copy of WCSim's (ANNIE: ANNIEsoft's WCSim's) export and ships here (xz, gdml/SOURCES.json: its source,
# sha256 and rebuild); ``data`` is not read
DETECTORS: dict[str, DetectorEntry] = {
    "sk": DetectorEntry(recipe=wcsim.SK, gdml=GDML_DIR / "sk.gdml.xz"),
    "wcte": DetectorEntry(recipe=wcsim.WCTE, gdml=GDML_DIR / "wcte.gdml.xz"),
    "annie": DetectorEntry(recipe=wcsim.ANNIE, gdml=GDML_DIR / "annie_v2.gdml.xz"),
    "hk": DetectorEntry(recipe=wcsim.HK, gdml=GDML_DIR / "hk.gdml.xz"),
    "hk_id": DetectorEntry(recipe=wcsim.HK_ID, gdml=GDML_DIR / "hk_id.gdml.xz"),
    "hk_od": DetectorEntry(recipe=wcsim.HK_OD, gdml=GDML_DIR / "hk_od.gdml.xz"),
    "iwcd": DetectorEntry(recipe=wcsim.IWCD, gdml=GDML_DIR / "iwcd.gdml.xz"),
}


# the package's prepare (lumen.convert("lumen_wc:NAME")) and the sha256 of each file a conversion reads: lumen's one
# input pipeline (lumen.inputs.package); each recipe (a lumen.MadeRecipe: its readout gate from the detector volume)
# is made from the GDML as converted
prepare, expected = package(REFERENCES, GDML_DIR)
