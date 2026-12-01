"""Complete the GDML ANNIE's WCSim (Geant4 10.1.3) writes with the optics its writer loses.

    python annie_v2_merge.py RAW.gdml OPTICS.tsv OUT.gdml

RAW.gdml: ``/persistency/gdml/write`` of ANNIEsoft/WCSim e88314b built with ``patches/wcsim_annie_gdml.patch`` and
``patches/wcsim_annie_optics_dump.patch``; OPTICS.tsv: the same process's optics dump (``LUMEN_OPTICS_OUT``; its format
in the dump patch's ``include/lumen_optics_dump.hh``). Geant4 10.1.3's writer cuts every attribute at 99 characters
(every long ``<matrix values>``), writes no optical-surface or constant properties, and at most one border surface
per physical volume. This script, from the dump (full precision, the writer's own names):

- writes every property matrix in full: the materials' (in the order of their ``<property>`` elements, each once),
  each constant property as a one-column matrix ``<KEY>_const_<material>``, then each optical surface's;
- replaces the optical surfaces (``<solids>``) and border surfaces (``<structure>``) by the dump's, a border surface
  whose volume is not a GDML physvol dropped;

and writes the document again (ElementTree, attributes sorted, two-space indent). It prints what it changed.
"""

import sys
import xml.etree.ElementTree as ET


def read_dump(path):
    """Return the dump: materials {gdmlname: (V, C)}, surfaces [(gdmlname, attrs, V, C)], borders [(name, pv1, pv2,
    surface)]."""  # noqa: D205, D209
    mats, surfs, borders, cur = {}, [], [], None
    for line in open(path).read().splitlines():
        f = line.split("\t")
        if f[0] == "M":
            cur = mats.setdefault(f[1], ([], []))
        elif f[0] == "S":
            cur = ([], [])
            value = f[6] if f[4] == "0" else f[7]  # Geant4's GDML value: the polish (glisur), else sigma_alpha
            surfs.append((f[1], dict(type=f[3], model=f[4], finish=f[5], value=value), *cur))
        elif f[0] == "V":
            cur[0].append((f[1], f[2], f[4]))  # key, matrix name, "E0 v0 E1 v1 ..."
        elif f[0] == "C":
            cur[1].append((f[1], f[2]))
        elif f[0] == "B":
            borders.append((f[1], f[3], f[4], f[5]))
        elif f[0] in ("K", "X"):
            raise SystemExit(f"annie_v2_merge: a {f[0]} record ({f[1]}) has no GDML form here")
    return mats, surfs, borders


def indent(e, level=0):
    """Two-space indentation of every element (whitespace text replaced)."""
    i = "\n" + level * "  "
    if len(e):
        if not e.text or not e.text.strip():
            e.text = i + "  "
        for c in e:
            indent(c, level + 1)
        if not c.tail or not c.tail.strip():
            c.tail = i
    if level and (not e.tail or not e.tail.strip()):
        e.tail = i


def main(raw, dump, out):
    root = ET.parse(raw).getroot()
    define, materials, solids, structure = (root.find(t) for t in ("define", "materials", "solids", "structure"))
    mats, surfs, borders = read_dump(dump)
    for m in define.findall("matrix"):
        define.remove(m)
    written = set()

    def matrix(name, coldim, values):
        if name not in written:
            written.add(name)
            ET.SubElement(define, "matrix", coldim=coldim, name=name, values=values)

    for mat in materials.findall("material"):
        props = mat.findall("property")
        if not props:
            continue
        vec, const = mats[mat.get("name")]
        vec, const = {k: (n, v) for k, n, v in vec}, dict(const)
        for p in props:
            key = p.get("name")
            if key in vec:
                name, values = vec[key]
                if p.get("ref") != name:
                    raise SystemExit(f"annie_v2_merge: {mat.get('name')} {key}: {p.get('ref')} is not {name}")
                matrix(name, "2", values)
            else:
                name = f"{key}_const_{mat.get('name')}"
                matrix(name, "1", const[key])
                p.set("ref", name)
    for s in solids.findall("opticalsurface"):
        solids.remove(s)
    for name, attrs, vec, const in surfs:
        if const:
            raise SystemExit(f"annie_v2_merge: optical surface {name} has constant properties")
        s = ET.SubElement(solids, "opticalsurface", name=name, **attrs)
        for key, mname, values in vec:
            matrix(mname, "2", values)
            ET.SubElement(s, "property", name=key, ref=mname)
    physvols = {p.get("name") for p in structure.iter("physvol")}
    for b in structure.findall("bordersurface"):
        structure.remove(b)
    dropped = 0
    for name, pv1, pv2, surface in borders:
        if pv1 not in physvols or pv2 not in physvols:
            dropped += 1
            continue
        b = ET.SubElement(structure, "bordersurface", name=name, surfaceproperty=surface)
        ET.SubElement(b, "physvolref", ref=pv1)
        ET.SubElement(b, "physvolref", ref=pv2)
    for e in root.iter():  # attributes in sorted order on every Python
        items = sorted(e.attrib.items())
        e.attrib.clear()
        e.attrib.update(items)
    indent(root)
    ET.ElementTree(root).write(out, encoding="UTF-8", xml_declaration=True)
    print(f"annie_v2_merge: {len(written)} matrices, {len(surfs)} optical surfaces, "
          f"{len(borders) - dropped} border surfaces ({dropped} dropped) -> {out}")  # fmt: skip


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__.split("\n\n")[1])
    main(*sys.argv[1:])
