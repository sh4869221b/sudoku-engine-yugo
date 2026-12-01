"""Integration tests for the Sudoku CLI with an independent reference solver."""
import argparse
import random
import subprocess
from pathlib import Path

PUZZLE = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
SOLUTION = "534678912672195348198342567859761423426853791713924856961537284287419635345286179"
DIGITS = set("123456789")
UNITS = (
    [tuple(r * 9 + c for c in range(9)) for r in range(9)]
    + [tuple(r * 9 + c for r in range(9)) for c in range(9)]
    + [tuple((i + r) * 9 + j + c for r in range(3) for c in range(3))
       for i in (0, 3, 6) for j in (0, 3, 6)]
)
PEERS = [set().union(*(unit for unit in UNITS if i in unit)) - {i} for i in range(81)]


def reference(puzzle):
    board = list(puzzle)
    answers = []

    def visit():
        empties = [(DIGITS - {board[p] for p in PEERS[i]}, i)
                   for i, digit in enumerate(board) if digit in ".0"]
        if not empties:
            answers.append("".join(board))
            return
        choices, index = min(empties, key=lambda entry: len(entry[0]))
        for digit in sorted(choices):
            board[index] = digit
            visit()
            board[index] = "0"
            if len(answers) == 2:
                return

    visit()
    return answers


def test(binary):
    def check(puzzle, status, solution=None, diagnostic=None):
        cp = subprocess.run([binary], input=puzzle, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=False, timeout=8)
        assert cp.returncode == status, (puzzle, status, cp.returncode, cp.stderr)
        if solution is None:
            assert not cp.stdout, cp.stdout
            assert diagnostic in cp.stderr, cp.stderr
        else:
            assert cp.stdout.splitlines() == [solution[i:i+9] for i in range(0, 81, 9)]
            assert not cp.stderr, cp.stderr
            assert all({solution[i] for i in unit} == DIGITS for unit in UNITS)
            cells = "".join(puzzle.split())
            assert all(a in "0." or a == b for a, b in zip(cells, solution, strict=True))

    check(PUZZLE, 0, SOLUTION)
    check(SOLUTION, 0, SOLUTION)
    formatted = " \r\n".join(PUZZLE[i:i+9].replace("0", ".") for i in range(0, 81, 9))
    check(formatted + "\t\n", 0, SOLUTION)
    for value in ("", PUZZLE[:-1], PUZZLE + "0"):
        check(value, 2, diagnostic="exactly 81")
    for value in ("X", "１"):
        check(value + PUZZLE[1:], 2, diagnostic="ASCII")
    for a, b in ((0, 8), (0, 72), (0, 20)):
        board = ["0"] * 81
        board[a] = board[b] = "1"
        check("".join(board), 2, diagnostic="duplicate")
    check(" " * 4097, 1, diagnostic="limit")
    no_solution = "531" + PUZZLE[3:]
    assert reference(no_solution) == []
    check(no_solution, 3, diagnostic="no solution")
    check("0" * 81, 4, diagnostic="multiple solutions")

    rng = random.Random(20261201)
    counts = [0, 0, 0]
    for case in range(80):
        # Sample consistent givens from independent complete grids.
        symbols = list("123456789")
        rng.shuffle(symbols)
        remap = str.maketrans("123456789", "".join(symbols))
        givens = set(rng.sample(range(81), 20 + case % 45))
        board = "".join(digit if i in givens else "0"
                        for i, digit in enumerate(SOLUTION.translate(remap)))
        answers = reference(board)
        counts[len(answers)] += 1
        if len(answers) == 1:
            check(board, 0, answers[0])
        else:
            check(board, 4, diagnostic="multiple solutions")
    assert counts[1] and counts[2], counts
    print(f"PASS: 14 fixed CLI cases + 80 reference comparisons ({counts[1]} unique, {counts[2]} multiple)")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("binary", type=Path)
    test(str(cli.parse_args().binary.resolve(strict=True)))
