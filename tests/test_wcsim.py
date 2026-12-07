"""lumen-wc's recipes, value sets and references: each value set loads with its provenance and reproduces WCSim's own
numbers; each timed group has its readout gate; the reference engine gates. (Moved from lumen's unit tests.)"""

import json
import lzma
import re
from importlib import resources
from pathlib import Path

import jax.numpy as jnp
import numpy as np
import pytest

from lumen import sensors, testing
from lumen.readout import hits as hm
from lumen_wc import DETECTORS, REFERENCES, wcsim

SETS = ("sk_r3600", "wcte_r14374", "wcsim_annie_R7081", "wcsim_annie_D784KFLB", "wcsim_annie_R5912HQE",
        "wcsim_annie_R7081HQE", "wcsim_bl20_hqe", "wcsim_r14374", "wcsim_r14374_fdod", "wcsim_r12199_02")  # fmt: skip


def _load(name):
    return testing.load_value_set(f"lumen_wc:{name}")


@pytest.mark.parametrize("name", SETS)
def test_shipped_set_loads_each_number_sourced(name):
    """Each set loads with its provenance; each number is transcribed (provenance.fields) or a stated choice
    (provenance.choices), never both and never neither (lumen.testing.check_value_set)."""
    testing.check_value_set(f"lumen_wc:{name}")


def test_a_transcribed_sets_note_is_its_provenance_not_a_warning():
    """A transcribed set loads without a warning (one at every lumen.load); its note stays in its provenance."""
    import warnings

    d = json.loads((Path(str(resources.files("lumen_wc"))) / "sensor_values/sk_r3600.json").read_text())
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        m = sensors.model_from_dict(d)
    assert "timing unverified" in m.provenance["warning"]


def test_sk_spe_and_threshold_reproduce_wcsim():
    """The SK set's SPE table is WCSim's rn1pe (mean 0.9993 pe) and its threshold gives WCSim's A_1 = 0.7390."""
    m = _load("sk_r3600")
    mean, _ = m.charge.moments({f: jnp.asarray(m.values[f"charge/{f}"]) for f in m.charge.fields()})
    np.testing.assert_allclose(float(mean), 0.99935, atol=2e-5)  # the SPE mean of WCSim's SK charge table
    v = m.split(m.defaults("pmt", 1), "pmt")
    v = {
        k: ({a: jnp.asarray(b, jnp.float32) for a, b in x.items()} if isinstance(x, dict) else x) for k, x in v.items()
    }
    n, n_neg, q = hm.charge_grid(m)
    dq = m.charge_step
    spe = np.asarray(m.charge.pmf(v["charge"], np.r_[q - dq / 2, q[-1] + dq / 2]))
    acc = np.asarray(m.threshold.accept(v["threshold"], jnp.asarray(q, jnp.float32)))
    np.testing.assert_allclose(np.sum(spe * acc), 0.73902, atol=1e-3)  # the reference's closed form


def test_sk_ce_is_current_wcsim_s_flat_100_percent():
    """SK's collection efficiency is WCSim's current one, 100 % at every angle (the 2011 table is not used)."""
    m = _load("sk_r3600")
    assert np.all(np.asarray(m.values["ce"]) == 1.0) and "GetCollectionEfficiencyArray" in m.provenance["fields"]["ce"]


@pytest.mark.parametrize("name", SETS)
def test_wcsim_sets_hold_the_datasheet_qe(name):
    """The WCSim sets' QE is the datasheet QE as WCSim publishes it (the cathode model divides by its own absorptance,
    lumen.surfaces.types.per_normal), said in the provenance; no fixed factor is divided into it."""
    text = _load(name).provenance["fields"]["qe"]
    assert "the datasheet QE as published" in text and "0.68" not in text and "version" not in text


HK_GATES = {"hk": 1400.0, "hk_id": 1450.0, "hk_od": 1450.0, "iwcd": 1050.0}  # ns: the shipped GDMLs' rule values


@pytest.mark.parametrize("name", sorted(HK_GATES))
def test_the_readout_gate_is_the_rule_on_the_detector_volume(name):
    """Each WCSim recipe's gate is computed at conversion from its GDML (wcsim.readout_gate: 950 ns after the trigger
    plus the detector volume's longest chord at the water's group speed, rounded up to 50 ns), on every timed group;
    the shipped GDMLs give HK 1400 ns (94 m), the realistic HK FD 1450 ns (98 m) and IWCD 1050 ns (12 m)."""
    from lumen import DetectorEntry, inputs
    from lumen_wc import GDML_DIR

    entry = DETECTORS[name]
    with inputs.gdml_file(entry.gdml, GDML_DIR) as gdml:
        made = entry.recipe(gdml, {})
    assert {name} == testing.check_readout_gates({name: DetectorEntry(recipe=made, gdml=entry.gdml)})
    assert {g.readout["gate"] for g in made.groups} == {(0.0, HK_GATES[name])}


def test_the_readout_gate_rule(tmp_path):
    """A tube of SK's WCSim water volume (35.8 m x 36.2 m: a 51 m chord, 235 ns) gives 1200 ns."""
    (tmp_path / "t.gdml").write_text(
        '<gdml><solids><tube name="b" rmax="17919.5388031059" z="36242" deltaphi="360" aunit="deg" lunit="mm"/>'
        '</solids><structure><volume name="WCBarrel0x1"><solidref ref="b"/></volume></structure></gdml>'
    )
    assert wcsim.detector_chord(tmp_path / "t.gdml") == pytest.approx(50.97, abs=0.01)
    assert wcsim.readout_gate(tmp_path / "t.gdml") == (0.0, 1200.0)


def test_every_input_is_checked_by_one_rule(tmp_path):
    """Every file a conversion reads has a sha256 this package records; another file, or one with another sha256, is
    refused before anything reads it."""
    import lumen_wc
    from lumen import inputs
    from lumen_wc import GDML_DIR

    stray = tmp_path / "annie_v2.gdml"  # a shipped file's name, not where it ships
    stray.write_text("<gdml/>")
    with pytest.raises(inputs.InputError, match="records no sha256"), lumen_wc.prepare(wcsim.ANNIE, stray, {}):
        pass
    assert lumen_wc.DETECTORS["annie"].gdml == GDML_DIR / "annie_v2.gdml.xz"  # every GDML ships (SOURCES.json)
    with pytest.raises(inputs.InputError, match="records no sha256"):
        lumen_wc.expected(tmp_path / "other.gdml")


def test_the_engine_lumen_follows_gates_and_other_references_of_its_detector_cross_check():
    """g4ref (Geant4 10.7.4; what g4ref changes in it: refs/README.md) on the overlap-free export gates, with its run
    on the original GDML named beside it where the export rewrote overlaps (ANNIE, Hyper-K ID and OD; none where it
    is written as it is: Super-K, WCTE, Hyper-K, IWCD);
    every detector's other simulation, WCSim, is then a reported cross-check (ANNIE has none: its WCSim runs on
    Geant4 10.1.3, which lumen-sim does not hold). No entry scales a parameter to pass."""
    from lumen.compare import references

    gate = testing.check_references_gate(REFERENCES)
    g4 = ("annie_g4", "wcte_g4", "sk_g4", "hk_g4", "iwcd_g4", "hk_id_g4", "hk_od_g4")
    assert all(gate[n] for n in g4)
    m = (REFERENCES,)
    originals = {n: references.original(references.spec("charge", n, m)["reference"], m) for n in g4}
    plain = ("sk_g4", "wcte_g4", "hk_g4", "iwcd_g4")  # their exports rewrote nothing
    assert all(originals[n] is None for n in plain)
    assert all(originals[n] == n[:-3].replace("_", "-") + "-g4ref-original" for n in g4 if n not in plain)
    assert not any(gate[n] for n in ("wcte", "sk", "hk", "iwcd", "hk_id", "hk_od"))  # WCSim: cross-checks
    assert "annie" not in gate


def test_the_examples_recipe_regenerates_lumen_wc_0_2_0_s_two_events():
    """sk-g4ref-examples runs what made the events lumen-wc 0.2.0 downloaded (g4ref-events-wc-933e631d, their
    meta): the original GDML, a mu- and an e- of 600 MeV at the centre along x, seeds 3111001 and 3111002, Cherenkov
    light, WCSim's hit rule and Geant4's own Cherenkov count (--geant4-stock); built in lumen-sim it gives the same
    steps and hits, bit for bit (refs/README.md)."""
    from lumen.compare import recipes

    r = recipes.recipe("sk-g4ref-examples", (REFERENCES,))
    assert (r["tool"], r["detector"], r["geometry"]) == ("g4ref", "sk", "original")
    assert set(r["flags"]) == {"--wcsim-hits", "--cherenkov", "--geant4-stock"}
    rows = json.loads((Path(REFERENCES).parent / r["events"]).read_text())["rows"]
    assert [(x["name"], x["particle"], x["mev"], x["vertex_m"], x["direction"], x["seed"]) for x in rows] == [
        ("sk_mu600", "mu-", 600.0, [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], 3111001),
        ("sk_e600", "e-", 600.0, [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], 3111002),
    ]


def test_no_reference_is_downloaded():
    """Every reference the checks and notebooks compare against is built by a recipe in lumen-sim
    (refs/README.md): the manifest lists no fixed product, so nothing is fetched."""
    assert json.loads(Path(REFERENCES).read_text())["products"] == {}


def test_every_detector_s_mc_gate_entry_names_its_keys_and_sources():
    """The MC gate (lumen's base ref against the working tree, nothing stored) covers every detector but the
    generic `hk` cylinder: each entry names the parameter keys it differentiates, and its photons come from the
    gradients entry of the same name."""
    import json

    m = json.loads(Path(REFERENCES).read_text())
    mc = {e["name"]: e for e in m["checks"]["mc"]}
    grads = {e["name"] for e in m["checks"]["gradients"]}
    assert set(mc) == set(DETECTORS) - {"hk"}
    for name, e in mc.items():
        assert set(e) == {"name", "detector", "keys"} and e["keys"] and name in grads, e
    assert not any(p.startswith("mc-gate-") for p in m["products"])  # nothing stored


def test_hk_od_s_gate_and_gradient_entries_trace_the_outer_detector():
    """hk_od's inner detector is hk_id's, which hk_id's entries test: hk_od's gradients entry (the MC gate's photons
    too) starts every photon in the OD water (sources/hkod.cfg: r 33.021-34.021 m and |z| < 33.497 m, or |z|
    33.497-35.497 m; about WCBarrel's centre, the tank's), and its MC gate entry differentiates the OD's Tyvek and WLS
    plates."""
    m = json.loads(Path(REFERENCES).read_text())["checks"]
    g = next(e for e in m["gradients"] if e["name"] == "hk_od")
    assert g["volume"] == "WCBarrel"
    for x, y, z in g["sources"]:
        r = np.hypot(x, y)
        assert (33.021 < r < 34.021 and abs(z) < 33.497) or (33.497 < abs(z) < 35.497 and r < 34.021), (x, y, z)
    keys = next(e for e in m["mc"] if e["name"] == "hk_od")["keys"]
    assert {"surfaces/WaterTyInwallCellSurface/REFLECTIVITY", "surfaces/WaterTyOutwallCellSurface/REFLECTIVITY",
            "materials/WLS_PVT/WLSABSLENGTH"} <= set(keys)  # fmt: skip


# the tubes of each detector's WCSim e2dc7a48 run (lumen-wc 0.2.0's products: their sensors), and the sha256 of the GDML
# each held: WCSim's export, which the shipped file is the repaired copy of
WCSIM_TUBES = {"hk": 19620, "iwcd": 6992}
WCSIM_EXPORT = {
    "sk": "1f58c50127110e168e6546d2bfbf993104b3dd9f09a9d0e1b335bbc048d7e169",
    "wcte": "ce6123ed68da113896981e55d6c864c330aaf98f8aee71a212c3d9fe595fc3da",
    "hk": "415ceeb76faed32cf0a58280a462055d985dbd6a97660eb11e4dd989defe16db",
    "hk_id": "e4f34c1a5ef8a616977a03cd463645ef0c320bca6dd84a991cf56559d72a4c8b",
    "hk_od": "9a2fab5e1bb23574ab80d7c288bfd51d08a55ca8e53bebafe3932bc01624e8e6",
    "iwcd": "857445e385e909282d8886afad0d038b2b4b8331ca2eed6564619ee5e1cad058",
}


@pytest.mark.parametrize("name", sorted(WCSIM_EXPORT))
def test_shipped_gdml_is_the_one_its_wcsim_reference_ran(name):
    """Super-K's, WCTE's, Hyper-K's and IWCD's GDML ship here (xz): decompressed, each has the sha256 and size
    gdml/SOURCES.json records; it is the repaired copy (lumen.gdml.repair) of WCSim's export, the GDML WCSim's own runs
    held, so lumen converts what WCSim ran."""
    import hashlib
    import lzma

    from lumen import inputs
    from lumen_wc import GDML_DIR

    gdml = DETECTORS[name].gdml
    src = inputs.shipped(GDML_DIR)[gdml.name[: -len(".xz")]]
    data = lzma.open(gdml).read()
    assert len(data) == src["bytes"] and hashlib.sha256(data).hexdigest() == src["sha256"]
    assert src["commit"] == "e2dc7a48b1f83c74a541123542606a90d7b67a6f" and src["url"].endswith(src["commit"])
    assert src["export_sha256"] == WCSIM_EXPORT[name]
    assert "GROUPVEL" in src["repair"] and src["bytes"] - src["export_bytes"] == 3  # 3 inf -> 1e30
    with inputs.gdml_file(gdml, GDML_DIR) as path:
        assert path.name == f"{name}.gdml" and inputs.sha256(path) == src["sha256"]


def test_a_changed_shipped_gdml_is_refused(tmp_path):
    import lzma

    from lumen import inputs
    from lumen_wc import GDML_DIR

    bad = tmp_path / "iwcd.gdml.xz"
    bad.write_bytes(lzma.compress(b"<gdml/>"))
    with pytest.raises(inputs.InputError, match="sha256"), inputs.gdml_file(bad, GDML_DIR):
        pass


@pytest.mark.slow  # Hyper-K: the largest conversion (IWCD, below, runs by default)
def test_hk_converts_from_its_shipped_gdml(tmp_path):
    """Hyper-K converts without a data directory and loads with the tubes of its WCSim reference."""
    import lumen

    det = lumen.load(lumen.convert("lumen_wc:hk", out=tmp_path / "hk.lumen", data=tmp_path / "unused"))
    want = WCSIM_TUBES["hk"]
    assert len(det.sensor_table().name) == want


def test_iwcd_converts_from_its_shipped_gdml(tmp_path):
    """IWCD (the smallest shipped GDML) converts without a data directory and loads with its WCSim tubes."""
    import lumen

    det = lumen.load(lumen.convert("lumen_wc:iwcd", out=tmp_path / "iwcd.lumen", data=tmp_path / "unused"))
    want = WCSIM_TUBES["iwcd"]
    assert len(det.sensor_table().name) == want


# WCSim e2dc7a48 macros/tuning_parameters_*.mac: WCODTyvekInwallReflectivity, WCODTyvekOutwallReflectivity
OD_TYVEK = {"tuning_parameters_iwcd.mac": (0.90, 0.90), "tuning_parameters_hkfd.mac": (0.95, 0.87)}


@pytest.mark.parametrize("recipe", ["wcsim-sk", "wcsim-wcte", "wcsim-hk", "wcsim-iwcd", "wcsim-hk-id", "wcsim-hk-od"])
def test_wcsim_runs_the_od_tyvek_its_gdml_was_exported_with(recipe):
    """A WCSim reference runs the detector its GDML holds: the tuning file its macro names gives the OD Tyvek the
    reflectivity the GDML's OD Tyvek surfaces peak at (the tuning files differ only there). A GDML without an OD reads
    no OD value."""
    r = json.loads(Path(REFERENCES).read_text())["recipes"][recipe]
    macro = (Path(REFERENCES).parent / "wcsim_run" / "macros" / f"{r['macro']}.mac").read_text()
    tuning = re.search(r"^# tuning: macros/(\S+)", macro, re.M)[1]
    with lzma.open(Path(REFERENCES).parent / "gdml" / f"{r['detector']}.gdml.xz", "rt") as f:
        gdml = f.read()
    if "WaterTyInwallCellSurface" not in gdml:
        assert "WaterTyOutwallCellSurface" not in gdml
        return
    peaks = []
    for wall in ("Inwall", "Outwall"):
        ref = re.search(rf'name="WaterTy{wall}CellSurface[^"]*".*?name="REFLECTIVITY" ref="([^"]+)"', gdml, re.S)[1]
        peaks.append(max(float(v) for v in re.search(rf'name="{ref}" values="([^"]+)"', gdml)[1].split()[1::2]))
    assert tuple(peaks) == OD_TYVEK[tuning], (recipe, tuning, peaks)


def test_the_events_checks_gate_on_g4ref_gun_events_of_muons_and_electrons():
    """Super-K's and WCTE's events checks read Geant4 events of a table run on the export (g4ref, Cherenkov light,
    WCSim's hit), which gate; each table holds 100 mu- and 100 e- (Super-K 600 MeV, WCTE 300 MeV), each row a gun
    event."""
    from lumen.compare import event, recipes, references

    m = (REFERENCES,)
    entries = {e["name"]: e for e in json.loads(Path(REFERENCES).read_text())["checks"]["events"]}
    assert set(entries) == {"sk_events", "wcte_events"}
    mev = {"sk": 600.0, "wcte": 300.0}
    for n, e in entries.items():
        assert references.gated("events", references.spec("events", n, m), m), n
        assert e["lights"] == ["cherenkov"] and set(e["lights"]) <= set(event.LIGHTS) and e["samples"] > 0, n
        r = recipes.recipe(e["reference"], m)
        assert r["tool"] == "g4ref" and r["detector"] == e["detector"] and r["geometry"] == "export"
        assert "sources" not in r and {"--cherenkov", "--wcsim-hits"} <= set(r["flags"]), n
        rows = json.loads((Path(REFERENCES).parent / r["events"]).read_text())["rows"]
        kinds = {}
        for row in rows:
            kinds[(row["particle"], row["mev"])] = kinds.get((row["particle"], row["mev"]), 0) + 1
            assert set(row) == {"name", "particle", "mev", "vertex_m", "direction", "seed"}
            assert abs(np.linalg.norm(row["direction"]) - 1) < 1e-6
        d = e["detector"]
        assert kinds == {("mu-", mev[d]): 100, ("e-", mev[d]): 100} and len({row["name"] for row in rows}) == 200
