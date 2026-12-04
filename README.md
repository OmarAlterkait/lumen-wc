# lumen-wc

lumen for water Cherenkov detectors (WCSim: Super-K, WCTE, ANNIE, Hyper-K, IWCD).

Owns: WCSim recipes (sensor groups, detector volume, inputs), WCSim PMT sensor data with provenance, repaired GDMLs with provenance, reference numbers and the comparisons with WCSim and Geant4, built on lumen.compare.

## Install

lumen-wc needs Linux and Python 3.10 to 3.13 (`python3 --version`; where the system's is older, `uv python install
3.12` or a conda environment gives one). In a fresh virtual environment:

```bash
# without a GPU
pip install "lumen-wc[notebooks] @ git+https://github.com/OmarAlterkait/lumen-wc.git@v0.2.4"
# with an NVIDIA GPU (CUDA 12 driver): lumen's cuda extra too, in the same call
pip install "lumen[cuda] @ git+https://github.com/OmarAlterkait/lumen.git@v0.2.4" \
    "lumen-wc[notebooks] @ git+https://github.com/OmarAlterkait/lumen-wc.git@v0.2.4"
# the notebooks, the tests and refs/ are in the repository, not the package: clone the same release
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-wc.git
export LUMEN_CACHE=/path/with/space/lumen-cache   # converted detectors, compiled kernels, references: kept between jobs
```

This installs lumen 0.2.4 from its repository (lumen is not on PyPI; `pip install lumen` installs an unrelated
package). lumen's cache defaults to the system's temporary directory, which on a cluster is often emptied after each
job; pip's own cache goes to HOME (about 3 GB with `[cuda]`: set `PIP_CACHE_DIR`). The tests need the `test` extra
too: `lumen-wc[notebooks,test]`. [Installing lumen](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/install.md)
covers the GPU and every cache. The detectors' inputs ship in this package, each with its source, sha256 and the command that rebuilds
it (`src/lumen_wc/gdml/SOURCES.json`). The Geant4 and WCSim references the checks compare against are built by you,
from this package's recipes, in lumen's lumen-sim image (`python -m lumen.compare reference build NAME --package
lumen_wc`; lumen's [references how-to](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/references.md)),
into `LUMEN_DATA`, or `data` under lumen's cache root (`LUMEN_CACHE`) when it is unset. Fetched on first use from this
repository's release assets and checked by sha256: the notebooks' two Geant4 events (1.3 MB) and ANNIE's WCSim
reference (5.3 MB, the one reference no recipe in lumen-sim rebuilds: `refs/README.md`); `LUMEN_ASSETS` names a mirror
of them (a base URL, `file://` too).

### With the container

lumen's image holds everything lumen needs (JAX, tallymap, a compiler, jupyter) but not lumen: the two clones are the
code ([images.md](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/images.md)).

```bash
apptainer pull docker://ghcr.io/omaralterkait/lumen:0.2.4          # writes lumen_0.2.4.sif (3.6 GB)
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen.git
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-wc.git
apptainer exec --nv lumen_0.2.4.sif env PYTHONPATH=$PWD/lumen/src:$PWD/lumen-wc/src LUMEN_CACHE=$LUMEN_CACHE \
    jupyter nbconvert --to notebook --execute --output-dir out lumen-wc/notebooks/00_quickstart.ipynb
```

## Start here

Five notebooks in `notebooks/` of the clone, with Super-K as the running example. They need the `notebooks` extra (above).
00 to 03 also run on a CPU: on 48 cores (AMD EPYC 7713) with empty caches, 00 took 2 minutes, 01 half a minute, 02 2
minutes and 03 45 minutes; 04, a fit with 20 toys, is for a GPU (26 minutes on an A100; not timed on a CPU). On an A100-40GB
with empty caches the five take about 38 minutes, most of it 03 (8
minutes) and 04 (26 minutes). Section 2 of notebook 02 compares against Geant4 and WCSim references you build in the
lumen-sim image, on CPUs; until they are built its cells print the commands (`sk-g4ref-export wcsim-sk --chunks 0-9`
and `wcte-g4ref-export wcsim-wcte --chunks 0-13`, a tenth of each: 4 minutes on 28 cores, then notebook 02 takes 3.5 minutes). `LUMEN_NOTEBOOKS` names where the notebooks put the converted detector (default `./lumen-notebooks`).

| Notebook | What it shows |
|---|---|
| [`00_quickstart`](notebooks/00_quickstart.ipynb) | a muon and an electron from Geant4 steps, simulated: charge and time per sensor, event displays |
| [`01_convert`](notebooks/01_convert.ipynb) | the GDML and the recipe to a detector file; the geometry and overlap checks; what the file holds |
| [`02_compare_geant4`](notebooks/02_compare_geant4.ipynb) | the same steps through lumen and Geant4 and WCSim; the family's charge check |
| [`03_gradients`](notebooks/03_gradients.ipynb) | what a derivative of a run is; forward mode against finite differences; the Cramér-Rao bound; a 2D loss landscape |
| [`04_calibrate`](notebooks/04_calibrate.ipynb) | three optical parameters fitted by gradient steps and by Fisher scoring; their uncertainty, a profile scan, coverage over toys |

With the `test` extra, `pytest tests/test_notebooks.py` runs them all end to end (skipped without a GPU).

| Path | What |
|---|---|
| `src/lumen_wc/wcsim.py` | the recipes; `lumen_wc.DETECTORS` names each one's GDML, `lumen.convert("lumen_wc:NAME", out=...)` converts it |
| `src/lumen_wc/gdml/`, `inputs.py` | every detector's GDML (Super-K, WCTE, ANNIE, Hyper-K, IWCD), the repaired copy of WCSim's export, xz with its source, sha256 and rebuild (`SOURCES.json`; `docs/hyperk.md`), decompressed and checked at conversion (`lumen_wc.prepare`: lumen's one input pipeline, `lumen.inputs.package`) |
| `src/lumen_wc/sensor_values/` | the PMT value sets, `lumen_wc:<set>` (written by `tools/transcribe.py`) |
| `src/lumen_wc/references.json` | the reference manifest of the comparisons (`python -m lumen.compare charge|geometry|gradients NAME --package lumen_wc`) |
| `docs/detectors.md`, `docs/hyperk.md`, `docs/validation-report.md` | the detectors; Hyper-K and IWCD; the comparisons' report |
| `refs/` | how every reference is made (`README.md`: the recipes, built with `python -m lumen.compare reference build` in lumen-sim) and the WCSim patches the shipped GDMLs were exported with |
| `notebooks/` | the user notebooks (Start here, above) |
| `tests/` | the recipes', value sets' and references' tests (`pytest`) |

What runs where: `pytest` here needs no GPU except the notebooks. The MC gate (`python -m lumen.compare gate --package
lumen_wc [NAME ...] [--base REF]`: lumen's latest release tag, or REF, installed with its own pinned dependencies in an
isolated environment, and the working tree of the lumen git clone it runs from (`pip install -e`, or `PYTHONPATH` at its
`src`), each converting the detectors with the recipes and running the same photons and seeds on the same GPU, compared
bit for bit; a change meant to alter outputs fails it by design and is validated by the charge and gradient checks), the
gradient gates on 64 seeds and the comparisons with WCSim and Geant4 need a GPU; they run on a GPU host before a
release, not on GitHub.