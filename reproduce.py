#!/usr/bin/env python3
"""Check the camera comparisons offline with Python 3.9+ and no dependencies.

Place Data_S1.zip, Data_S2.zip, Data_S3.zip and Data_S4.csv beside this file.
Run python3 reproduce.py. Inputs are read in place. No scene rendering is needed.
"""

import ast
import csv
import io
import math
import struct
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent


def rows(archive, name):
    return csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))


def array(archive, key, dtype, shape):
    """Read only the fixed-width, C-order NPY v1 layouts in these archives."""
    raw = archive.read(key + ".npy")
    if raw[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError(f"Unexpected NPY version for {key}")
    start = 10 + int.from_bytes(raw[8:10], "little")
    expected = {"descr": dtype, "shape": shape, "fortran_order": False}
    if ast.literal_eval(raw[10:start].decode("ascii").strip()) != expected:
        raise ValueError(f"Unexpected array layout for {key}")
    return raw[start:]


def labels(archive, key, count):
    data = array(archive, key, "<U6", (count,))
    return [s.decode("utf-32-le").rstrip("\0") for (s,) in struct.iter_unpack("24s", data)]


def visible(px, isolated, border):
    return px >= 64 and 2 * px >= isolated and border == 0


def region(frame, channel):
    return visible(frame[channel], frame[channel + 8], frame[channel + 16])


def initial():
    with ZipFile(ROOT / "Data_S1.zip") as z:
        cases = {r["id"]: r for r in rows(z, "cases.csv")}
        selected = sorted((int(r["sequence"]), r["id"]) for r in rows(z, "display.csv")
                          if r["selected"] == "1")
        passes, samples = Counter(), Counter()
        for r in rows(z, "sampled_masks.csv"):
            case, policy = r["id"], r["policy"]
            if cases[case]["split"] != "evaluation":
                continue
            ok = all(visible(int(r[c + "_px"]), int(r[c + "_iso"]), int(r[c + "_edge"]))
                     for c in (cases[case]["target_channel"], "patch"))
            samples[case, policy] += ok
            if r["frame"] == "97":
                passes[policy] += ok
    n = sum(r["split"] == "evaluation" for r in cases.values())
    print(f"S1 | {len(cases)} initial scenes: {len(cases)-n} development, {n} retrospective")
    print("Local pair at F97:", ", ".join(f"{p} {passes[p]}/{n}" for p in ("A", "B", "C", "D", "V2")))
    print("Four selected illustrations only | local pair visible at 8 Hz")
    for seq, case in selected:
        d, v = (samples[case, p] / 8 for p in ("D", "V2"))
        print(f"  {case} at {8 * seq - 4:2d} s | D {d:g} s, V2 {v:g} s")
    return set(cases)


def additional():
    with ZipFile(ROOT / "Data_S2.zip") as z:
        screen = list(rows(z, "screen.csv"))
        eligible = {r["id"] for r in screen if r["decision"] == "eligible"}
        channels = {r["id"]: int(r["tid"]) for r in rows(z, "cases.csv")}
        if set(channels) != eligible:
            raise ValueError("Screening and case codes disagree")
        passed = {p: set() for p in ("C", "repeat", "simple", "V2")}
        for case, tid in channels.items():
            with ZipFile(io.BytesIO(z.read(f"results/{case}_base.npz"))) as data:
                # Pinch scenes add a third-target rule to the nine common rules.
                size = 10 if "o97.npy" in data.namelist() else 9
                names = labels(data, "names", size)
                masks = array(data, "a", "<i8", (size, 64, 24))
                for p in passed:
                    # F97 is sample 32 at 8 Hz, with zero-based indexing.
                    offset = (names.index(p) * 64 + 32) * 24 * 8
                    frame = struct.unpack_from("<24q", masks, offset)
                    if region(frame, tid) and region(frame, 7):
                        passed[p].add(case)
    print(f"S2 | Holdout: {len(eligible)} eligible of {len(screen)} screened, fixed planner")
    print("Primary comparison: V2 versus C. Simple margin and repeat are controls.")
    for policy, ids in passed.items():
        print(f"  {policy:6} | {len(ids)}/{len(eligible)} at F97")
    simple, v2 = passed["simple"], passed["V2"]
    a, b = len(simple - v2), len(v2 - simple)
    # Exact two-sided McNemar test conditional on the discordant pairs.
    tail = sum(math.comb(a + b, i) for i in range(min(a, b) + 1))
    p = min(1.0, 2 * tail / 2**(a + b))
    print(f"Simple margin only {a}, V2 only {b} | exact McNemar p = {p:.3f}")
    return channels


def duration(channels):
    n = len(channels)
    with ZipFile(ROOT / "Data_S3.zip") as z, ZipFile(io.BytesIO(z.read("measured.npz"))) as data:
        ids = labels(data, "ids", n)
        if set(ids) != set(channels) or labels(data, "policies", 2) != ["simple", "V2"]:
            raise ValueError("Case codes or camera order disagree")
        frames = struct.iter_unpack("<29i", array(data, "values", "<i4", (n, 2, 192, 29)))
    print(f"S3 | Post hoc duration at 24 Hz in the same {n} additional cases")
    counts = [[0, 0], [0, 0]]
    for case in ids:
        for camera in range(2):
            for _ in range(192):
                f = next(frames)
                # Full worker, four components, designated body and local patch.
                if f[27] and not f[26] and f[24] >= 64 and 10 * f[24] >= 9 * f[25]:
                    if all(region(f, c) for c in (1, 2, 3, 4, channels[case], 7)):
                        counts[0][camera] += 1
                        counts[1][camera] += bool(f[28] and region(f, 6))
    for name, (a, b) in zip(("Worker and pair", "Also whole object"), counts):
        scale = 24 * n
        print(f"  {name} | margin {a / scale:.3f} s, V2 {b / scale:.3f} s, "
              f"gain {(b - a) / scale:.3f} s ({100 * (b - a) / a:.1f}%)")


def main():
    first = initial()
    holdout = additional()
    duration(holdout)
    with (ROOT / "Data_S4.csv").open(encoding="utf-8-sig", newline="") as file:
        records = list(csv.DictReader(file))
    if {r["case_id"] for r in records} != first | set(holdout):
        raise ValueError("Regeneration log and study case codes disagree")
    fields = ("scene_archive_byte_match", "v2_camera_match", "v2_f97_measurement_match")
    matches = sum(all(r[k] == "1" for k in fields) for r in records)
    print(f"S4 | {matches}/{len(records)} recorded matches on the original system")


if __name__ == "__main__":
    main()
