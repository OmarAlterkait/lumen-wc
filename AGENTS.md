# AGENTS.md: lumen-wc for a coding agent

lumen-wc is the water Cherenkov package of [lumen](https://github.com/OmarAlterkait/lumen) (a differentiable
optical-photon simulation in JAX): the recipes, GDMLs, PMT value sets and reference manifest of the WCSim detectors
(Super-K, WCTE, ANNIE, Hyper-K, IWCD). It has no simulation code of its own: lumen converts and simulates. Users start
at `README.md`.

## Layout

| Path | What |
|---|---|
| `src/lumen_wc/__init__.py` | `DETECTORS` (name: recipe, GDML, inputs), `REFERENCES`, `prepare` |
| `src/lumen_wc/wcsim.py` | the recipes (`lumen.convert("lumen_wc:NAME")`) and the readout-gate rule |
| `src/lumen_wc/gdml/` | each detector's GDML (xz) with its source, sha256 and rebuild (`gdml/SOURCES.json`) |
| `src/lumen_wc/sensor_values/` | the PMT value sets, `lumen_wc:<set>`, written by `tools/transcribe.py` |
| `src/lumen_wc/references.json`, `sources/` | the reference manifest of the checks (`python -m lumen.compare ... --package lumen_wc`) and their source configs |
| `src/lumen_wc/wcsim_run/`, `wcsim_tool.py` | WCSim's macros and reader, for the `wcsim-*` references built in lumen-sim |
| `refs/` | how every reference and GDML is made; the WCSim patches |
| `tools/` | `transcribe.py` (the value sets from WCSim's source), `cpp_source.py` (its C++ reader) |
| `notebooks/` | the five user notebooks |
| `tests/` | recipes, value sets, references, docs, notebooks |
| `docs/` | detectors, Hyper-K, the validation report (generated) |

## Set up and test

```bash
git clone https://github.com/OmarAlterkait/lumen.git ../lumen          # lumen's tools (CI, hooks) and, editable, its code
pip install -e "../lumen[cuda,dev,plot]" pytest jupyter nbclient nbformat ipykernel   # no GPU: drop cuda
pip install --no-deps -e .
pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type pre-push
JAX_PLATFORMS=cpu pytest -m "not slow" -q            # as GitHub runs it; the notebooks skip themselves without a GPU
pytest tests/test_notebooks.py                       # on a GPU: the five notebooks end to end
../lumen/tools/ci/local.sh                           # GitHub's CI on HEAD, a fresh clone and venv per cell (needs uv)
```

`--no-deps` keeps your editable lumen: this package pins lumen's release tag, which pip would install over it
(lumen's `docs/dev/README.md`). To test against the pinned release instead: `pip install -e ".[notebooks,test]"`.

## Rules

- **No site paths, accounts or private data in the repository** (lumen's style rules 9 and 13). The privacy guard
  (lumen's `tools/hooks/privacy_guard.py`, run when `LUMEN_PRIVATE_PATTERNS` names the maintainer's patterns file)
  checks staged content, commit messages and pushes.
- **Hooks pass before a commit**: `pre-commit run --all-files` (ruff format, ruff check, the privacy guard).
- **lumen's `tools/ci/local.sh` passes on the exact commit before it is pushed**, run from this checkout:
  `../lumen/tools/ci/local.sh`.
- **Results are bitwise.** A change to a recipe, a value set or an input that is meant to keep outputs identical must
  keep them bit for bit: the MC gate, `python -m lumen.compare gate --package lumen_wc` (run by lumen's `tools/ci/gpu.sh
  ../lumen-wc` on a GPU), compares this tree and lumen's with the last release of both (each side runs
  from its own trees: a release that follows a lumen API change is gated too) on the same GPU; it needs the release
  tags in both clones (`git fetch --tags`). A change meant to move results fails
  it by design; it is validated by the charge and gradient checks and the validation report regenerated
  (`docs/validation-report.md`, lumen's `tools/validation/reports.sh`).
- Every number in a value set or input cites its source (`provenance`); the tests check it. Value sets are written by
  `tools/transcribe.py`, never by hand.
- lumen is pinned at its release tag (`pyproject.toml`); a lumen API change is followed here in the same release.
- Style: lumen's `docs/dev/style.md`.
