# lumen-wc

[lumen](https://github.com/OmarAlterkait/lumen) for water Cherenkov detectors: Super-Kamiokande, WCTE, ANNIE,
Hyper-K and IWCD, as WCSim builds them. It holds each detector's recipe and GDML, WCSim's PMT values (each with its
source) and the comparisons with Geant4 and WCSim.

## Install

Linux, Python 3.10 to 3.13 and, for full speed, an NVIDIA GPU with a CUDA 12 driver. In a fresh environment:

```bash
python -m venv lumen-env && source lumen-env/bin/activate
pip install "lumen[cuda] @ git+https://github.com/OmarAlterkait/lumen.git@v0.2.4" \
    "lumen-wc[notebooks] @ git+https://github.com/OmarAlterkait/lumen-wc.git@v0.2.4"   # no GPU: the second package only
export LUMEN_CACHE=/path/with/space/lumen-cache   # converted detectors, compiled kernels, references: kept between runs
mkdir -p $LUMEN_CACHE
```

This installs lumen 0.2.4 with it. If pip or JAX complains, see lumen's
[install page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/install.md#when-it-fails).

### Or in a container

Instead of pip, lumen's container image holds everything lumen and lumen-wc need to run: Python, JAX with CUDA 12,
tallymap and Jupyter. The code is not inside it: it comes from your clones, so one image serves any commit and your
edits take effect. The images are public on the GitHub Container Registry (no login), one per release, built by lumen's
`images` workflow from its `tools/images/`:

| Image | Holds | For | Size |
|---|---|---|---|
| `ghcr.io/omaralterkait/lumen:0.2.4` | Python 3.10, JAX 0.6.2 with CUDA 12, tallymap v0.9.3, Jupyter | simulating, fitting, the notebooks | 3.6 GB |
| `ghcr.io/omaralterkait/lumen-sim:0.2.4` | the above, plus Geant4 10.7.4, ROOT 6.26 and WCSim | building Geant4 and WCSim references | 4.9 GB |

```bash
apptainer pull docker://ghcr.io/omaralterkait/lumen:0.2.4          # writes lumen_0.2.4.sif (or: docker pull ...)
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen.git
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-wc.git
export LUMEN_CACHE=/path/with/space/lumen-cache && mkdir -p $LUMEN_CACHE
apptainer exec --nv -B $LUMEN_CACHE lumen_0.2.4.sif env PYTHONPATH=$PWD/lumen/src:$PWD/lumen-wc/src \
    python -c "import lumen, lumen_wc, jax; print(lumen.__version__, jax.devices())"      # --nv: use the GPU
```

Every command on this page runs the same way, prefixed with `apptainer exec --nv -B $LUMEN_CACHE lumen_0.2.4.sif env
PYTHONPATH=...`. Run it from the directory that holds the clones: apptainer sees only your home, the current directory
and `/tmp`; bind (`-B`) every other directory a run reads or writes. [The images
page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/images.md) covers Docker, the notebooks and pinning
an image by digest.

## Quick start: a muon in Super-K, against Geant4

Geant4 tracked a 600 MeV muon through Super-K and saved its charged steps and the photon hits it recorded (a 1.3 MB
file from this repository's release, fetched and checked on first use). lumen makes Cherenkov light from the same
steps and compares its expected hits with Geant4's, PMT by PMT:

```python
from pathlib import Path

import lumen
import lumen_wc
from lumen.compare import event, references

path = Path("sk.lumen")                                              # the detector file, converted once
det = lumen.load(path if path.exists() else lumen.convert("lumen_wc:sk", out=path))
files = references.product("g4ref-events-wc-933e631d", extra=[lumen_wc.REFERENCES])  # the Geant4 events
muon = event.read(files / "sk_mu600.npz")

light = event.simulate(det, muon, samples=2**18, seed=0)           # the Cherenkov light of every step
pe = lumen.readout.pe(light, det.params())
print(f"{float(pe.sum()):.0f} photoelectrons on {pe.shape[0]} PMTs")

res = event.compare(det, muon, samples=2**18, seed=0)               # lumen's expected hits against Geant4's
s = res["summary"]
print(f"lumen / Geant4 = {s['ratio']:.4f} ± {s['err']:.4f}; chi2/ndf {s['chi2'] / s['ndf']:.2f} over {s['ndf']} PMTs")
```

`samples` is how many Monte Carlo photons stand for the light (more samples, smaller errors); the physics comes from
the steps. The ratio comes out 1.0117 ± 0.0050 for this one muon, within about 1 % of Geant4; the
[validation report](docs/validation-report.md) compares many sources and gates on them. Notebooks 00 and 02 go through each step with plots.

## Any detector, against a Geant4 reference: WCTE

A comparison reads a Geant4 reference that you generate first, on CPUs, in lumen's `lumen-sim` image (Geant4 10.7.4,
g4ref and WCSim, [images](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/images.md)), then runs on a
GPU. A tenth of WCTE's (14 of its 140 chunks) took 52 s on 32 CPU cores:

```bash
python -c 'import lumen; lumen.convert("lumen_wc:wcte", out="wcte.lumen", overwrite=True)'
apptainer pull docker://ghcr.io/omaralterkait/lumen-sim:0.2.4      # 4.9 GB, once
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen.git
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-wc.git
apptainer exec -B $LUMEN_CACHE lumen-sim_0.2.4.sif env PYTHONPATH=lumen/src:lumen-wc/src \
    python -m lumen.compare reference build wcte-g4ref-export --package lumen_wc --chunks 0-13 --jobs $(nproc)
python -m lumen.compare charge wcte_g4 --package lumen_wc --detector-file wcte.lumen --photons-factor 0.1   # a GPU
```

The check prints how many of its rows pass (`charge wcte_g4: 31/31 pass`) and writes the rows (the total light ratio, per-sensor
agreement, timing, each with its pass, fail or reported) to `validation/charge_wcte_g4.json`;
`python -m lumen.compare report validation` makes them a Markdown table. The reference goes into `$LUMEN_CACHE/data` (`LUMEN_DATA`), where
the check finds it. `python -m lumen.compare list --package lumen_wc` lists every check (`wcte` compares with WCSim:
build `wcsim-wcte` too); [the CLI page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/reference/cli.md)
lists every command.

## References

The Geant4 and WCSim references the tests and the validation report compare against are generated by the recipes in
`src/lumen_wc/references.json`, in lumen-sim ([refs/README.md](refs/README.md) says how). Nothing is downloaded.

## Notebooks

Five notebooks in `notebooks/` of the repository (clone it as above), Super-K as the running example.
`LUMEN_NOTEBOOKS` names where they put the converted detector (default `./lumen-notebooks`).

| Notebook | What it shows | Minutes: 48 CPU cores | RTX 2080 Ti | A100 | H200 |
|---|---|---|---|---|---|
| [`00_quickstart`](notebooks/00_quickstart.ipynb) | a muon and an electron from Geant4 steps: charge and time per PMT, event displays | 2 | 2.8 | 1.9 | 1.0 |
| [`01_convert`](notebooks/01_convert.ipynb) | the GDML and the recipe to a detector file; the geometry and overlap checks | 0.5 | 0.6 | 0.4 | 0.2 |
| [`02_compare_geant4`](notebooks/02_compare_geant4.ipynb) | a muon and an electron generated in Geant4, through lumen; the charge checks of Super-K and WCTE against Geant4 and WCSim | not measured | 4.6 | 2.0 | not measured |
| [`03_gradients`](notebooks/03_gradients.ipynb) | derivatives of a run against finite differences; the Cramér-Rao bound; a loss landscape | 45 | 18 | 8.9 | 6.5 |
| [`04_calibrate`](notebooks/04_calibrate.ipynb) | three optical parameters fitted; their uncertainty, a profile scan, coverage over toys | GPU only | 37 | 18 | 14 |

The GPU columns are measured with lumen 0.2.4, the notebooks in order from empty caches (compilation included);
the CPU column was not measured again for this release.

Notebook 02 compares with Geant4 and WCSim runs it generates. Run in lumen-sim, it builds them itself: rows 0 and 100
of the Super-K events table (a muon and an electron) and a tenth of Super-K's and WCTE's charge references
(`sk-g4ref-export wcsim-sk --chunks 0-9`, `wcte-g4ref-export wcsim-wcte --chunks 0-13`); the whole notebook took 5.5
minutes there on an A100 with 28 CPU cores, from empty references. Anywhere else its cells print the commands to run in
lumen-sim. Its row in the table is measured with the references built, in the lumen image, the conversion
excluded (on the A100 with the compilation caches of an earlier run).

## More

- [The detectors](docs/detectors.md): every recipe, its GDML and its PMT values; [Hyper-K and IWCD](docs/hyperk.md).
- [The validation report](docs/validation-report.md): every comparison with Geant4 and WCSim.
- [How each reference is made](refs/README.md), and the WCSim patches the GDMLs were exported with.
- lumen's [documentation](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/index.md): the API, errors,
  parameters, the container images.
- Working on this repository: [AGENTS.md](AGENTS.md).
