# Material step: comparison with handbook values

Two public datasets without laboratory-reported parameters. The results are checked for plausibility only. The
comparison with laboratory values is in [robust/README.md](robust/README.md).

| Data | Source | Used |
|---|---|---|
| Al 6061-T651, 9 lots, DIC strain, 2 in gauge length | [Mendeley Data rd6jm9tyb6, v2](https://doi.org/10.17632/rd6jm9tyb6.2) (CC BY 4.0) | `T_020_*`: room temperature, uniaxial, 19 specimens |
| QP1000 / Q&P 980 steel, RD/DD/TD directions | [Zenodo 14609769](https://doi.org/10.5281/zenodo.14609769) (CC BY 4.0; Li et al., JMRT 30 (2024) 9395) | `QP1000_Uniaxial_Biaxial_Strain_Stress_R.csv`, engineering curves (strain in %) |

The file `..._Displacment_Force.csv` in the Zenodo record belongs to notched and shear fracture specimens, not to a
standard tensile specimen, so it was not used.

## Results ([results.csv](results.csv))

| | E (GPa) | Rp0.2 (MPa) | UTS (MPa) | Uniform elongation (%) |
|---|---|---|---|---|
| Al 6061-T651, range of 19 specimens | 54.6–71.1 | 240–302 | 266–331 | 5.5–10.8 |
| Al 6061-T651, mean | 63.9 | 258 | 288 | 7.8 |
| Al 6061-T651, typical handbook value | 68.9 | 276 | 310 | – |
| QP1000, range of 3 directions | 201–206 | 735–775 | 1077–1085 | 16.5–17.9 |
| QP1000, expected | ~200–210 | – | ≥ 980 (grade) | – |

- The measured E of Al 6061 averages 7 % below the handbook value and scatters a lot, even within one lot. The cause is
  noise in the DIC strain. Yield strength and UTS are not affected in the same way.
- The percent strain of QP1000 was recognized automatically.

## Running it again

The raw files are not in the repository. Download them into `validation/material/raw/al6061/` and
`validation/material/raw/qp1000/`, then run from the repository root:

```powershell
$env:PYTHONUTF8 = "1"; .venv\Scripts\python validation\material\run_validation.py
```
