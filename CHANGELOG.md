# Changelog

Changes a user of lumen-wc can see, newest first. Each entry says what changed, what an old call or file does now,
and what to do. Every change marked **Breaking** removes public API or needs a new lumen; they are why this release
may be numbered 0.3.0 rather than 0.2.5.

## Unreleased

### Removed

- **Breaking: nothing is downloaded.** The manifest (`src/lumen_wc/references.json`) lists no product:
  - `g4ref-events-wc-933e631d` (Super-K's muon and electron from Geant4, fetched from a release) is gone.
    `references.product("g4ref-events-wc-933e631d", ...)` now raises; build `sk-g4ref-examples` instead (below), which
    gives the same events;
  - `wcsim-annie-e88314b` (ANNIE's WCSim hits, fetched) is gone.
- **Breaking: the `charge annie` check is removed** (ANNIE against ANNIE's WCSim, a reported cross-check).
  `python -m lumen.compare charge annie --package lumen_wc` now fails with "no charge check named annie". ANNIE's
  WCSim runs on Geant4 10.1.3, which lumen-sim does not hold, so the reference could no longer be built. ANNIE stays
  validated by `charge annie_g4` (gated) and its gradients check. The validation report loses that check's 19 rows,
  2 of them gated.

### Changed

- **Breaking: needs the lumen release that removes downloads.** The package's inputs are `inputs.package(GDML_DIR)`
  (lumen's new signature); lumen 0.2.4 refuses that call, and the new lumen refuses lumen-wc 0.2.4's manifest.
  Install the two releases together.
- **Notebook 00 and the README's quick start run without Geant4.** By default they simulate an approximation in the
  lumen image: a straight muon track (one Cherenkov segment) and a calibration flash. Set `GEANT4_EVENTS = True` at
  the top of notebook 00 to use Geant4's events instead; the README's "The same muon from Geant4" does the same. Both
  need the events built once in lumen-sim (`python -m lumen.compare reference build sk-g4ref-examples --package
  lumen_wc`); without them notebook 00 prints that command and stops.
- **Notebook 02 builds its Geant4 and WCSim references in lumen-sim**, from the recipes (rows 0 and 100 of
  `sk-g4ref-events-export`, a tenth of the Super-K and WCTE charge references). Elsewhere it prints the build
  commands and skips those sections.

### Added

- **Recipe `sk-g4ref-examples`:** the two events lumen-wc 0.2.0 downloaded (a mu- and an e- of 600 MeV at Super-K's
  centre), rebuilt in lumen-sim on the original GDML with Geant4's own Cherenkov count (g4ref `--geant4-stock`). Every
  step and hit is identical to the old files. Notebook 00's switch and the README's Geant4 block read it; it gates
  nothing (the `sk_events` check and notebook 02 use the full `sk-g4ref-events-export`).
