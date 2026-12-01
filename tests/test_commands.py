"""Check the public seven-command CLI without needing a second executable."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from test_cli import PUZZLE, SOLUTION, reference

binary = str(Path(sys.argv[1]).resolve(strict=True))


def run(*args, code=0, output=None, diagnostic=None):
    result = subprocess.run([binary, *map(str, args)], capture_output=True,
                            check=False, text=True, timeout=8)
    assert result.returncode == code, (args, result)
    if output is not None:
        assert result.stdout == output, (args, result.stdout)
    if diagnostic is not None:
        assert diagnostic in result.stderr, (args, result.stderr)
    return result


def main():
    run("solve", PUZZLE, output=SOLUTION + "\n")
    run("check", PUZZLE, output="valid\n")
    run("count", PUZZLE, output="1\n")
    run("count", "0" * 81, output="2\n")
    unsolved = "531" + PUZZLE[3:]
    run("count", unsolved, output="0\n")
    run("solve", unsolved, code=3, output="unsolved\n")
    run("rate", PUZZLE, output="Difficulty: Medium\nMax technique: NakedSingle\nSteps: 51\nScore: 51\n")
    run("check", "１" + "0"*80, code=2, output="invalid character\n")
    run("check", "err", code=2, output="invalid length\n")
    run("check", "11" + "0"*79, code=2, output="invalid row:0\n")
    run("check", "1" + "0"*8 + "1" + "0"*71, code=2, output="invalid col:0\n")
    run("check", "1" + "0"*9 + "1" + "0"*70, code=2, output="invalid box:0\n")
    run("rate", "0"*81, output="Difficulty: Hard\nMax technique: None\nSteps: 0\nScore: 0\n")
    run("generate", "--seed", 4294967296, code=1)
    run("generate", "--count", 0, code=1)
    run("generate", "--minimal", "--clues", 32, code=1)
    run("generate", "--clues", 32, "--difficulty", "easy", code=1)
    first = run("generate", "--seed", 42, "--clues", 32).stdout.strip()
    assert len(first) == 81 and sum(c != "0" for c in first) == 32
    assert len(reference(first)) == 1
    run("generate", "--seed", 42, "--clues", 32, output=first + "\n")
    wrapped = run("generate", "--seed", 4294967295, "--count", 2, "--clues", 81).stdout.splitlines()
    assert wrapped[1] == run("generate", "--seed", 0, "--clues", 81).stdout.strip()
    symmetry = run("generate", "--seed", 42, "--symmetry", "--clues", 32).stdout.strip()
    assert all((digit == "0") == (symmetry[80-i] == "0") for i, digit in enumerate(symmetry))
    assert len(reference(symmetry)) == 1
    run("bench", "--generate", 10)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        p = folder / "puzzles.txt"
        p.write_bytes(f"# heading\r\n\r\n{PUZZLE}\r\nX".encode())
        run("batch", p, "solve", output=f"3 solved:{SOLUTION}\n4 error:length\n")
        run("batch", p, "count", output="3 count:1\n4 error:length\n")
        run("bench", p, code=2)
        p.write_text(PUZZLE + "\n")
        assert run("bench", p).stdout.startswith("N=1 mode=cpu threads=1 ")
        run("batch", folder, "check", code=1)
        p.unlink()
        os.mkfifo(p)
        run("batch", p, "check", code=1)
        p.unlink()
        with p.open("wb") as stream:
            stream.truncate(16777217)
        run("bench", p, code=1, diagnostic="16 MiB")
    print("PASS: public seven-command smoke, option boundaries, seeded generation, and bounded file I/O")


if __name__ == "__main__":
    main()
