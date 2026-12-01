#!/usr/bin/env python3
"""Compare both native engines on identical inputs; standard-library Python only."""
import argparse
import hashlib
import json
import os
import platform
import random
import re
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from test_cli import DIGITS, PUZZLE, SOLUTION, UNITS, reference

BEND_REVISION = "5af37cd12f861f83bfede3c1910a1d980e8411ea"
HARD = "800000000003600000070090200050007000000045700000100030001000068008500010090000400"
UNSOLVABLE = "531" + PUZZLE[3:]
CONTRADICTION = "123456780" + "000000009" + "0" * 63
EMPTY = "0" * 81
MODES = ("solve", "check", "count", "rate")
SEED = 20261201
RATING_FIXTURES = [
    (PUZZLE, "Medium", "NakedSingle", 51, 51),
    ("000005601008100070000400000000900000005002700800000540000020103590000000080740090",
     "Hard", "HiddenSingle", 58, 78),
    ("300620000008740090000009006004000802050000740000400000700903000062000500009060400",
     "Hard", "LockedCandidates", 57, 80),
    ("200090500000000200015000080309010007000602000020000000030005000700800410050006890",
     "Hard", "NakedPair", 64, 109),
]


def call(engine, *argv):
    return subprocess.run([*engine, *argv], capture_output=True, text=True, timeout=120)


def output(p):
    # Bend IO.die emits an extra newline for an empty diagnostic.
    return p.returncode, p.stdout, "" if p.stderr == "\n" else p.stderr


def solution_is_valid(board, solved):
    return (len(solved) == 81 and
            all({solved[i] for i in unit} == DIGITS for unit in UNITS) and
            all(a in "0." or a == b for a, b in zip(board, solved, strict=True)))


def transformed(puzzle, rng):
    old = "123456789"
    digits = rng.sample(list(old), 9)
    remapped = puzzle.translate(str.maketrans(old, "".join(digits)))
    return remapped[::-1] if rng.randrange(2) else remapped


def check_cli(engines, path):
    rng = random.Random(SEED)
    puzzles = [PUZZLE, SOLUTION, HARD, UNSOLVABLE, CONTRADICTION, EMPTY, PUZZLE.replace("0", ".")]
    puzzles += [transformed(p, rng) for p in (PUZZLE, HARD, UNSOLVABLE) for _ in range(4)]
    invalid = ["", EMPTY[:-1], EMPTY + "0", "x" + EMPTY[1:], "１" + EMPTY[1:],
               " " + EMPTY[1:], "11" + EMPTY[2:], "1" + "0" * 71 + "1" + "0" * 8,
               "1" + "0" * 9 + "1" + "0" * 70]
    exact = semantic = 0
    for board in puzzles:
        answers = reference(board)
        for mode in MODES:
            pair = [call(engine, mode, board) for engine in engines]
            if mode == "solve" and len(answers) == 2:
                for result in pair:
                    assert result.returncode == 0 and not result.stderr, output(result)
                    assert solution_is_valid(board, result.stdout.strip()), output(result)
                semantic += 1
                continue
            assert output(pair[0]) == output(pair[1]), (mode, board, *map(output, pair))
            exact += 1
            if mode == "solve":
                assert output(pair[0]) == ((0, answers[0] + "\n", "") if answers else (3, "unsolved\n", ""))
            if mode == "count":
                assert output(pair[0]) == (0, f"{len(answers)}\n", "")
    for board, label, technique, steps, score in RATING_FIXTURES:
        expected = (0, f"Difficulty: {label}\nMax technique: {technique}\nSteps: {steps}\nScore: {score}\n", "")
        actual = [output(call(engine, "rate", board)) for engine in engines]
        assert actual == [expected, expected], (technique, actual)
        exact += 1
    for board in invalid:
        for mode in MODES:
            pair = [call(engine, mode, board) for engine in engines]
            assert pair[0].returncode == 2 and output(pair[0]) == output(pair[1]), (mode, board, *map(output, pair))
            exact += 1

    # Missing/unknown/repeated options are usage errors, not equivalent help text.
    for argv in [("nonexistent",), ("solve",), ("generate", "--seed", "4294967296"),
                 ("generate", "--clues", "82"), ("generate", "--seed", "1", "--seed", "2"),
                 ("generate", "--minimal", "--clues", "10"), ("bench", "--generate", "3")]:
        pair = [call(engine, *argv) for engine in engines]
        assert all(p.returncode == 1 and not p.stdout for p in pair), (argv, *map(output, pair))
        semantic += 1

    batch = path / "mixed.txt"
    batch.write_bytes(f"# comment\r\n\r\n{PUZZLE}\r\nbad\r\n{UNSOLVABLE}".encode())
    for mode in MODES:
        pair = [call(engine, "batch", str(batch), mode) for engine in engines]
        assert pair[0].returncode == 0 and output(pair[0]) == output(pair[1]), (mode, *map(output, pair))
        assert [line.split()[0] for line in pair[0].stdout.splitlines()] == ["3", "4", "5"]
        exact += 1
    for engine in engines:
        assert call(engine, "batch", str(path / "missing"), "solve").returncode == 1
        assert call(engine, "bench", str(batch)).returncode == 2
    semantic += 2
    big = path / "over-limit.txt"
    with big.open("wb") as f:
        f.truncate(16 * 1024 * 1024 + 1)
    for engine in engines:
        assert call(engine, "batch", str(big), "solve").returncode == 1
    semantic += 1
    for engine in engines:
        result = call(engine, "bench", "--generate", "1")
        assert result.returncode == 0 and re.search(r"\bN=1\b", result.stdout), output(result)
    semantic += 1

    # Generated boards need not match bit-for-bit if an engine intentionally
    # chooses a different seeded construction. Compare each against a third oracle.
    generated = []
    for flags, target, symmetric, minimal in [
        (("--clues", "32"), 32, False, False),
        (("--difficulty", "hard"), 28, False, False),
        (("--clues", "80", "--symmetry"), 80, True, False),
        (("--minimal",), None, False, True),
        (("--minimal", "--symmetry"), None, True, True),
    ]:
        args = ("generate", "--seed", "42", *flags)
        pair = [call(engine, *args) for engine in engines]
        for engine, result in zip(engines, pair, strict=True):
            assert result.returncode == 0, output(result)
            assert output(result) == output(call(engine, *args)), "not deterministic"
            board, = result.stdout.splitlines()
            assert re.fullmatch("[0-9]{81}", board), board
            answers = reference(board)
            assert len(answers) == 1 and solution_is_valid(board, answers[0]), board
            clues = sum(c != "0" for c in board)
            if symmetric:
                assert all((a == "0") == (b == "0") for a, b in zip(board, board[::-1], strict=True))
            if target is not None:
                assert clues >= target
                if clues != target:
                    assert f"TargetUnmet index=1 seed=42 target={target} reached={clues}" in result.stderr
                else:
                    assert not result.stderr, result.stderr
            if minimal:
                for i, c in enumerate(board):
                    if c == "0" or (symmetric and i > 40):
                        continue
                    trial = list(board)
                    trial[i] = "0"
                    if symmetric:
                        trial[80 - i] = "0"
                    assert len(reference("".join(trial))) == 2, (board, i)
        generated.append({"options": list(flags), "same_puzzle_bytes": pair[0].stdout == pair[1].stdout})
        semantic += 1
    wrap = [call(engine, "generate", "--seed", "4294967295", "--count", "3",
                 "--clues", "81") for engine in engines]
    for engine, result in zip(engines, wrap, strict=True):
        assert result.returncode == 0 and not result.stderr, output(result)
        boards = result.stdout.splitlines()
        assert len(boards) == 3 and all(solution_is_valid(board, board) for board in boards)
        for seed, board in zip(("4294967295", "0", "1"), boards, strict=True):
            assert output(call(engine, "generate", "--seed", seed, "--clues", "81")) == (0, board + "\n", "")
    generated.append({"options": ["--seed", "4294967295", "--count", "3", "--clues", "81"],
                      "same_puzzle_bytes": wrap[0].stdout == wrap[1].stdout})
    semantic += 1
    return {"exact_matches": exact, "semantic_matches": semantic, "generation": generated}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def host_info():
    info = {"system": platform.platform(), "python": platform.python_version()}
    if hasattr(os, "sched_getaffinity"):
        info["allowed_cpu_ids"] = sorted(os.sched_getaffinity(0))
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        model = re.search(r"^model name\s*:\s*(.+)$", cpuinfo.read_text(), re.M)
        if model:
            info["cpu_model"] = model[1]
    return info


def benchmark(engines, work, trials):
    rng = random.Random(SEED)
    workloads = {"easy": [transformed(PUZZLE, rng) for _ in range(1000)],
                 "hard": [transformed(HARD, rng) for _ in range(20)]}
    results = {}
    for label, puzzles in workloads.items():
        corpus = work / f"{label}.txt"
        corpus.write_text("\n".join(puzzles) + "\n", encoding="ascii")
        expected = []
        solved = {}
        for i, board in enumerate(puzzles, 1):
            if board not in solved:
                answers = reference(board)
                assert len(answers) == 1
                solved[board] = answers[0]
            expected.append(f"{i} solved:{solved[board]}")
        expected = "\n".join(expected) + "\n"
        for engine in engines:
            p = call(engine, "batch", str(corpus), "solve")
            assert output(p) == (0, expected, ""), (engine, label, p.returncode, p.stderr[:1024])
            b = call(engine, "bench", str(corpus))
            assert b.returncode == 0 and re.search(rf"\bN={len(puzzles)}\b", b.stdout), output(b)
        runs = [[], []]
        for trial in range(trials):
            for idx in ([0, 1] if trial % 2 == 0 else [1, 0]):
                t0 = time.perf_counter_ns()
                p = call(engines[idx], "batch", str(corpus), "solve")
                elapsed = (time.perf_counter_ns() - t0) / 1e6
                assert output(p) == (0, expected, ""), (engines[idx], label, output(p))
                runs[idx].append(elapsed)
        medians = [statistics.median(n) for n in runs]
        results[label] = {
            "puzzles": len(puzzles), "input_sha256": sha(corpus),
            "bend_wall_ms": runs[0], "yugo_wall_ms": runs[1],
            "bend_median_ms": medians[0], "yugo_median_ms": medians[1],
            "bend_div_yugo_median": medians[0] / medians[1],
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bend", type=Path, required=True)
    parser.add_argument("--yugo", type=Path, required=True)
    parser.add_argument("--bend-source", type=Path, help="Verify the reference checkout SHA")
    parser.add_argument("--trials", type=int, default=7)
    parser.add_argument("--output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--skip-bench", action="store_true")
    mode.add_argument("--bench-only", action="store_true",
                      help="Run timing and independent solve checks without the full CLI gate")
    args = parser.parse_args()
    if args.trials < 1:
        parser.error("--trials must be positive")
    bend, yugo = [p.resolve(strict=True) for p in [args.bend, args.yugo]]
    engines = [[str(bend), "+RTS", "--threads", "1", "-RTS"], [str(yugo)]]
    data = {"bend_reference_revision": BEND_REVISION, "bend_source_checked": bool(args.bend_source),
            "bend_binary_sha256": sha(bend), "yugo_binary_sha256": sha(yugo), "host": host_info(),
            "timing": "alternating native CLI batch solve; includes spawn, file read and output capture"}
    if args.bend_source:
        revision = subprocess.check_output(
            ["git", "-C", args.bend_source, "rev-parse", "HEAD"], text=True
        ).strip()
        if revision != BEND_REVISION:
            parser.error(f"Expected Bend {BEND_REVISION}, got {revision}")
    with tempfile.TemporaryDirectory() as work:
        if not args.bench_only:
            data["contracts"] = check_cli(engines, Path(work))
        if not args.skip_bench:
            data["benchmark"] = benchmark(engines, Path(work), args.trials)
    serialized = json.dumps(data, indent=2) + "\n"
    if args.output:
        args.output.write_text(serialized)
    print(serialized, end="")


if __name__ == "__main__":
    main()
