#!/usr/bin/env python3
"""Differential-test marked Bend source fixtures and both production CLIs.

Usage: python3 tests/compare_algorithms.py BEND_SOURCE BEND_EXE YUGO_EXE
"""

import argparse
import json
import subprocess
import time
from pathlib import Path

from test_cli import reference

TECHNIQUE = ("None", "NakedSingle", "HiddenSingle", "LockedCandidates", "NakedPair")
SEEDS = (*range(40), 0xFFFFFFFE, 0xFFFFFFFF, 2463534242)
TARGETS = (0, 28, 32, 36, 81)


def run(engine, *args):
    p = subprocess.run([*engine, *args], text=True, capture_output=True, timeout=30)
    return p.returncode, p.stdout, p.stderr


def check_rating(bend, yugo, puzzle, expected=None):
    old, new = (run(engine, "rate", puzzle) for engine in (bend, yugo))
    assert old == new, (puzzle, old, new)
    if expected is not None:
        status, tech, steps, score = (expected[k] for k in ("status", "tech", "steps", "score"))
        difficulty = "Hard" if status == "guess" or score >= 60 else "Medium" if score >= 25 else "Easy"
        assert status in ("ok", "guess"), expected
        assert new == (0, f"Difficulty: {difficulty}\nMax technique: {TECHNIQUE[tech]}\n"
                          f"Steps: {steps}\nScore: {score}\n", ""), (puzzle, new, expected)


def check_minimal(puzzle):
    assert len(puzzle) == 81 and all(c in "0123456789" for c in puzzle), puzzle
    assert len(reference(puzzle)) == 1, puzzle
    for i, digit in enumerate(puzzle):
        if digit != "0":
            assert len(reference(puzzle[:i] + "0" + puzzle[i + 1:])) == 2, (puzzle, i)


def compare(bend, yugo, fixtures):
    exact_generation = ratings = trials = 0
    for fixture in fixtures:
        check_rating(bend, yugo, fixture["puzzle"], fixture["expected"])
        ratings += 1

    boundary = []
    for seed in SEEDS:
        for target in TARGETS:
            for symmetry in (False, True):
                argv = ["generate", "--seed", str(seed)]
                argv += ["--clues", str(target)] if target else ["--minimal"]
                if symmetry:
                    argv.append("--symmetry")
                old, new = (run(engine, *argv) for engine in (bend, yugo))
                trials += 1
                if old[0] == 4 or new[0] == 4:
                    # Bend's search fuel is implementation-dependent. This pinned
                    # reference exhausts fuel where the native Yugo search succeeds.
                    assert (seed, target, symmetry, old[0], new[0]) == (33, 0, False, 4, 0), (
                        argv, old, new
                    )
                    assert old[1] == "" and "fuel" in old[2] and new[2] == "", (argv, old, new)
                    check_minimal(new[1].strip())
                    boundary.append((seed, target, symmetry))
                    continue
                assert old[0] == 0 and new[0] == 0 and old[:2] == new[:2], (argv, old, new)
                # TargetUnmet is separately documented; also exercise applicable
                # successful warning output when comparing the production CLIs.
                assert old[2] == new[2], (argv, old, new)
                exact_generation += 1
                if seed < 20:
                    check_rating(bend, yugo, old[1].strip())
                    ratings += 1
    return exact_generation, trials, ratings, boundary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("bend_source", "bend_exe", "yugo_exe"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    fixture_file = args.bend_source / "qa/fixtures/technique/reference.json"
    fixtures = json.loads(fixture_file.read_text(encoding="utf-8"))
    bend = [str(args.bend_exe.resolve(strict=True)), "+RTS", "--threads", "1", "-RTS"]
    yugo = [str(args.yugo_exe.resolve(strict=True))]
    start = time.monotonic()
    generated, trials, ratings, boundary = compare(bend, yugo, fixtures)
    print(f"{generated}/{trials} exact generation results; {ratings} exact ratings "
          f"({len(fixtures)} targeted technique fixtures); {len(boundary)} fuel boundary "
          f"case(s) independently checked; {time.monotonic() - start:.2f}s")
    for seed, target, symmetry in boundary:
        print(f"  seed={seed}, target={target or 'minimal'}, symmetry={symmetry}: "
              "Bend exhausts fuel; Yugo completes with a unique, minimal puzzle")


if __name__ == "__main__":
    main()
