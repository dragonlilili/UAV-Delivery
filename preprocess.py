"""Rebuild the offline 1 Hz table from the de-identified UAV-Delivery CSVs.
Python 3.10+ and NumPy + pandas. No network, model weights or private data needed.
"""
import argparse
from pathlib import Path
import tempfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
KEY = "mission_id"
XYZ = ["x_m", "y_m", "z_m"]
MEASURES = ["ground_speed_mps", "vertical_speed_mps", "course_deg",
            "soc_pct", "voltage_v", "current_a"]
FIELDS = [KEY, "time_s", *XYZ, *MEASURES, "flight_status"]
DERIVED = ["vx_mps", "vy_mps", "vz_mps", "ax_mps2", "ay_mps2", "az_mps2",
           "course_sin", "course_cos", "turn_rate_radps", "observed", "course_imputed"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_tables(root):
    missions = pd.read_csv(root/"data/missions.csv", dtype={KEY: str})
    raw = pd.read_csv(root/"data/trajectories.csv", dtype={KEY: str},
                      float_precision="round_trip")[FIELDS]
    require(missions[KEY].is_unique and missions[KEY].notna().all(), "Invalid mission IDs")
    require(not raw.isna().any().any(), "Empty raw cell")
    require(np.isfinite(raw[["time_s", *XYZ, *MEASURES]].to_numpy()).all(),
            "Nonfinite measurement")
    require(not raw.duplicated([KEY, "time_s"]).any(), "Duplicate timestamp in a mission")
    require(raw.time_s.mod(1).eq(0).all(), "Expected integral relative seconds")
    require(set(raw[KEY]) == set(missions[KEY]), "Mission and telemetry keys differ")
    splits = {}
    for split in ("train", "val", "test"):
        ids = (root/"splits"/(split+".txt")).read_text(encoding="utf-8-sig").splitlines()
        require(ids and all(ids), "Missing ID in " + split)
        splits[split] = ids
    order = [mid for ids in splits.values() for mid in ids]
    require(len(order) == len(set(order)) and set(order) == set(missions[KEY]),
            "Splits must cover every mission exactly once")
    raw = raw.sort_values([KEY, "time_s"]).reset_index(drop=True)
    return raw, missions.set_index(KEY), splits


def difference(v, angle=False):
    d = np.diff(v)
    if angle:
        d = (d + np.pi) % (2 * np.pi) - np.pi
    # The original benchmark copies the first available difference to time zero.
    return np.r_[d[0], d].astype(np.float32)


def resample(mid, t, values, status, duration):
    require(len(t) > 1 and t[0] == 0 and t[-1] == duration and (np.diff(t) > 0).all(),
            "Check time order, origin or duration for " + mid)
    grid = np.arange(int(t[-1]) + 1, dtype=np.int64)
    observed = np.zeros(len(grid), dtype=np.uint8)
    observed[t] = 1
    out = {KEY: np.repeat(mid, len(grid)), "time_s": grid}
    for key in XYZ:
        out[key] = np.interp(grid, t, values[key])
    for key in MEASURES:
        if key == "course_deg":
            # Keep the legacy course convention explicit. The raw CSV is untouched.
            valid = ~np.isin(values[key], [99.9, 999.0])
            require(valid.any(), "No valid course for " + mid)
            out[key] = np.interp(grid, t[valid], values[key][valid]).astype(np.float32)
            flag = np.ones(len(grid), dtype=np.uint8)
            flag[t[valid]] = 0
            out["course_imputed"] = flag
        else:
            out[key] = np.interp(grid, t, values[key]).astype(np.float32)
    out["observed"] = observed
    out["flight_status"] = status[np.searchsorted(t, grid, side="right") - 1]
    theta = np.deg2rad(out["course_deg"])
    out["course_sin"], out["course_cos"] = np.sin(theta), np.cos(theta)
    out["vx_mps"] = out["ground_speed_mps"] * out["course_sin"]
    out["vy_mps"] = out["ground_speed_mps"] * out["course_cos"]
    out["vz_mps"] = out["vertical_speed_mps"]
    for axis in "xyz":
        out["a"+axis+"_mps2"] = difference(out["v"+axis+"_mps"])
    out["turn_rate_radps"] = difference(theta, angle=True)
    return out


def build(root, out_path, force=False):
    for src in ["data/trajectories.csv", "data/missions.csv",
                "splits/train.txt", "splits/val.txt", "splits/test.txt"]:
        require(out_path.resolve() != (root/src).resolve(), "Cannot overwrite input data")
    if out_path.exists() and not force:
        raise FileExistsError(f"{out_path} exists. Use --force to replace the generated table.")
    raw, missions, splits = load_tables(root)
    groups = raw.groupby(KEY, sort=False).indices
    values = {k: raw[k].to_numpy(dtype=np.float64) for k in XYZ + MEASURES}
    seconds = raw.time_s.to_numpy(dtype=np.int64)
    status = raw.flight_status.to_numpy()
    out_path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=out_path.parent, delete=False, suffix=".tmp") as f:
        tmp = Path(f.name)
    total = measured = 0
    try:
        for split, ids in splits.items():
            parts = {k: [] for k in FIELDS + DERIVED}
            windows = 0
            for mid in ids:
                ix = groups[mid]
                result = resample(mid, seconds[ix], {k: v[ix] for k, v in values.items()},
                                  status[ix], missions.loc[mid, "duration_s"])
                windows += max(0, len(result["time_s"]) - 39)
                for col in parts:
                    parts[col].append(result[col])
            table = pd.DataFrame({key: np.concatenate(v) for key, v in parts.items()})
            require(not table.isna().any().any(), "Incomplete output")
            table.to_csv(tmp, mode="a", index=False, header=(total == 0), lineterminator="\n")
            count = int(table.observed.sum())
            measured += count
            total += len(table)
            print(f"{split}: {len(ids):,} missions, {count:,} observations, "
                  f"{len(table):,} grid points, {windows:,} 10+30 windows")
        require(measured == len(raw), "Raw observation count mismatch")
        tmp.replace(out_path)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"Saved {total:,} rows ({total-measured:,} interpolated) to {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Folder containing data/ and splits/")
    parser.add_argument("--output", type=Path, help="Default: ROOT/data/trajectories_1hz.csv")
    parser.add_argument("--force", action="store_true", help="Replace an existing generated CSV")
    args = parser.parse_args()
    build(args.root, args.output or args.root/"data/trajectories_1hz.csv", args.force)

