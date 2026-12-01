"""WCSim as a reference tool: the recipes whose ``tool`` is "wcsim" (``lumen.compare.recipes``), run in lumen-sim.

    python -m lumen.compare reference build wcsim-sk --package lumen_wc

The lumen-sim image holds WCSim (its commit and patches in its tool chain, ``/opt/lumen-sim/toolchain.json``), built
against the image's Geant4 10.7.4 and ROOT. A recipe names its ``macro`` (``wcsim_run/macros/<macro>.mac``: the
detector's geometry, its tuning file on the ``# tuning:`` line, its dark-noise elements set to 0) and its sources.
Chunk k of N runs, per source s, the events k, k + N, ... (``EVENT`` isotropic monochromatic photons each, at t = 0)
with the seed ``seed + 1000 s + k``; the response is off (no QE, no collection efficiency, no digitiser trigger), so a
hit is a photon absorbed at WCSim's photocathode boundary (true hits of trigger 0). ``dump_hits.C`` reads WCSim's ROOT
file; every PMT collection keeps its own tube ids (set 0 the ID, 1 a hybrid's mPMTs, 2 the OD): sensor ids are
consecutive over the sets, the path ``<set>:tube<i>``, the lv column the set's name, which the charge check groups by.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

import numpy as np

from lumen._env import tool_environment
from lumen.compare.recipes import EVENT

HERE = Path(__file__).parent / "wcsim_run"
uses = ("geant4", "compiler", "root", "wcsim")  # the parts of lumen-sim's tool chain a WCSim run depends on
SETS = ("wcsim_id", "wcsim_mpmt", "wcsim_od")
RESPONSE = """/WCSim/PMTQEMethod DoNotApplyQE
/WCSim/PMTCollEff off
/DAQ/Digitizer SKI
/DAQ/Trigger NoTrigger
"""


def _sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity(r) -> dict:
    """Return what makes this tool's runs, beside the image's tool chain: the macro, the reader, this module."""
    return {f"{r['macro']}.mac": _sha(HERE / "macros" / f"{r['macro']}.mac"), "dump_hits.C": _sha(HERE / "dump_hits.C"),
            "wcsim_tool.py": _sha(__file__)}  # fmt: skip


def _wcsim() -> Path:
    return Path(os.environ.get("WCSIM_BUILD_DIR", "/opt/wcsim"))


def run_chunk(r, inputs, k, n, out) -> None:
    """Run chunk ``k`` of ``n`` of recipe ``r`` into ``out`` (chunk<k>_hits.npy, _sensors.csv, _summary.txt)."""
    wcsim = _wcsim()
    run = out / "run"
    run.mkdir()
    for p in wcsim.iterdir():  # WCSim reads macros/ and data/ relative to its working directory
        (run / p.name).symlink_to(p)
    macro = (HERE / "macros" / f"{r['macro']}.mac").read_text()
    tune = re.search(r"^# tuning: (\S+)", macro, re.M)
    cfg = np.loadtxt(inputs["sources.cfg"], comments="#", ndmin=2)
    launched, rows, tubes = {}, [], None
    for s, (x, y, z, nph, e) in enumerate(cfg):
        nev = len(range(k, int(np.ceil(nph / EVENT)), n))
        launched[s] = nev * EVENT
        if not nev:
            continue
        root = out / f"s{s}.root"
        (out / f"s{s}.mac").write_text(macro + RESPONSE + f"""/WCSim/random/seed {r["seed"] + 1000 * s + k}
/mygen/generator gps
/gps/particle opticalphoton
/gps/energy {e} eV
/gps/pos/type Point
/gps/pos/centre {x} {y} {z} mm
/gps/ang/type iso
/gps/time 0 ns
/gps/number {EVENT}
/WCSimIO/WriteDefaultRootFile true
/WCSimIO/WriteFlatRootFile false
/WCSimIO/RootFile {root}
/run/beamOn {nev}
""")  # fmt: skip
        with open(out / f"s{s}.log", "w") as log:
            subprocess.run([str(wcsim / "bin" / "WCSim"), str(out / f"s{s}.mac"), *([tune.group(1)] if tune else [])],
                           cwd=run, stdout=log, stderr=subprocess.STDOUT, check=True)  # fmt: skip
        stem = out / f"s{s}"
        # the dictionary's headers are found on ROOT_INCLUDE_PATH, before the library loads
        env = tool_environment(ROOT_INCLUDE_PATH=str(wcsim / "include" / "WCSim"))
        with open(out / f"s{s}_dump.log", "w") as log:
            dump = f'{HERE / "dump_hits.C"}("{root}", "{stem}")'
            subprocess.run(["root.exe", "-l", "-b", "-q", "-e", 'gSystem->Load("libWCSimRoot")', dump], cwd=out,
                           stdout=log, stderr=subprocess.STDOUT, env=env, check=True)  # fmt: skip
        root.unlink()
        h = np.loadtxt(f"{stem}_hits.csv", delimiter=",", skiprows=1, ndmin=2)  # set, evt, tube, t
        if len(h):
            rows.append(np.c_[np.full(len(h), s), h])
        t = np.loadtxt(f"{stem}_tubes.csv", delimiter=",", skiprows=1, ndmin=2)
        if tubes is not None and not np.array_equal(t, tubes):
            raise RuntimeError(f"{stem}_tubes.csv: a tube table differing from the chunk's first")
        tubes = t
    _write(out, k, cfg, rows, tubes, launched)


def _write(out, k, cfg, rows, tubes, launched) -> None:
    """Write the chunk in the common form (g4ref's): hits, the sensor table, the photons launched per source."""
    if tubes is None:  # no source has an event in this chunk
        tubes = np.zeros((0, 10))
    offset = {}
    for st in range(len(SETS)):
        sel = tubes[:, 0] == st
        if sel.any():
            if not np.array_equal(np.sort(tubes[sel, 1]), np.arange(1, sel.sum() + 1)):
                raise RuntimeError(f"set {st}: tube numbers are not 1..{sel.sum()}")
            offset[st] = sum(int((tubes[:, 0] == q).sum()) for q in range(st))
    a = np.concatenate(rows) if rows else np.zeros((0, 5))  # src, set, evt, tube, t
    off = np.array([offset.get(st, -1) for st in range(len(SETS))])
    if len(a) and np.any(off[a[:, 1].astype(int)] < 0):
        raise RuntimeError("a hit in a set without a tube table")
    hits = np.zeros(len(a), np.dtype([("src", "<i4"), ("evt", "<i4"), ("sensor", "<i4"), ("t", "<f4"), ("E", "<f4")]))
    hits["src"], hits["evt"], hits["t"] = a[:, 0], a[:, 2], a[:, 4]
    hits["sensor"] = off[a[:, 1].astype(int)] + a[:, 3].astype(int) - 1
    hits["E"] = cfg[hits["src"], 4]
    with open(out / f"chunk{k}_sensors.csv", "w") as f:
        f.write("sensor,path,lv,cx_mm,cy_mm,cz_mm\n")
        for st, tb, x, y, z, *_ in sorted(tubes.tolist(), key=lambda r: (r[0], r[1])):
            f.write(f"{offset[int(st)] + int(tb) - 1},{SETS[int(st)]}:tube{int(tb) - 1},{SETS[int(st)]},"
                    f"{x * 10:.4f},{y * 10:.4f},{z * 10:.4f}\n")  # fmt: skip
    with open(out / f"chunk{k}_summary.txt", "w") as f:
        for s, nl in sorted(launched.items()):
            f.write(f"source {s} launched {nl}\n")
    np.save(out / f"chunk{k}_hits.npy", hits)
