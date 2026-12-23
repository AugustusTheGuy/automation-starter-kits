"""Grader. Usage: python3 verify.py [/app]. Prints one line per check; exit 0 only if all pass.

It rebuilds the submitted sources with sanitizers and compares the output with an independent
model on generated logs, so a program that only handles customer.log does not pass.
"""
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

app = Path(sys.argv[1] if len(sys.argv) > 1 else "/app").resolve()
work = Path(tempfile.mkdtemp())
ENV = {**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "UBSAN_OPTIONS": "halt_on_error=1"}


def expected(log: str) -> str:
    balance, parent = {}, {}
    for line in log.splitlines():
        op, name, *rest = line.split()
        if op == "OPEN":
            balance[name], parent[name] = 0, rest[0] if rest else None
        else:
            while name is not None:
                balance[name] += int(rest[0])
                name = parent[name]
    return "".join(f"{n} {b}\n" for n, b in sorted(balance.items(), key=lambda kv: (-kv[1], kv[0])))


def generated(seed: int, accounts: int, posts: int, amounts: int) -> str:
    r = random.Random(seed)
    names = [f"a{i}" for i in range(accounts)]
    r.shuffle(names)
    # Parents come from the most recent accounts or the first few, which gives both depth and fan-out.
    lines = [f"OPEN {names[0]}"]
    for i in range(1, accounts):
        p = r.choice([None, names[r.randrange(min(i, 5))], names[max(0, i - r.randint(1, 3))]])
        lines.append(f"OPEN {names[i]}" + (f" {p}" if p else ""))
        if r.random() < 0.3:  # postings between openings
            lines.append(f"POST {names[r.randrange(i + 1)]} {r.randint(-amounts, amounts)}")
    lines += [f"POST {r.choice(names)} {r.randint(-amounts, amounts)}" for _ in range(posts)]
    return "\n".join(lines) + "\n"


CASES = {
    "one account": "OPEN a\nPOST a 5\n",
    "customer log": (Path(__file__).parent / "customer.log").read_text(),
    "all balances equal": "".join(f"OPEN n{i:03d}\n" for i in reversed(range(200))),
    "many ties": generated(1, 300, 200, 1),
    "deep and wide tree": generated(2, 2_000, 4_000, 10**12),
    "large log": generated(3, 40_000, 20_000, 1_000),
}


def check(exe: Path, log: str) -> str | None:
    path = work / "case.log"
    path.write_text(log)
    try:
        p = subprocess.run([exe, path], capture_output=True, text=True, timeout=10, env=ENV)
    except subprocess.TimeoutExpired:
        return "timed out"
    report = next((l for l in p.stderr.splitlines() if "ERROR: AddressSanitizer" in l or "runtime error" in l), "")
    if p.returncode or report:
        return report or f"exit code {p.returncode}: {p.stderr.strip()[:120]}"
    return None if p.stdout == expected(log) else "wrong report"


def main() -> int:
    failed = 0

    def result(name: str, problem: str | None):
        nonlocal failed
        failed += problem is not None
        print(f"{'FAIL' if problem else 'ok  '} {name}" + (f": {problem}" if problem else ""))

    built = subprocess.run(["make", "-B"], cwd=app, capture_output=True, text=True)
    result("make builds ledger", None if built.returncode == 0 and (app / "ledger").exists() else built.stderr[-300:] or "no binary")
    sources = sorted(app.glob("*.cpp"))
    san = subprocess.run(["g++", "-std=c++20", "-g", "-O1", "-D_GLIBCXX_ASSERTIONS", "-fsanitize=address,undefined",
                          "-fno-sanitize-recover=all", "-o", work / "san", *sources], cwd=app, capture_output=True, text=True)
    result("sanitizer build", None if san.returncode == 0 else san.stderr[-300:])
    if failed:
        return 1
    for name, log in CASES.items():
        result(f"{name} (sanitizers)", check(work / "san", log))
        result(f"{name} (release)", check(app / "ledger", log))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
