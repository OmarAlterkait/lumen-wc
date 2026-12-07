# The WCSim detectors

lumen-wc holds the recipes (`lumen_wc.wcsim`) and PMT value sets of seven WCSim detectors. Convert one once from its
GDML and load its file:

```python
import os
from pathlib import Path

import lumen

out = Path(os.environ.get("LUMEN_EXAMPLES_OUT", "lumen-examples"))
path = lumen.convert("lumen_wc:iwcd", out=out / "iwcd.lumen", overwrite=True)   # once
det = lumen.load(path)
print(len(det.params()), "parameters;", len(det.sensor_table().name), "sensors")
```

| Name | Detector | Sensors | PMT values (sensor model `lumen:sensor`) |
|---|---|---|---|
| `sk` | Super-Kamiokande (WCSim's geometry) | 20-inch PMTs | `lumen_wc:sk_r3600` |
| `wcte` | the Water Cherenkov Test Experiment (WCSim) | 3-inch PMTs | `lumen_wc:wcte_r14374` |
| `hk` | Hyper-K's generic far-detector cylinder ([hyperk.md](hyperk.md)) (WCSim's `HyperK`, 20 % coverage) | 20-inch Box&Line PMTs | `lumen_wc:wcsim_bl20_hqe` |
| `hk_id` | Hyper-K's far-detector inner detector as built (WCSim's `HyperK_HybridmPMT_IDonly_Realistic`) | 20-inch Box&Line PMTs and mPMTs of 3-inch PMTs, one group per WCSim collection (the id map's column `collection`): `bl` (19,746), `mpmt` (15,504) | `lumen_wc:wcsim_bl20_hqe`, `lumen_wc:wcsim_r14374` |
| `hk_od` | Hyper-K's far detector with its outer detector (WCSim's `HyperK_HybridmPMT_WithOD_Realistic`) | as `hk_id`, and the outer detector's 3-inch PMTs with their wavelength-shifting plates, group `od` (3,568) | as `hk_id`, and `lumen_wc:wcsim_r14374_fdod` |
| `iwcd` | the Intermediate Water Cherenkov Detector (WCSim's `IWCD_mPMT`) | mPMTs of 3-inch PMTs | `lumen_wc:wcsim_r12199_02` |
| `annie` | ANNIE (ANNIE's WCSim) | its PMT types (LAPPDs are not sensors: below) | one group per tank tube type, each with its own value set (`lumen_wc:wcsim_annie_R7081`, `_D784KFLB`, `_R5912HQE`, `_R7081HQE`) |

Every detector has hits on each modelled group (its value sets have the electronics). Hits and waveforms read the light
inside each group's readout gate (ns after emission), computed at conversion by one rule (`lumen_wc.wcsim.readout_gate`):
WCSim's 950 ns after its trigger, plus the light's crossing of the detector volume (its longest chord at 4.6 ns/m),
rounded up to 50 ns. That gives SK 0 to 1200 ns (WCSim's water volume, 35.8 x 36.2 m), WCTE and ANNIE 0 to 1000 ns,
IWCD 0 to 1050 ns, `hk` 0 to 1400 ns, `hk_id` and `hk_od` 0 to 1450 ns. `lumen.simulate(..., gate=(start, end))`
overrides it for a run.

ANNIE's sensor set reads its PMTs only. LAPPDs need a sensor model of their own, which lumen does not have, so light
that enters an LAPPD is never detected, and the derivative with respect to the LAPPD glass's TRANSMITTANCE
(`surfaces/GlassCathodeSurface/TRANSMITTANCE`) is exactly 0: more transmission only sends light where nothing counts
it. The gradient check reports this parameter as "zero"; this is correct for this sensor set, not a bug.

ANNIE's front end records each photoelectron as its own hit (`frontend/window_ns` 0, WCSim's `DoPhotonIntegration`
false), so its readout handles many more hits than the other detectors': for a flash of 1e7 photons, about a million.
Sampling an event and the derivative of `hits_nll` over its four groups took 600 s on an RTX 2080 Ti and 37 min on
32 CPU cores, against 1.5 to 4 min for the other detectors.

## Where the GDML comes from

Every detector's GDML ships in the package, so a conversion reads nothing else: the repaired copies (`python -m
lumen.gdml.repair`: WCSim's exports write non-finite GROUPVEL values, ANNIE's denormal RINDEX values, which Geant4
refuses) of WCSim e2dc7a4's own exports (ANNIE's: ANNIE's WCSim e88314b), xz-compressed (`src/lumen_wc/gdml/`).
`gdml/SOURCES.json` gives each file's source repository, commit and path, its sha256 (checked when it is converted) and
how to rebuild it (`refs/README.md`, "The shipped GDMLs"); see [hyperk.md](hyperk.md).

What each recipe decides, and why, is in the module docstring of `lumen_wc.wcsim`. The value sets are written by
`tools/transcribe.py` from WCSim's sources (WCSim e2dc7a4, ANNIE's WCSim e88314b). Every number is parsed from its source and cites its file and line (`provenance.fields`); a number lumen needs that
no source gives (fit ranges, the charge lattice's range, an efficiency or gain of 1) is a stated choice with its
reason (`provenance.choices`), and the tests check that every field is one or the other. The validation report is
regenerated after a change to the value sets or the recipes.

The timing of `sk_r3600`, `wcsim_r12199_02`, `wcsim_bl20_hqe` and ANNIE's four sets is not verified against
measurements: their per-photoelectron time spread is WCSim's smear of a digit at 1 pe, applied per photoelectron. Each
says so in its note (`provenance["warning"]`, read with `lumen.sensors.load_model("lumen_wc:sk_r3600").provenance`; a
transcribed set's note is not warned at load).

## Validation summary

Every gated row of the checks (charge, Geant4 events, geometry and gradients; references built in lumen-sim 0.2.4)
passes, 306 of 306: the numbers are in [validation-report.md](validation-report.md). (0.2.4 had 308: the two were
ANNIE's WCSim cross-check's, which is no longer run.)

**ANNIE.** ANNIE is validated against Geant4 10.7.4 on the same GDML (`annie_g4`, lumen 0.99958 ± 0.00086 times
g4ref in 0.2.4) and by its gradients check. It has no WCSim cross-check: ANNIE's WCSim runs on Geant4 10.1.3, which
lumen-sim does not hold, and that build loses 7 to 8 % of the light reflected off the inner-structure frame where
g4ref and lumen agree (a navigation difference of that Geant4 build, measured with a minimal Geant4 application).

## Comparisons

The README shows a comparison end to end; lumen's [CLI page](https://github.com/OmarAlterkait/lumen/blob/v0.2.5/docs/reference/cli.md)
lists every check (`python -m lumen.compare ... --package lumen_wc`), and [refs/README.md](../refs/README.md) what each
reference runs and how to build it.
