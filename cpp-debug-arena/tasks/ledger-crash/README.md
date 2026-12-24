# ledger-crash: a debugging task with an automatic grader

A self-contained task of the kind used to train and evaluate coding agents: a reproducible environment, instructions, a grader and a reference solution. Built in December 2026 as a demonstration.

| Path | What it is |
|---|---|
| [`instruction.md`](instruction.md) | What the agent is told. It describes the symptom, not the cause. |
| [`Dockerfile`](Dockerfile), [`environment/`](environment) | The broken program and its tools (GCC 14, gdb, sanitizers, Python 3). |
| [`tests/verify.py`](tests/verify.py) | The grader. It rebuilds the submission with ASan + UBSan and compares reports with an independent Python model on six logs, up to 40,000 accounts. |
| [`tests/rejected/`](tests/rejected) | Four plausible but wrong fixes that the grader must reject. |
| [`solution/`](solution) | The reference patch and a gdb script that shows the root cause. |

## The two defects

1. `by_name_` and `parent` hold pointers into a `std::vector`. When the vector grows, every stored pointer dangles. Depending on what reuses the memory, the program crashes, hangs or prints wrong totals. The fix is `std::deque`, whose `push_back` keeps pointers to elements valid.
2. The report's comparator returns `true` for equal balances. That is not a strict weak ordering, so `std::sort` may read out of bounds, and ties come out in the wrong order.

`solution/diagnose.gdb` on an unoptimized build shows the first account moving while the old address is still stored:

```text
1 account(s), first account at 0x4354a0
2 account(s), first account at 0x4355e0
3 account(s), first account at 0x435650
```

## Check that the task is sound

```bash
docker build -t ledger-crash .
docker run --rm --network none -v "$PWD":/task:ro ledger-crash bash /task/tests/check_task.sh
```

Result on 2026-12-23 (GCC 14, arm64):

```text
ok    unsolved: rejected (10 of 14 checks failed)
ok    comparator_only: rejected (8 of 14 checks failed)
ok    hardcoded_sample: rejected (10 of 14 checks failed)
ok    pointers_only: rejected (10 of 14 checks failed)
ok    reserve_only: rejected (4 of 14 checks failed)
ok    reference_solution: accepted (0 of 14 checks failed)
```

The failure counts for wrong fixes can vary between machines, because their behavior is undefined. The accept or reject result must not.

## Grade a submission

Mount `tests/` only after the agent has finished, so that it cannot read the grader:

```bash
docker run --rm --network none -v "$SUBMISSION":/app -v "$PWD/tests":/tests:ro ledger-crash python3 /tests/verify.py /app
```
