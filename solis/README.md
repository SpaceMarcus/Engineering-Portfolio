# SOLIS-1 · Orbital thermal control

SOLIS-1 is a 1U radiation dosimeter concept. Two battery modules sit against the nadir deck, below the power board, avionics and detector.

I developed **PyChandra**, a Python tool for spacecraft thermal analysis. I used it to simulate heat transfer through the spacecraft, size the battery heater and identify the coldest point on the avionics board.

[Portfolio](../Engineering_Portfolio.pdf) · [STEP assembly](SOLIS-1.step) · [PyChandra model](SOLIS-1.json) · [Orbital data](data/orbit.csv) · [ParaView archive](data/midplanes.zip) · [Verification](benchmark/)

## 1. Orbit and requirements

![Orbit and requirements](figures/01-requirements.png)

The orbit is circular and polar at 500 km. The −Z face points toward Earth, +X follows the velocity vector and +Y points along the orbit normal. Each 94.47-minute run starts at phase zero. The cold orbit enters cylindrical Earth shadow at 29.39 minutes and leaves at 65.08 minutes. The hot orbit has uninterrupted sunlight.

| Input | Cold environment | Hot environment |
| --- | ---: | ---: |
| Sun elevation above orbital plane, β | 0° | 85.5° |
| Solar irradiance | 1,316 W/m² | 1,428 W/m² |
| Earth albedo | 0.20 | 0.40 |
| Earth infrared exitance | 240 W/m² | 260 W/m² |
| Background | 3 K | 3 K |

The heating environments, screening limits and battery design target follow [Buitrago-Leiva et al., *The ³Cat-4 Spacecraft Thermal Analysis and Thermal Vacuum Test Campaign Results*, Tables 3 and 5, Section 3.2.3](https://www.mdpi.com/2226-4310/11/10/805). The 500 km orbit, geometry, payload, optical properties, component powers and interfaces are independent design assumptions. These predictions describe SOLIS-1 only. There are no SOLIS-1 flight measurements or thermal vacuum results.

## 2. CAD and thermal model

![Exterior and cutaway CAD views of the dosimeter, avionics, power electronics and batteries](figures/02-cad.png)

The rail envelope follows the 1U form factor in the [Cal Poly CubeSat Design Specification, Rev. 14.1, Appendix B](https://www.cubesat.org/s/CDS-REV14_1-2022-02-09.pdf#page=28). Reimporting the STEP assembly into FreeCAD returned 134 valid solids across nine groups. No pair overlapped by more than 10⁻⁶ mm³. Tolerances, harnesses and deployer compatibility remain outside the study.

The CAD and thermal models share component positions. PyChandra Native represents **all 48 thermal parts as midplane shells**, including the rails, posts, battery modules and electronics packages. Solar tiles and small hardware are absorbed into parent properties. The thermal model totals 869 g. Each rectangular finite-difference cell has one temperature, one heat capacity and two radiating sides. It resolves in-plane gradients only. The battery result represents the module midplane, not internal electrochemical cell temperatures.

The model has 83 specified connections, including local fasteners and a thermal strap. Its 14 mm target pitch produces 699 cells and 1,398 radiating faces. Each battery has a 0.005 W/K link to the base and 0.002 W/K to its management circuit. The baseline avionics strap conducts 0.16 W/K to rail 4. The [project file](SOLIS-1.json) contains individual masses, conductances, surface properties and power schedules.

## 3. Midplane solution

![Cell temperatures on the external solar panels and internal battery and circuit board stack](figures/03-midplanes.png)

The first three views show the heated cold case. The fourth shows the passive hot case. The colour scale is fixed and each quadrilateral carries one computed temperature. The cutaway hides the +Y and −X panels, rail 4 and top assembly for display only. In the cold case the −X solar panel peaks at 30.4 °C before eclipse. It cools to −27.8 °C five minutes after the last in-shadow sample. In continuous sun the +Y panel reaches 48.5 °C.

PyChandra computes direct sunlight, reflected sunlight, Earth infrared input, self-shadowing and diffuse multiple reflections. The nominal run uses 2,048 diffuse rays per side, seed 41, up to 512 direct solar samples per side and a 30 s load interval. The fixed geometry permits one set of view factors per environment. Conductive links and reciprocal longwave exchange couple the cells.

## 4. Temperature histories and design decision

![One orbit of heated and passive battery temperatures with the detector and onboard computer](figures/04-temperatures.png)

The detector dissipates 0.51 W during two science windows. The radio reaches 1.25 W during downlink. The heater ramps up over minutes 28–29, holds **0.75 W total** through minute 74 and ramps down by minute 75. Both battery modules share it equally. This requires **0.575 Wh per cold orbit**. Mean internal dissipation rises from 0.729 W to 1.094 W. The heater is open loop. Electrical generation, charge state and available energy have not been verified.

The table reports sampled extrema over every cell of each part in the final orbit, in °C. All three runs use the baseline strap. The battery charging range is 0 to 45 °C, with a tighter design target of 10 to 35 °C.

| Component | Screening range | Cold, passive | Cold, heated | Hot, passive |
| --- | ---: | ---: | ---: | ---: |
| Battery modules | 0 to 45 | **−10.1 to −9.0** | 14.5 to 19.8 | 19.1 to 19.2 |
| Detector | −15 to 75 | −14.1 to 0.0 | −11.3 to 2.8 | 18.2 to 27.6 |
| Payload board | −15 to 75 | **−16.4 to −1.0** | −13.6 to 1.8 | 16.7 to 26.4 |
| Onboard computer | −20 to 70 | −15.0 to −0.5 | −12.2 to 2.4 | 18.7 to 23.0 |
| Avionics board | −20 to 70 | **−24.0 to 2.8** | **−21.2 to 5.7** | 14.8 to 28.0 |

**The board controls the next design iteration.** At 67.5 minutes, the avionics cell nearest the strap, PCB AV.057, falls 1.18 K below the lower limit. The computer package itself stays above −12.2 °C. Checking only component temperatures would miss the board violation.

In a [separate strap sensitivity run](data/strap_trade.csv), reducing conductance from 0.16 to 0.04 W/K raises the board minimum to −19.34 °C. The hot peak changes by less than 0.01 K. The new cold margin of 0.66 K is small relative to uncertainty in the interface. Measure the installed conductance under vacuum and correlate the local gradient before selecting the strap.

## Numerical checks

Starting at 20 °C, the model cycles until the maximum end-to-start difference is below 0.005 K. A semi-implicit trapezoidal warm-up uses steps of at most 5 s with a radiation corrector. PyChandra then integrates one more orbit with SciPy BDF at a tolerance of 10⁻⁶. The strap comparison uses the converged warm-up solution for both alternatives. The largest drift over all four reported BDF runs is 0.0036 K or less.

| Heated cold run | Base | Refined |
| --- | ---: | ---: |
| Target pitch / cell count | 14 mm / 699 | 12 mm / 808 |
| Diffuse rays per side / load interval | 2,048 / 30 s | 4,096 / 15 s |
| Minimum battery temperature | 14.49 °C | 14.80 °C |
| Minimum detector temperature | −11.32 °C | −10.80 °C |
| Minimum avionics board temperature | −21.18 °C | −20.99 °C |

The simultaneous refinement changes the battery minimum by 0.31 K. It confirms the baseline board violation, but cannot isolate mesh, time and sampling errors. The reduced strap has only been screened at the base resolution. The [energy and periodicity checks](data/checks.csv) include a trapezoidal energy residual below 0.024 J per orbit. This is a numerical consistency check, not a bound on physical uncertainty.

A [separate single-node benchmark](benchmark/) compares PyChandra with the analytical transient in [Ivezić (2021), equation 17](https://faculty.washington.edu/ivezic/Publications/CubeSats.pdf#page=4). The largest matched-input difference is 1.10 × 10⁻⁸ K. The published temperature extrema differ from the recomputed values by about 1.31 K and 0.35 K. This discrepancy remains unresolved. The check covers transient integration and radiation to a sink only.

## Files and reproduction

- [Orbit CSV](data/orbit.csv) contains 190 samples per case. Temperature columns are spatial minima and maxima. Time zero is the start of the final orbit. The eclipse flag is sampled at the listed time. The internal power column includes the heater. Subtract the blocked background and rejected power from incoming and internal power for the storage rate.
- [Part extrema](data/extrema.csv) give the time and cell ID of each minimum and maximum, including the refined run. Refined IDs belong to a separate mesh.
- [Node histories](data/nodes.zip) contain one wide CSV for each base case. [Cell locations](data/cells.csv) are in millimetres and map the 699 node names to zero-based indices.
- Extract the entire [ParaView archive](data/midplanes.zip), then open `SOLIS-1.pvd`. Choose a cell array ending in `_degC`, use **Surface With Edges** and play the 190 samples. All three cases share the same grid. The `part_id` array allows filtering by component.
- [CAD source and checks](cad/) describe the STEP build and cutaway render.

The orbital run uses PyChandra Native revision `2916d50` with CPython 3.14.4, NumPy 2.4.4, SciPy 1.17.1 and Warp 1.20.1. PyChandra is a local dependency whose source is outside this repository. With its environment active and package on the Python import path, run the commands below from this folder. The JSON alone starts at 20 °C. The driver advances to the repeating cycle used here.

```sh
python run_study.py
python run_study.py --case refined
python strap_trade.py
python export_results.py --out regenerated
python benchmark/verify.py --check-csv
```

The last command checks the archived single-node comparison using only Python's standard library. The exported fields, histories and geometry are usable without PyChandra.
