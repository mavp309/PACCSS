# Pipeline for Automated CAD file generation and CFD Simulation for a family of wings
This project has been developed as dataset-generation part of a machine learning project, an attempt to make an ML model to predict coefficient of lift (C<sub>L</sub>) and coefficient of drag (C<sub>D</sub>) on a small regime of wings. This project does the following:
1. Uses Latin Hypercube Sampling to generate features of data points (X), each data point describes a wing with following features:
   - NACA profile which encodes:
       1. Max camber of the wing (m)
       2. Position of max camber (p)
       3. Max thickness of the wing (t)
   - Aspect Ratio of the wing
   - Taper Ratio of the wing
   - Twist Angle of the wing
   - Angle of attack
2. Gathering all points in a CSV file, the pipeline proceeds to generate CAD models of each wing using features by each data point (.step format) using Autodesk Fusion.
3. CFD is then performed on each wing using ANSYS FLUENT 18.2.
4. Lift and Drag reports (.out files) are generated during the simulations, and the pipleine extracts the final values of C<sub>L</sub> and C<sub>D</sub> from their respective report files into a CSV file along with its X values.

---

## Pipeline Overview

1. **Design Space Sampling (`generate_X.py`):** Generates a 7-dimensional Latin Hypercube Sampling (LHS) matrix (`X`) and saves it to `aerodynamics_dataset/lhs_master_log.csv`.
2. **Procedural CAD Generation (`cad_script.py`):** Runs inside Autodesk Fusion 360 to loft the 3D half-wing from NACA 4-digit coordinates, cut the fluid enclosure cavity, and export a `.step` file.
3. **Batch Orchestration & CFD (`master.py` + `template1.wbjn`):** Iterates through each configuration, writes `wing_config.json`, triggers Fusion 360, injects iteration paths into `template1.wbjn`, and executes ANSYS Workbench headlessly (`runwb2.exe -B -R`).
4. **Result Aggregation (`final_values_to_csv.py`):** Parses the Fluent wall-force reports from completed runs and writes the converged $C_L$ and $C_D$ values into `lhs_master_log.csv`.

---

## Repository Structure

```text
paccss/
├── aerodynamics_dataset/
│   ├── .gitkeep
│   ├── lhs_master_log.csv      # LHS input matrix (X) and extracted C_L / C_D outputs
│   └── template1.wbjn          # ANSYS Workbench IronPython batch journal template
├── generate_X.py               # Generates the 7-variable LHS matrix
├── cad_script.py               # Fusion 360 API script (NACA loft + fluid cavity + STEP export)
├── master.py                   # Master batch runner (JSON -> Fusion 360 -> ANSYS headless)
├── final_values_to_csv.py      # Extracts C_L and C_D from Fluent reports into the master CSV
├── 3.txt                       # Auxiliary notes / config
├── .gitignore
└── README.md
```

---

## Physics & Parameter Space

### Fixed Physical Constants

| Parameter | Value |
| :--- | :--- |
| **Planform Area (S)** | 4.0 m² (20,000 cm²) |
| **Free-Stream Velocity (V∞)** | 20 m/s (incompressible) |
| **Turbulence Model** | k-ω SST (Steady RANS, Double Precision) |

### Sampled Input Variables (`X`)

| Variable | Column Name | Range | Type |
| :--- | :--- | :--- | :--- |
| **Aspect Ratio** | `aspect_ratio` | 5.0 to 10.0 | Continuous |
| **Taper Ratio** | `taper_ratio` | 0.4 to 1.0 | Continuous |
| **Geometric Tip Twist** | `twist_tip_deg` | -5.0° to 0.0° | Continuous |
| **Angle of Attack** | `angle_of_attack` | 0.0° to 15.0° | Continuous |
| **Max Camber** | `naca_m` | 0 to 6 | Integer (% chord) |
| **Max Camber Position** | `naca_p` | 2 to 7 | Integer (tenths of chord) |
| **Max Thickness** | `naca_t` | 9 to 24 | Integer (% chord) |

### Extracted Outputs

- C<sub>L</sub> — Lift Coefficient
- C<sub>D</sub> — Drag Coefficient

---

## Requirements

- **OS:** 64-bit Windows 10 / 11
- **CAD:** Autodesk Fusion 360 (`cad_script.py` registered as a Python Script/Add-In set to **Run on Startup**)
- **CFD:** ANSYS Workbench 18.2 (ANSYS Meshing + Fluent)
- **Python 3.x:**

```bash
pip install numpy pandas scipy
```
#### !! MAKE SURE Autodesk Fusion, ANSYS Workbench 18.2 are INSTALLED in YOUR DEVICE to run the pipeline !!
---

## Setup & Usage


### 1. Create the Baseline ANSYS Project
- clone the repo in the home directory of your machine
```bash
git clone https://github.com/mavp309/ML_Aero
```
- open 3.txt and download 3.wbpz from the given link, move it inside the project directory and unzip it there using ANSYS Workbench.

### 2. Generate the LHS Input Matrix (`X`)
If you wish to skip the X generation part, you may still run the pipeline on already existing 5000 points in aerodynamics_dataset/lhs_master_log.csv file.
```bash
python generate_X.py 600
```
you can replace 600 with any number according to the number of data pints required by you (no number passed defaults to 500).

Outputs `aerodynamics_dataset/lhs_master_log.csv`.

### 3. Configure Local Paths
1. Add `cad_script.py` to Fusion 360 (**Shift + S** → **Scripts and Add-Ins** → enable **Run on Startup**).
2. Update local paths in `master.py` and `aerodynamics_dataset/template1.wbjn`:
   - `Fusion360.exe` (search for "<input absolute path for FusionLaunch.exe in your machine>" in master.py)
   - `runwb2.exe` (if your machine has path same as "C:\Program Files\ANSYS Inc\v182\Framework\bin\Win64\runwb2.exe" no need of update)
3. Close Fusion 360 before starting the batch loop.

### 4. Run the Automated CAD → CFD Loop

```bash
python master.py
```

For each row in `lhs_master_log.csv`, `master.py` creates an isolated `run_XXX/` directory, writes `wing_config.json`, triggers Fusion 360 to export `wing_XXX.step`, and executes ANSYS Workbench headlessly to save the project and force report.

### 5. Populate Final C<sub>L</sub> and C<sub>D</sub> Values

```bash
python final_values_to_csv.py
```

Parses the Fluent force reports across completed runs and writes the converged C<sub>L</sub> and C<sub>D</sub> values into `aerodynamics_dataset/lhs_master_log.csv`.

---

## ANSYS Version Compatibility (2023–2026+)

To run on newer ANSYS releases:
1. Update the `runwb2.exe` path in `master.py` (e.g., `v182` → `v252`).
2. Update the Cortex process cleanup name (`cx182.exe` → version-specific `cxXXXX.exe`).
3. Open and re-save `baseline_template.wbpj` once in the newer Workbench GUI.
4. Run a 1-case test to verify `final_values_to_csv.py` parses the Fluent force report cleanly.
