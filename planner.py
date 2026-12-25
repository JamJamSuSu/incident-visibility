#!/usr/bin/env python3
"""Rank fixed cameras using the V2 search poses. Python 3.9+, standard library.

Run python3 planner.py for an illustrative self-test or
python3 planner.py Data_S1.zip C04-01 to score a recorded case.
Inputs are three approach poses (2.00, 2.75, 3.25 s) and an auxiliary closure
pose. This step neither renders the scene nor reads encounter outcomes.
"""

import argparse
import csv
import io
from zipfile import ZipFile


REGIONS = ("head", "torso", "left_boot", "right_boot", "other_target", "object", "patch")
POSES = ("t200", "t275", "t325", "proxy")


def pose_terms(frame, target):
    """Return pair utility, worker coverage and two pass flags for one pose.

    The 24 counts are three blocks of eight: visible pixels, isolated pixels,
    and isolated pixels touching the border. Slot 0 of each block is unused.
    Slots 1–7 follow REGIONS. The designated body channel is numbered 1–5.
    """
    if len(frame) != 24 or target not in range(1, 6):
        raise ValueError("Expected 24 counts and a body channel from 1 to 5")

    def coverage(i):
        return 0.0 if frame[i + 16] else frame[i] / max(frame[i + 8], 1)

    def margin(i):
        return min(2 * coverage(i), frame[i] / 64)

    def passes(i):
        visible, isolated, edge = frame[i], frame[i + 8], frame[i + 16]
        return visible >= 64 and visible >= 0.5 * isolated and isolated > 0 and edge == 0

    pair = min(margin(target), margin(7), 1.5) / 1.5
    context = min(coverage(1), coverage(2), max(coverage(3), coverage(4)))
    worker_ok = passes(1) and passes(2) and (passes(3) or passes(4))
    return pair, context, worker_ok, passes(target) and passes(7)


def score(poses, target):
    """Compute the V2 score of one camera from four 640 × 360 mask records."""
    if len(poses) != 4:
        raise ValueError("Expected three approach poses and one closure pose")
    pair, context, worker_ok, pair_ok = zip(*(pose_terms(f, target) for f in poses))
    mean_pair = (pair[0] + pair[1] + pair[2]) / 3
    approach = 0.55 * mean_pair + 0.20 * min(pair[:3]) + 0.25 * pair[2]
    mean_context = (context[0] + context[1] + context[2] + context[3]) / 4
    return (1.00 * (pair_ok[3] and worker_ok[3]) + 0.40 * worker_ok[3]
            + 0.63 * pair[3] + 0.23 * approach + 0.10 * mean_context
            + 0.04 * context[3])


def choose(cameras, target, original_flags):
    """Return the zero-based winner, scores and eligibility in candidate order.

    The first 36 candidates inherit Policy D eligibility. The other 240 must
    clear the head and torso minima in all three approach poses. Ties go to
    the first eligible maximum. If none qualify, rank all 276 candidates.
    """
    if len(cameras) != 276 or len(original_flags) != 36:
        raise ValueError("Expected 276 candidates and 36 Policy D flags")
    scores = [score(poses, target) for poses in cameras]
    eligible = list(original_flags) + [
        all(f[1] > 24 and f[2] > 48 for f in poses[:3]) for poses in cameras[36:]
    ]
    valid = [i for i, ok in enumerate(eligible) if ok]
    winner = max(valid or range(len(scores)), key=scores.__getitem__)
    return winner, scores, eligible


def replay(archive, case):
    """Read search inputs from Data S1 without using saved scores or choices."""
    def records(z, name):
        with z.open(name) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream):
                if row["id"] == case:
                    yield row

    with ZipFile(archive) as z:
        info = next(records(z, "cases.csv"), None)
        if info is None:
            raise ValueError(f"Unknown initial case {case}")
        target = REGIONS.index(info["target_channel"]) + 1
        grid = {}
        for row in records(z, "search_masks.csv"):
            if row["policy"] not in ("D", "V2"):
                continue
            key = row["policy"], int(row["idx"]), row["pose"]
            if key in grid:
                raise ValueError(f"Duplicate search mask {key}")
            # Reinsert the three unused slots omitted from the public CSV.
            frame = []
            for suffix in ("_px", "_iso", "_edge"):
                frame.append(0)
                frame.extend(int(row[r + suffix]) for r in REGIONS)
            grid[key] = frame

    # Policy D uses the original 320 × 180 masks for its approach screen.
    flags = [all(grid["D", i, p][1] > 6 and grid["D", i, p][2] > 12
                 for p in POSES[:3]) for i in range(36)]
    cameras = [[grid["V2", i, p] for p in POSES] for i in range(276)]
    return choose(cameras, target, flags)


def self_test():
    """Synthetic counts test occlusion, the eligibility filter, ties and fallback."""
    visible = [0] + [96] * 7 + [0] + [128] * 7 + [0] * 8
    blocked = visible.copy()
    blocked[7] = 0
    clear = [visible] * 4
    occluded = [visible] * 3 + [blocked]
    winner, scores, flags = choose([clear, occluded] + [clear] * 274, 5,
                                    [False, True] + [False] * 34)
    if winner != 36 or flags[0] or scores[0] <= scores[1]:
        raise RuntimeError("Closure or eligibility test failed")
    if choose([[[0] * 24] * 4] * 276, 5, [False] * 36)[0] != 0:
        raise RuntimeError("Fallback tie test failed")
    print("Synthetic V2 checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", help="Data_S1.zip")
    parser.add_argument("case", nargs="?", default="C04-01", help="Initial case code")
    args = parser.parse_args()
    if args.archive:
        winner, scores, flags = replay(args.archive, args.case)
        print(f"{args.case} | eligible {sum(flags)}/276 | candidate {winner} | score {scores[winner]:.12g}")
    else:
        self_test()
