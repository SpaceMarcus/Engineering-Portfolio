"""Read back the STEP file with the same FreeCAD install and check solids."""

import sys
from itertools import combinations

import FreeCAD  # noqa: F401  Initialise the FreeCAD kernel before importing Part.
import Part

shape = Part.read(sys.argv[1])
print(
    "Solids", len(shape.Solids), "valid", shape.isValid(), "bounds [mm]", shape.BoundBox
)
assert shape.isValid()
bb = shape.BoundBox
assert (
    max(
        abs(s - t)
        for s, t in zip((bb.XLength, bb.YLength, bb.ZLength), (100, 100, 113.5))
    )
    < 1e-4
)
overlaps = 0
for (i, a), (j, b) in combinations(enumerate(shape.Solids), 2):
    if not a.BoundBox.intersect(b.BoundBox):
        continue
    overlap = a.common(b).Volume
    if overlap > 1e-6:
        print(i, j, a.BoundBox, b.BoundBox, "mm³", overlap)
        overlaps += 1
print(overlaps, "intersections > 1e-6 mm³")
assert not overlaps
