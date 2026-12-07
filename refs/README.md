# How lumen-wc's references are made

lumen-wc's Geant4 and WCSim references are built by whoever runs the checks, from the recipes in
`src/lumen_wc/references.json`, in the lumen-sim image (lumen's `docs/howto/references.md`, `docs/howto/images.md`):

```bash
python -m lumen.compare reference list --package lumen_wc
python -m lumen.compare reference build sk-g4ref-export wcsim-sk --package lumen_wc --jobs 32
```

The `events` checks' references are built the same way, not downloaded. Each chunk of an events recipe is one
Geant4 event (a row of its events table), so `--chunks` picks how many events; the check runs on the events built:

```bash
python -m lumen.compare reference build sk-g4ref-events-export --package lumen_wc --chunks 0-9 --jobs 32   # lumen-sim
python -m lumen.compare events sk_events --package lumen_wc --detector-file sk.lumen                       # a GPU
```

| Recipes | Tool | Geometry | Sources |
|---|---|---|---|
| `sk-`, `wcte-`, `hk-`, `iwcd-g4ref-export` | g4ref (lumen's `src/lumen/compare/g4ref.cc`, Geant4 10.7.4), `--wcsim-hits`, sensors `^InteriorWCPMT` | the detector's overlap-free export (`python -m lumen.compare export`); written as it is, so no run on the original | `src/lumen_wc/sources/<det>.cfg` |
| `annie-`, `hk-id-`, `hk-od-g4ref-export` and their `-original` | the same (`hk-od`: `--wls-profile exponential`, WCSim's G4OpWLS profile) | the export, which cut overlaps; and the original GDML the detector is converted from, its run reported beside the export's (the same seed: paired photon for photon) | the same |
| `sk-`, `wcte-g4ref-events-export` (the `events` checks `sk_events`, `wcte_events`) | g4ref, `--wcsim-hits --cherenkov`, one particle-gun event per row | the export | `src/lumen_wc/sources/<det>_events.json` (lumen's `tools/g4ref/events.py table`): 100 mu- and 100 e- each, Super-K 600 MeV in r < 14.9 m, \|z\| < 16.1 m (seeds 31, 32), WCTE 300 MeV in r < 1.0 m, \|y\| < 0.85 m (seeds 41, 42), isotropic |
| `sk-g4ref-examples` (notebook 00's and the README's events) | g4ref, `--wcsim-hits --cherenkov --geant4-stock` (Geant4 10.7.4's own Cherenkov photon count, as lumen-wc 0.2.0's g4ref) | the original GDML | `src/lumen_wc/sources/sk_examples.json`: a mu- and an e- of 600 MeV at the tank's centre along x (seeds 3111001, 3111002); regenerates lumen-wc 0.2.0's downloaded `g4ref-events-wc-933e631d` (`sk_mu600.npz`, `sk_e600.npz`), every step and hit the same |
| `wcsim-sk`, `wcsim-wcte`, `wcsim-hk`, `wcsim-iwcd`, `wcsim-hk-id`, `wcsim-hk-od` | WCSim e2dc7a48 in lumen-sim (Geant4 10.7.4; `lumen_wc.wcsim_tool`): `src/lumen_wc/wcsim_run/macros/<macro>.mac`, no QE, no collection efficiency, no dark noise, true hits of trigger 0 read by `wcsim_run/dump_hits.C` | WCSim's own | the same |

Nothing is downloaded: every Geant4 and WCSim reference the checks and the validation report compare against is
built by its recipe in lumen-sim. The MC gate stores nothing: `python -m lumen.compare gate --package lumen_wc` runs
lumen's latest release tag (or `--base REF`) and the working tree on the same GPU, photons and seeds and compares their
records bit for bit (lumen's `lumen.compare.mc`).

Two sets of Geant4 events: the `*-g4ref-events-export` ones, on the export, are what the gated `events` checks and
notebook 02 compare against; `sk-g4ref-examples`, lumen-wc 0.2.0's two events rebuilt, serve notebook 00's
`GEANT4_EVENTS` switch and the README's Geant4 block, and gate nothing.

ANNIE has no WCSim reference: ANNIE's WCSim (ANNIEsoft/WCSim e88314b) runs on Geant4 10.1.3, which lumen-sim does not
hold. ANNIE is validated by `annie_g4` (g4ref on its export, with its run on the original GDML) and its gradients
check.

## Regenerating ANNIE's GDML

ANNIE's shipped GDML (`src/lumen_wc/gdml/annie_v2.gdml.xz`) comes from ANNIEsoft/WCSim
e88314b31266255ed02a95ce87677f92d4c2db22 with `wcsim/patches/wcsim_annie_gdml.patch` and
`wcsim/patches/wcsim_annie_optics_dump.patch`, built and run in ANNIE's public image, pinned by digest:

```bash
apptainer build annie.sif docker://anniesoft/wcsim@sha256:1380f3315eb981ca55d2700a783dd06bd146b88064139277b811a17bc21007ee
git clone https://github.com/ANNIEsoft/WCSim && git -C WCSim checkout e88314b31266255ed02a95ce87677f92d4c2db22
git -C WCSim apply $LUMEN_WC/refs/wcsim/patches/wcsim_annie_gdml.patch $LUMEN_WC/refs/wcsim/patches/wcsim_annie_optics_dump.patch
apptainer exec annie.sif bash -c 'source /home/annie/WCSim/WCSim/sourceme; cd WCSim && make rootcint && make &&
  mkdir ../build && cd ../build && cmake ../WCSim && make -j8'   # ANNIE's own steps (its Dockerfile)
{ cat $LUMEN_WC/src/lumen_wc/wcsim_run/macros/annie.mac; echo "/persistency/gdml/write $PWD/annie_v2_raw.gdml"; } > g.mac
apptainer exec annie.sif bash -c "source /home/annie/WCSim/WCSim/sourceme; cd build; export WCSIM_BUILD_DIR=$PWD/build;
  LUMEN_OPTICS_OUT=$PWD/annie_v2_optics.tsv ./WCSim $PWD/g.mac"   # exits 139 in Geant4 10.1.3's teardown, after writing
python $LUMEN_WC/refs/wcsim/annie_v2_merge.py annie_v2_raw.gdml annie_v2_optics.tsv annie_v2.gdml
python -m lumen.gdml.repair annie_v2.gdml annie_v2_repaired.gdml   # the shipped annie_v2.gdml, xz-compressed
```

The GDML is regenerable up to two things that change with every process, so a new file is never the same bytes:
the object names' pointer addresses, and the RINDEX values of `WaterBSCellSurface`, which ANNIE's WCSim leaves
uninitialised (denormals, which the repair writes 0). To compare a new file with the shipped one, mask the
addresses (`sed -E 's/0x[0-9a-f]+/0x/g'`) and diff: only that matrix's line differs. After `python -m
lumen.gdml.repair` on both, lumen's parse (`lumen.gdml.reader.read`, names stripped of their addresses) agrees on
every material, optical property, surface, border surface, volume and solid, up to a `-0` against `0`. Measured for
0.2.2: `annie_v2_merge.py` on the stored export and dump writes the shipped file byte for byte.

## The shipped GDMLs

`src/lumen_wc/gdml/*.gdml.xz`: Super-K's, WCTE's, Hyper-K's (`hk`, `hk_id`, `hk_od`) and IWCD's geometry as WCSim
e2dc7a48 builds it, exported by WCSim's `/persistency/gdml/write` and repaired by `python -m lumen.gdml.repair` (three
non-finite GROUPVEL values written +-1e30); ANNIE's: above. `gdml/SOURCES.json` records each file's source, export,
export sha256 and shipped sha256. To rebuild one (`DET` = `sk`, `wcte`, `hk`, `hkid`, `hkod` or `iwcd`):

```bash
git clone https://github.com/WCSim/WCSim && git -C WCSim checkout e2dc7a48b1f83c74a541123542606a90d7b67a6f
git -C WCSim apply $LUMEN_WC/refs/wcsim/patches/wcsim_main_gdml.patch   # sk, wcte
git -C WCSim apply $LUMEN_WC/refs/wcsim/patches/wcsim_hk_export.patch   # hk, hkid, hkod, iwcd: this one alone
# build WCSim against Geant4 10.7.4 (lumen-sim's /opt/geant4); in a directory holding WCSim's macros/ and data/:
{ cat $LUMEN_WC/src/lumen_wc/wcsim_run/macros/DET.mac; echo "/persistency/gdml/write $PWD/DET_raw.gdml"; } > g.mac
WCSim g.mac macros/tuning_parameters_TUNE.mac   # TUNE: the one SOURCES.json names for DET (iwcd for hkid)
python -m lumen.gdml.repair DET_raw.gdml DET.gdml && xz -k DET.gdml
```

`wcsim_hk_export.patch` holds `wcsim_main_gdml.patch`'s GDML writer and adds the three export-time changes (the mPMTs'
parameterised tubes and the realistic placement's assemblies written as placements, `HyperK`'s obsolete-geometry exit
commented out); the two do not apply together, in either order. The export names carry pointer addresses, so a new
export differs from the shipped one in those names only: compare them with the addresses masked (`sed -E
's/0x[0-9a-f]+/0x/g'`).

## What g4ref changes in Geant4

g4ref links Geant4 10.7.4 unmodified (`G4OpticalPhysics`, photons as primaries). Its stepping action changes two
Geant4 10.7 behaviours, both on by default:

- the photon's speed after a boundary step (`--no-fix-velocity` turns it off): Geant4 10.7 keeps the speed c a photon
  takes on a zero-length step into a volume without RINDEX (and the old medium's speed after a reflection); g4ref sets
  the GROUPVEL of the medium the photon continues in, also after a reflection at which Geant4 relocated the photon
  into an overlapping sibling that contains the point, or when a ground (glisur) dielectric_dielectric facet loop
  that refracted, swapped the media and then reflected left it beyond the surface (from 0.2.3). It moves arrival
  times, not counts;
- a NoRINDEX kill on a step shorter than 1 um out of a volume without RINDEX into one with RINDEX (`--no-revive`):
  g4ref keeps the photon alive in the medium it re-enters. Geant4 10.7 leaves a photon reflected off a
  dielectric_metal surface inside the volume behind it, and its step back is StepTooSmall only within 1e-9 mm (1.4 %
  of WCTE's photons were killed 1e-7 - 2e-4 mm inside a cathode). It moves counts.

Its other defaults (the Cherenkov photon count, the scintillation split, a hit's reflection count) and the flags that
restore Geant4's own are listed in lumen's docs/howto/references.md.

## WCSim's build and tuning file

lumen-sim builds WCSim e2dc7a48 with lumen's `tools/images/wcsim/` patches: a GDML writer, the stepping action's
boundary cast (a C cast that crashes on Geant4 10.7), Hyper-K's obsolete-geometry exit removed, and the C++ standard
ROOT 6.26 needs, and g4ref's correction of Geant4 10.7's photon speed after a boundary step (above), ported unchanged
(`wcsim_photon_velocity.patch`: without it WCSim on 10.7.4 kept the speed c after a zero-length step into a volume
without RINDEX, and its hit times on Hyper-K's OD sources were 22 % short of g4ref's). Since lumen 0.2.3 it carries
g4ref's rule after a glisur reflection that ends beyond the surface; the six WCSim references' hits did not change. Before 0.2.2 the WCSim references
ran WCSim on Geant4 10.3.3 (the collaboration's image).

WCSim and g4ref time a hit at different points: WCSim's `WCSimWCSD::ProcessHits` takes the pre-step time of the photon's
last step in the PMT glass (where it entered the glass), g4ref (`--wcsim-hits`) and lumen the time it reaches the
photocathode surface (the glass to InteriorWCPMT boundary). The difference is the photon's flight through the glass:
on WCTE's 2 mm glass (group index 1.58 at 400 nm) 10 to 24 ps per hit (5-95 %; mean 14 ps, from g4ref stamping both
points on the same photons), which is why WCSim's median times are 0.2 % short of g4ref's on WCTE (median ratio 0.9977
to 0.9984; 0.9994 to 1.0002 with WCSim's stamp). It is a definition, not an error of either program, and it is below
every timing check's resolution. Each macro names its tuning
file (`# tuning:`); `tuning_parameters_iwcd.mac` and `tuning_parameters_hkfd.mac` differ only in the three OD
reflectivities, which only a geometry with an OD reads (SK, WCTE and `hk` are the same with either): Hyper-K's ID
(`hk_id`, its OD Tyvek at 0.90, exported with the IWCD tuning: `gdml/SOURCES.json`) and OD (`hk_od`, 0.95 and 0.87,
the Hyper-K FD tuning). `hkid.mac` named the FD tuning before 0.2.3, so WCSim's `wcsim-hk-id` ran other OD
reflectivities than the GDML; `tests/test_wcsim.py` checks each macro against its GDML.

`wcsim/patches/` keeps the patches the shipped GDMLs were exported with (`wcsim_annie_gdml.patch`: ANNIE's export).
