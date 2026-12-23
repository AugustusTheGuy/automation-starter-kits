# cpp-puzzle-lab

A dependency-free C++20 puzzle lab in the style of competitive programming: a reusable contest library, seven original solved problems with stated constraints and complexity, and a local judge.

Built in December 2026 as a demonstration. It needs a C++20 compiler (GCC or Clang), CMake 3.20+ and a POSIX system (Linux, macOS or WSL).

## Layout

| Path | What it is |
|---|---|
| [`include/puzzle/puzzle.hpp`](include/puzzle/puzzle.hpp) | Header-only library: token reader with overflow and range checks, stream guard, checked arithmetic, binary search (`first_true`, `last_true`), two pointers, union-find, Fenwick tree, segment tree, graphs with BFS and Dijkstra, dynamic programming (0/1 knapsack, LIS, coin change). |
| [`problems/`](problems) | Seven solved problems, each a standalone stdin/stdout program. |
| [`testdata/`](testdata) | `*.in` / `*.out` pairs, and `*.bad` malformed inputs that a solution must reject. |
| [`judge/judge.cpp`](judge/judge.cpp) | Local judge: runs every solution on every case with a time limit, compares output token by token, and reports the first difference, the exit code or the signal. |
| [`tests/`](tests) | Library unit tests, an independent solver for the expected outputs, a generator for maximum-size inputs, and tests of the judge. |

## Problems

| Problem | Technique | Time |
|---|---|---|
| `maze_escape` | BFS on an implicit grid graph | O(R·C) |
| `toll_route` | Dijkstra with lazy deletion, non-negative tolls | O((n + m) log m) |
| `score_ranges` | Fenwick tree (range sum) + segment tree (range max) with point updates | O(n + q log n) |
| `signal_groups` | Union-find with union by size and path halving | O((n + q) α(n)) |
| `vault_packing` | 0/1 knapsack DP | O(n·W) |
| `pair_budget` | Sort + two pointers | O(n log n) |
| `first_slot` | Binary search on a sorted array | O(n + q log n) |

Each source file states the problem, input format, constraints, complexity and notable edge cases.

## Design notes

- **Half-open binary search.** `first_true(lo, hi, pred)` searches `[lo, hi)` and returns `hi` when nothing matches, so an empty array needs no special case. The midpoint is `std::midpoint`; `lo + (hi - lo) / 2` overflows when the range spans more than half of the type.
- **Overflow is handled or excluded.** Input tokens that do not fit their type are rejected. `checked_add` and `checked_mul` return `std::optional`. Dijkstra and knapsack throw `std::overflow_error` only if the answer itself does not fit in 64 bits; an overflowing detour next to a shorter path is ignored.
- **The segment tree accepts non-commutative operations.** The left and right parts of a query are accumulated separately. The tests use string concatenation, which fails if any part is combined in the wrong order.
- **Constraints are enforced.** Every solution checks its stated limits and rejects trailing tokens. On malformed input it prints `input error: ...` to stderr and exits with code 2; a streaming solution may already have printed answers for the valid part.
- **The judge does not use a shell.** It starts programs with `fork`/`exec`, so paths need no quoting and no `timeout` command is needed (macOS has none). Output goes to unlinked temporary files, so parallel runs cannot collide.

## Build and test

```bash
cd cpp-puzzle-lab
cmake -S . -B build
cmake --build build -j
ctest --test-dir build --output-on-failure

# Same tests under AddressSanitizer + UndefinedBehaviorSanitizer
cmake -S . -B build-san -DCMAKE_BUILD_TYPE=Debug -DPUZZLE_SANITIZE=ON
cmake --build build-san -j
ctest --test-dir build-san --output-on-failure

# Run one solution by hand, or the judge directly (optional third argument: time limit in seconds)
./build/toll_route < testdata/toll_route/01_sample.in
./build/puzzle_judge testdata build
```

Add `-DCMAKE_CXX_COMPILER=clang++` to choose the compiler. Warnings are errors (`-Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow`); if a newer compiler adds a warning, `-DPUZZLE_WERROR=OFF` turns that off.

## What the tests check

| `ctest` name | Check |
|---|---|
| `library_unit_tests` | Boundary values, invalid arguments, and comparison with brute force: every pair of 8-bit values for checked arithmetic, every range for tree sizes 0–20, random graphs against Bellman-Ford, and DP against all subsets. |
| `expected_outputs_confirmed` | Solves every `*.in` again with a direct method that shares no code with the library, and compares with `*.out`. |
| `judge_self_test` | The judge must fail a wrong, short or long answer, a crash, a hang, a missing program or expected output, and accepted malformed input. |
| `solutions` | Every solution on every case in `testdata/`. |
| `make_limit_cases`, `solutions_at_limits` | Every solution at its maximum constraints, with expected answers known from how the input is built. |

## Results (Linux, 2026-12-23, CMake 3.28)

- GCC 13.3 and Clang 18.1, release and ASan + UBSan builds: no warnings, `ctest` 6/6 in all four.
- Unit tests: 11,657 checks. Judge: 64/64 cases (34 with expected output, 30 malformed).
- Maximum-size inputs in the GCC release build on a 2-core VM: every solution under 100 ms.
- The same `ctest` run also passes with CMake 3.20.5, with libc++, and with `-D_GLIBCXX_DEBUG`.
