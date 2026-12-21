# SOLIS-1 CAD and rendering

The two transparent images show a concept model in millimetres. The open view omits the top deck group, the −Y and +X solar panels and corner rail 2. The top electronics board carries a central detector package and a smaller readout ASIC. The avionics and power boards sit below it. The two amber blocks at the base represent the battery modules.

The STEP assembly contains 134 solids in 9 groups inside a 100 × 100 × 113.5 mm envelope. A FreeCAD reimport and pairwise interference check found no intersections above 10⁻⁶ mm³. This is a geometric check. The model omits wiring, tolerance stacks and flight interface verification. The physical solar skins extend outwards from the thermal reference surfaces at ±42 mm. Tiles, washers and interface pads are details of the 48 thermally represented parts. Fine collector lines, screw heads, traces and contact patterns are added only in the render. Render colours do not define thermal properties.

## Reproduce on Windows

Run these commands from this directory. The first two use FreeCAD 1.1.1 with its bundled Python. The model input and STEP destination are in the parent directory and this working directory, respectively. The generator writes the named STEP file and a local intermediate mesh for the renderer.

```powershell
$freecad = Join-Path (Split-Path (Get-Command FreeCADCmd.exe).Path) 'bin\python.exe'
& $freecad .\solis_cad.py ..\SOLIS-1.json SOLIS-1.step
& $freecad .\check_step.py SOLIS-1.step
```

The renderer uses Blender 4.5 Cycles via its Python package and selects OptiX by default. To render on a CPU, append `--device CPU` to the final command. Install the packages only if needed.

```powershell
py -3.11 -m pip install --target .render bpy==4.5.3 numpy==1.26.4 Pillow==13.0.0
py -3.11 render.py full cut --size 2400 --samples 28
```
