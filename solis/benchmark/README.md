# PyChandra verification · A single radiating node

The largest absolute difference between PyChandra and the analytical solution was **1.10 × 10⁻⁸ K** across 91 samples of a periodic orbit. The acceptance threshold was 10⁻⁶ K. This check covers transient integration and radiative heat loss. The spacecraft geometry, thermal contacts and orbital heat loads require separate verification.

## Independent comparison

The test uses the idealised 2U example in [Ivezić (2021), pp. 86–87, equations 14–17](https://faculty.washington.edu/ivezic/Publications/CubeSats.pdf#page=4). A 2.0 kg body with a specific heat of 921 J/(kg·K), a surface area of 0.1 m² and an emissivity of 0.86 absorbs 11.1 W during 30 minutes of eclipse and 40.1 W during 60 minutes of sunlight.

| Source or calculation | Minimum (K) | Maximum (K) |
| --- | ---: | ---: |
| Published values on p. 87 | 272.4 | 289.1 |
| Equation 17 with the printed constants | 271.098920 | 289.452085 |
| Equation 17 with PyChandra constants | 271.094276381 | 289.447424574 |
| PyChandra BDF | 271.094276392 | 289.447424581 |

PyChandra differs from the published extrema by **−1.31 K and +0.35 K**. The printed inputs also give different extrema when inserted directly into the analytical solution. The paper uses σ = 5.67 × 10⁻⁸ W/(m²·K⁴) and a zero-temperature sink. Using SciPy’s σ and a 0.001 K sink to satisfy PyChandra’s positive-temperature constraint changes either result by less than 0.005 K. The remaining discrepancy is unresolved.

[The script](verify.py) inverts equation 17 by bisection. PyChandra integrates the same energy balance with SciPy BDF at a tolerance of 10⁻¹⁰, restarting at each power change. Both methods start at 285 K and iterate independently until the start and end temperatures differ by less than 10⁻⁹ K. [The CSV](cycle.csv) includes both endpoints at a sampling interval of 60 s.

## Reproduce the check

Run `python verify.py --check-csv` with Python 3.10 or later to recompute the reference and check the saved results using only the standard library.

Run `python verify.py` with PyChandra Native on the Python import path to repeat the solver run and regenerate the CSV. The recorded run used CPython 3.14.4, NumPy 2.4.4 and SciPy 1.17.1. This folder excludes the PyChandra source code.
