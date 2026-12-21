"""SOLIS-1 concept assembly. Run with FreeCAD's bin/python.exe.
Arguments: SOLIS-1.json and destination SOLIS-1.step.
All local lengths in mm. Non-structural traces, contacts, screw details and
markings are added for rendering and are not separate components in STEP.
"""

import json
import sys
from itertools import product
from math import cos, pi, sin
from pathlib import Path

import FreeCAD as App
import Import
import Part

V = App.Vector
doc = App.newDocument("SOLIS1")
groups, meshes = {}, []
source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
target = Path(sys.argv[2]).resolve()
parts = source["parts"]


def box(w, h, d, x=0, y=0, z=0, bevel=0):
    b = Part.makeBox(w, h, d, V(x - w / 2, y - h / 2, z - d / 2))
    if bevel:
        b = b.makeChamfer(bevel, b.Edges)
    return b


def prism(points, z, height):
    pts = [V(x, y, z - height / 2) for x, y in points]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, height))


def octagon(w, h, d, x=0, y=0, z=0, c=2):
    a, b = w / 2, h / 2
    pts = [
        (-a, -b + c),
        (-a + c, -b),
        (a - c, -b),
        (a, -b + c),
        (a, b - c),
        (a - c, b),
        (-a + c, b),
        (-a, b - c),
    ]
    return prism([(x + u, y + v) for u, v in pts], z, d)


def cyl(r, d, x=0, y=0, z=0):
    return Part.makeCylinder(r, d, V(x, y, z - d / 2))


def hexagon(r, d, x=0, y=0, z=0):
    return prism(
        [(x + r * cos(a * pi / 3), y + r * sin(a * pi / 3)) for a in range(6)], z, d
    )


def emit(shape, mat, label=None, visible=True):
    """All reusable solids are placed in their parent component's local frame."""
    if isinstance(shape, list):
        if not shape:
            return
        shape = Part.makeCompound(shape)
    shape.Placement = place.multiply(shape.Placement)
    if label:
        if group not in groups:
            grp = doc.addObject("App::Part", "Group")
            grp.Label = group
            groups[group] = grp
        obj = doc.addObject("Part::Feature", "Detail")
        groups[group].addObject(obj)
        obj.Label = label
        obj.Shape = shape
        assert shape.isValid(), label
    if visible:
        vs, fs = shape.tessellate(0.045)
        meshes.append((name, group, mat, [[round(a, 5) for a in v] for v in vs], fs))


def bolt(x, y, z, r=2, finish="steel"):
    # Detail layer. Shallow washer, socket head and hex recess.
    emit(cyl(r * 1.16, 0.22, x, y, z + 0.11), "darksteel")
    head = cyl(r, 0.58, x, y, z + 0.51)
    head = head.makeChamfer(
        0.16, [e for e in head.Edges if e.CenterOfMass.z > z + 0.76]
    )
    emit(head, finish)
    emit(hexagon(r * 0.48, 0.02, x, y, z + 0.81), "recess")


def vias(coords, z, rad=0.5, mat="gold"):
    emit([cyl(rad, 0.025, x, y, z + 0.0125) for x, y in coords], mat)
    emit([cyl(rad * 0.53, 0.035, x, y, z + 0.022) for x, y in coords], "recess")


def pads(row, x0, y0, dx, dy, z, nx, ny, w=0.9, h=1.5, finish="gold"):
    emit(
        [
            box(w, h, 0.04, x0 + i * dx, y0 + j * dy, z + 0.02)
            for i in range(nx)
            for j in range(ny)
        ],
        finish,
    )


def orient(side, center):
    return App.Placement(V(*center), App.Rotation(*reversed(side)))


def mounted_component(w, h, d, mat):
    emit(box(w, h, d, bevel=min(0.48, d * 0.11)), mat, name)
    emit(box(w - 1.6, h - 1.6, 0.30, z=-d / 2 - 0.15), "darksteel", name + " interface")
    # Pad feet and signal leads are illustrative.
    count = int(w / 1.45)
    for sign in (-1, 1):
        emit(
            [
                box(
                    0.59,
                    1.15,
                    0.42,
                    (i - (count - 1) / 2) * 1.3,
                    sign * (h / 2 + 0.34),
                    -d / 2 - 0.09,
                )
                for i in range(count)
            ],
            "tin",
        )
        emit(
            [
                box(
                    0.53,
                    0.29,
                    0.88,
                    (i - (count - 1) / 2) * 1.3,
                    sign * (h / 2 + 0.06),
                    -d / 2 + 0.54,
                )
                for i in range(count)
            ],
            "steel",
        )
    emit(cyl(0.62, 0.04, -w / 2 + 1.8, -h / 2 + 1.8, d / 2 + 0.02), "gold")


for rec in parts:
    name, group = rec["id"], rec["group"]
    w, h, d = [round(s * 1000, 4) for s in rec["size"]]
    cx, cy, cz = [round(s * 1000, 4) for s in rec["center"]]
    place = orient(rec["rotation"], (cx, cy, cz))
    if name.startswith("Solar "):
        # Inner edge of the physical panel at the 42 mm reference surface.
        # 0.90 mm carrier + 0.17 mm tile. Deck trims intersect no tiles.
        emit(box(w, h, 0.9, z=0.45, bevel=0.13), "substrate", name)
        emit(
            [box(80, 4, 0.1, y=s * 47, z=0.95) for s in (-1, 1)],
            "darksteel",
            name + " rim pads",
        )
        array = []
        for i, j in product(range(2), range(3)):
            x, y = (i - 0.5) * 34.8, (j - 1) * 28.3
            cell = octagon(33.7, 26.8, 0.17, x, y, 0.985, 2.1)
            array.append(cell)
            emit(cell.copy(), ["cell", "cellB", "cellC"][(i + 2 * j) % 3])
            # Thin collector fingers, two bus bars, edge clips
            emit(
                [box(30, 0.041, 0.018, x, y + n * 1.04, 1.08) for n in range(-11, 12)],
                "collector",
            )
            emit(
                [box(0.23, 26.5, 0.026, x + dx, y, 1.104) for dx in (-9.8, 9.8)], "bus"
            )
            emit(
                [
                    box(2.1, 1.0, 0.07, x + dx, y + sy * 12.69, 1.15)
                    for dx in (-9.8, 9.8)
                    for sy in (-1, 1)
                ],
                "gold",
            )
            if j < 2:
                emit(
                    [
                        box(1.0, 2.9, 0.04, x + dx, y + 14.15, 1.17)
                        for dx in (-9.8, 9.8)
                    ],
                    "bus",
                )
        emit(array, "cell", name + " photovoltaic tiles", False)
        emit([box(0.28, 77, 0.05, x, 0, 0.93) for x in (-35.6, 35.6)], "gold")
        emit([box(0.16, 77, 0.05, x, 0, 0.93) for x in (-36.4, 36.4)], "copper")
        for x, y in product((-38.5, 38.5), (-40.6, 0, 40.6)):
            bolt(x, y, 0.9, 1.96)
        for side in (-1, 1):
            pads(0, side * 38.5, -30, 0, 2.5, 0.9, 1, 7, 2.0, 1.1)
            emit(box(2.9, 6.1, 0.4, side * 38.5, 22, 1.1), "chip")
            pads(0, side * 38.5, 28, 0, 2, 0.9, 1, 3, 2.2, 1.0)
            pads(0, side * 38.5, 14, 0, 2, 0.9, 1, 2, 2.2, 1.0)
        vias([(x, y) for x in (-40.7, 40.7) for y in range(-36, 37, 4)], 0.9, 0.32)
        # Exposed in cutaway, as is the matte rear solder mask.
        emit([box(0.27, 75, 0.045, x, 0, -0.025) for x in (-36.5, 36.5)], "copper")
        emit(
            [
                box(1.5, 2, 0.045, x, y, -0.025)
                for x, y in product((-38.5, 38.5), range(-36, 37, 4))
            ],
            "tin",
        )

    elif name.startswith("Rail "):
        rail = box(w, h, d, bevel=0.65)
        # Machined end sockets and corner screw counterbores.
        rail = rail.cut(cyl(1.55, d + 2))
        holes = []
        for sign, axis in [(1 if cx > 0 else -1, 0), (1 if cy > 0 else -1, 1)]:
            radial = V(sign if axis == 0 else 0, sign if axis == 1 else 0, 0)
            base = place
            for z in (-47, -32, -17, 0, 17, 32, 47):
                depth = 1.1
                radius = 2.28 if abs(z) in (0, 47) else 1.86
                holes.append(
                    Part.makeCylinder(
                        radius, depth + 0.2, radial * (4 - depth) + V(0, 0, z), radial
                    )
                )
                place = base.multiply(
                    App.Placement(
                        radial * (4 - depth) + V(0, 0, z),
                        App.Rotation(V(0, 0, 1), radial),
                    )
                )
                if abs(z) in (0, 47):
                    bolt(0, 0, 0, 1.78, "darksteel")
                else:
                    emit(cyl(1.5, 0.04, z=0.03), "recess")
            place = base
        emit(rail.cut(Part.makeCompound(holes)), "rail", name)
        emit(cyl(1.4, 0.08, z=55.5), "recess")
    elif "rim" in name:
        rim = box(w, h, d, bevel=0.32)
        cuts = []
        for x in (-29, -14.5, 0, 14.5, 29):
            cuts.append(Part.makeCylinder(1.25, 8, V(x, -4, 0), V(0, 1, 0)))
        emit(rim.cut(Part.makeCompound(cuts)), "al", name)
        emit(
            [box(0.5, 5.2, 4.2, s * 41.75) for s in (-1, 1)],
            "darksteel",
            name + " joint",
        )
        base = place
        place = base.multiply(orient((90, 0, 0), (0, -3, 0)))
        for x in (-37, 37):
            bolt(x, 0, 0, 1.55)
        place = base
    elif name in ("Deck +Z", "Base -Z"):
        deck = box(w, h, 1, bevel=0.22)
        mount = 37 if name == "Deck +Z" else 35
        holes = [cyl(1.55, 3, x, y) for x, y in product((-mount, mount), repeat=2)]
        if name == "Deck +Z":
            # Routed pockets on top deck, ceramic support left intact.
            for k in range(4):
                base = place
                rot = orient((0, 0, 90 * k), (0, 0, 0))
                cut = octagon(48, 6, 0.58, 0, -34, 0.48, 1.6)
                cut.Placement = rot.multiply(cut.Placement)
                holes.append(cut)
                place = base.multiply(rot)
                emit(octagon(47, 5, 0.05, 0, -34, 0.225, 1.35), "darksteel")
                for x in (-30, 30):
                    bolt(x, -34, 0.5, 1.64)
                emit(
                    [
                        box(2.35, 2.6, 0.1, x, -34, 0.32)
                        for x in [-18, -14, -10, -6, 9, 13, 17]
                    ],
                    "gold",
                )
                emit(box(8, 2.6, 0.2, 1, -34, 0.35), "chip")
                place = base
        emit(deck.cut(Part.makeCompound(holes)), "al", name)
        for x, y in product((-mount, mount), repeat=2):
            bolt(x, y, 0.5, 2.25)
    elif name == "Antenna ceramic":
        emit(box(w, h, d, bevel=0.68), "ceramic", name)
        emit(box(37, 37, 0.25, z=1.625), "copper", name + " ground pad")
        for x, y in product((-20, 20), repeat=2):
            bolt(x, y, 1.50, 1.35, "steel")
    elif name == "S-band patch":
        emit(octagon(w, h, d, c=2), "gold", name)
        emit(cyl(1.1, 0.05, 4, -4, 0.28), "copper")
        emit(cyl(0.65, 0.05, 4, -4, 0.34), "tin")
    elif name.startswith("Battery "):
        emit(box(w, h, d, bevel=1.3), "battery", name)
        for yc in (-22, 22):
            emit(box(w + 0.13, 3, d + 0.13, y=yc, bevel=1.28), "blackwrap")
        emit(box(14, 0.05, 9, y=-30.03), "foil")
        emit([box(3, 0.1, 4, x, -30.1, 0) for x in (-3, 3)], "copper")
        emit(box(25, 45, 1.5, z=-12.25), "darksteel", name + " pad")
    elif "post " in name:
        post = hexagon(w / 2, d).cut(cyl(1.04, d + 1))
        emit(post, "gold", name)
        ends = [1] if name.startswith("EPS") else [-1, 1]
        if len(ends) == 1:
            emit(cyl(0.99, 4, z=-d / 2 + 1), "steel", name + " stud")
        emit(
            [
                cyl(w * 0.49, 0.4, z=sgn * (d / 2 + 0.2)).cut(
                    cyl(1.04, 1, z=sgn * (d / 2 + 0.2))
                )
                for sgn in ends
            ],
            "darksteel",
            name + " washers",
        )
    elif "PCB" in name:
        pl = name == "PCB PL"
        holes = (
            list(product((-27, 27), (-24, 24)))
            if pl
            else list(product((-35, 35), repeat=2))
        )
        if name == "PCB AV":
            holes += list(product((-27, 27), (-24, 24)))
        board = octagon(w, h, d, c=1.4 if pl else 3.2)
        board = board.cut(Part.makeCompound([cyl(1.05, 3, x, y) for x, y in holes]))
        emit(
            board, {"PCB AV": "pcb", "PCB PL": "payload", "PCB EPS": "eps"}[name], name
        )
        emit(
            [box(w - 8, 0.05, 0.22, y=-h / 2 - 0.03, z=off) for off in (-0.43, 0.43)],
            "gold",
        )
        for x, y in holes:
            emit(cyl(2.5, 0.025, x, y, 0.815), "gold")
            if pl or (name == "PCB AV" and abs(x) == 35):
                bolt(x, y, 0.835, 1.71 if pl else 2.0)
        for sy in (-1, 1):
            vias(
                [
                    (x, sy * (h / 2 - 1.6))
                    for x in range(int(-w / 2 + 8), int(w / 2 - 7), 3)
                ],
                0.8,
                0.43,
            )
            vias(
                [
                    (sy * (w / 2 - 1.6), y)
                    for y in range(int(-h / 2 + 8), int(h / 2 - 7), 3)
                ],
                0.8,
                0.43,
            )
            for x0 in (-w / 2 + 6, w / 2 - 12):
                for i in range(4):
                    x, y = x0 + i * 1.65, sy * (h / 2 - 7)
                    emit(box(1.06, 2.1, 0.92, x, y, 1.26), "tan")
                    emit(
                        [box(1.16, 0.44, 1, x, y + dy, 1.30) for dy in (-1.0, 1.0)],
                        "tin",
                    )
            emit(
                [
                    box(0.22, 9, 0.03, x0 + i * 1.65, sy * (h / 2 - 13), 0.816)
                    for i in range(4)
                ],
                "pcbtrace",
            )
        if pl:
            # Thin traces behind the detector package.
            for sy in (-1, 1):
                emit(
                    [box(0.16, 5.5, 0.06, x, sy * 13, 0.832) for x in range(-9, 10)],
                    "pcbtrace",
                )
                pads(0, -9, sy * 17, 2, 0, 0.8, 10, 1, 1, 2)
                emit(box(9, 4, 1.8, -18, sy * 7, 1.7, bevel=0.24), "chip")
            pads(0, -20, -1.7, 1.6, 2, 0.8, 4, 3, 0.9, 0.9)
        else:
            for x in (-21, 21):
                pads(0, x - 6, -30, 1.9, 2.54, 0.8, 7, 2, 1.0, 1.25)
                emit(box(10, 4, 2.6, x, 28, 2.1, bevel=0.24), "chip")
    elif name == "Detector":
        mounted_component(w, h, d, "gold")
        emit(octagon(18.9, 18.9, 0.06, z=2.034, c=1.3), "recess")
        emit(octagon(15.7, 15.7, 0.1, z=2.12, c=1.26), "cellB")
        for side in (-1, 1):
            pads(0, -7, 8.52 * side, 1, 0, 2.07, 15, 1, 0.42, 0.55)
    elif name in ("Power header", "Data header"):
        mounted_component(w, h, d, "chip")
        count = int(w / 1.55)
        emit(
            [
                box(0.68, h * 0.55, 0.08, (i - (count - 1) / 2) * 1.45, 0, d / 2 + 0.04)
                for i in range(count)
            ],
            "gold",
        )
    else:
        mounted_component(w, h, d, "steel" if name in ("Radio", "DC-DC") else "chip")
        if name in ("Radio", "DC-DC"):
            emit(octagon(w - 3, h - 3, 0.07, z=d / 2 + 0.04, c=1.7), "al")
        if name == "ASIC":
            emit(box(6, 12, 0.06, z=d / 2 + 0.04), "recess")

doc.recompute()
Path("render-mesh.json").write_text(
    json.dumps(meshes, separators=(",", ":")), encoding="utf8"
)
Import.export(list(groups.values()), str(target))
lines = target.read_bytes().splitlines()
target.write_bytes(b"\n".join(line.rstrip() for line in lines) + b"\n")
print(
    "Written",
    target.name,
    "with",
    len(groups),
    "groups,",
    len(meshes),
    "render layers.",
)
App.closeDocument(doc.Name)
