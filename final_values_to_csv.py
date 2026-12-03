#!/usr/bin/env python3
"""
fill_master_log.py - Fill the C_L and C_D columns of lhs_master_log.csv with the
final values from each Ansys Fluent run, and save the result as a NEW csv.

Inputs
    <BASE>/lhs_master_log.csv     (run_id, aspect_ratio, ..., C_L, C_D)
    <BASE>/run_{run_id}/simulation_{run_id}_files/dp0/FFF/Fluent/drag-rfile.out
    <BASE>/run_{run_id}/simulation_{run_id}_files/dp0/FFF/Fluent/lift-rfile.out

In each .out file the last data line looks like   {iter} {val}  -> only {val} is used.

Output
    <OUTPUT_DIR>/lhs_master_log_filled.csv   (same columns as the log, C_L and C_D filled)
    OUTPUT_DIR defaults to the ML_Pro folder (not the aerodynamics_data folder).
    Only COMPLETE rows are written: the run folder must exist, both final values
    (C_L and C_D) must be read, and every column in the row must be filled.
    Any run without full data is left out entirely (its run_id is not written).
    The original lhs_master_log.csv is never modified.

Usage
    python fill_master_log.py
    python fill_master_log.py --base "~/ML_Pro/aerodynamics_dataset"
    python fill_master_log.py -o results.csv
"""

import argparse
import csv
import re
import sys
from pathlib import Path

DEFAULT_BASE = Path(r"~/ML_Pro/aerodynamics_dataset")
OUTPUT_DIR = Path(r"~/ML_Pro")      # where the new CSV is written
OUTPUT_NAME = "lhs_master_log_filled.csv"
MASTER_LOG = "lhs_master_log.csv"
DRAG_FILE = "drag-rfile.out"
LIFT_FILE = "lift-rfile.out"

ENCODINGS = ("utf-8-sig", "utf-16", "cp1252", "latin-1")
NUMBER = re.compile(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$|^[-+]?(nan|inf)$", re.I)
RUN_DIR = re.compile(r"^run_(\d+)$", re.I)


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ENCODINGS:
        try:
            return raw.decode(enc)
        except UnicodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def final_value(path: Path) -> str:
    """Return {val} from the last '{iter} {val}' line of a Fluent report file."""
    for line in reversed(read_text(path).splitlines()):
        toks = line.replace("(", " ").replace(")", " ").split()
        if len(toks) >= 2 and all(NUMBER.match(t) for t in toks):
            return toks[1]
    raise ValueError("no '{iter} {val}' data line found")


def fluent_dir_for(run_id: int, run_path: Path):
    expected = run_path / f"simulation_{run_id}_files" / "dp0" / "FFF" / "Fluent"
    if expected.is_dir():
        return expected
    matches = sorted(run_path.glob("simulation_*_files/dp0/FFF/Fluent"))  # fallback
    return matches[0] if matches else None


def main():
    ap = argparse.ArgumentParser(description="Fill C_L / C_D in the master log from Fluent runs.")
    ap.add_argument("--base", default=str(DEFAULT_BASE),
                    help=f"Folder with the master log and run_<id> folders (default: {DEFAULT_BASE})")
    ap.add_argument("--log", default=MASTER_LOG, help="Master log file name inside --base")
    ap.add_argument("-o", "--output", default=None,
                    help=f"Output CSV (default: {OUTPUT_DIR / OUTPUT_NAME})")
    ap.add_argument("--cl-col", default="C_L", help="Name of the lift column (default C_L)")
    ap.add_argument("--cd-col", default="C_D", help="Name of the drag column (default C_D)")
    args = ap.parse_args()

    base = Path(args.base)
    log_path = base / args.log
    if not log_path.is_file():
        sys.exit(f"Master log not found: {log_path}")
    out_path = Path(args.output) if args.output else OUTPUT_DIR / OUTPUT_NAME
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.resolve() == log_path.resolve():
        sys.exit("Output path equals the master log - choose a different -o name.")

    # Map run number -> folder (also handles zero-padded names like run_007)
    run_dirs = {int(m.group(1)): p for p in base.iterdir()
                if p.is_dir() and (m := RUN_DIR.match(p.name))}

    with log_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        rows = list(reader)

    for col in ("run_id", args.cl_col, args.cd_col):
        if col not in fields:
            sys.exit(f"Column '{col}' not found in {log_path.name}. Columns: {fields}")

    kept, not_generated, incomplete = [], 0, 0
    for row in rows:
        try:
            run_id = int(float(row["run_id"]))
        except ValueError:
            print(f"Skipping row with invalid run_id: {row['run_id']!r}")
            continue

        run_path = run_dirs.get(run_id)
        if run_path is None:                 # run was never generated
            not_generated += 1
            continue
        fdir = fluent_dir_for(run_id, run_path)

        if fdir is None:
            print(f"run_{run_id}: Fluent folder not found - row left out")
            incomplete += 1
            continue

        for col, fname in ((args.cd_col, DRAG_FILE), (args.cl_col, LIFT_FILE)):
            try:
                row[col] = final_value(fdir / fname)
            except FileNotFoundError:
                print(f"run_{run_id}: missing {fname}")
            except Exception as exc:
                print(f"run_{run_id}: {fname}: {exc}")

        blanks = [k for k in fields if (row.get(k) or "").strip() == ""]
        if blanks:
            print(f"run_{run_id}: incomplete ({', '.join(blanks)} empty) - row left out")
            incomplete += 1
            continue
        kept.append(row)

    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(kept)

    print(f"\n{len(rows)} rows in log")
    print(f"  {not_generated} left out (run folder does not exist)")
    print(f"  {incomplete} left out (missing data)")
    print(f"  {len(kept)} complete rows written")
    print(f"Wrote {out_path.resolve()}")


if __name__ == "__main__":
    main()
