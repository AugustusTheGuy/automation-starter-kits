# cpp-puzzle-lab

A dependency-free C++20 puzzle lab in the style of competitive programming: a reusable contest library, seven original solved problems with stated constraints and complexity, and a local judge that checks outputs.

Built in December 2026 as a demonstration. It needs only a C++20 compiler and CMake 3.16+.

## Layout

| Path | What it is |
|---|---|
| [`include/puzzle/puzzle.hpp`](include/puzzle/puzzle.hpp) | Header-only library: fast I/O reader with overflow-checked integer parsing, RAII stream guard, checked arithmetic, binary search (`first_true` / `last_true`, lower/upper bound), two pointers, union-find, Fenwick tree, segment tree, graphs with BFS and Dijkstra, dynamic programming (0/1 knapsack, LIS, coin change). |
| [`problems/`](problems) | Seven solved problems, each a standalone stdin/stdout program. |
| [`testdata/`](testdata) | Input/expected-output pairs per problem, including edge cases and larger pseudo-random cases whose expected output was computed independently in Python (brute force and `bisect`). |
| [`judge/judge.cpp`](judge/judge.cpp) | Local judge: runs every binary on every `.in`, compares tokens with `.out`, enforces a 20 s timeout, reports the first differing token, exits non-zero on any failure. |
| [`tests/test_lib.cpp`](tests/test_lib.cpp) | Library unit tests, including boundary values (`INT_MIN`, `LLONG_MIN/MAX`), invalid input, and randomised cross-checks against brute force. |

## Problems

| Problem | Technique | Complexity |
|---|---|---|
| `maze_escape` | BFS on a grid graph | O(R·C) |
| `toll_route` | Dijkstra shortest path, non-negative tolls | O((n + m) log n) |
| `score_ranges` | Fenwick tree (range sums) + segment tree (range max) with point updates | O((n + q) log n) |
| `signal_groups` | Union-find with union by size and path halving | O((n + q) α(n)) |
| `vault_packing` | 0/1 knapsack DP | O(n·W) |
| `pair_budget` | Sort + two pointers, overflow-safe sum comparison | O(n log n) |
| `first_slot` | Binary search on a sorted array | O(n + q log n) |

Each source file states the problem, input format, constraints, complexity and notable edge cases.

## C++ techniques shown

- **Concepts**: `Integer`, `SignedInteger`, `IndexPredicate` constrain the templates for parsing and binary search.
- **RAII**: `StreamGuard` turns off stdio sync and restores the previous stream state in its destructor; the judge's `TempFile` deletes its temporary file when it goes out of scope. Containers own their memory, so there is no manual `new`/`delete`.
- **Move semantics**: the segment tree takes its input vector and operator by value and moves them into place.
- **Overflow and edge cases**: integer tokens are parsed by hand and rejected if they do not fit the target type; `checked_add` / `checked_mul` return `std::optional`; the binary-search midpoint is `lo + (hi - lo) / 2` and handles the extremes of the index type; empty inputs, `n = 0`, unreachable nodes, self-loops and parallel edges are covered by tests.
- **Input validation**: out-of-range indices and malformed tokens raise an exception; the programs print `input error: ...` and exit with code 2.

## Build and test

```bash
cd cpp-puzzle-lab
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure

# Same tests under AddressSanitizer + UndefinedBehaviorSanitizer
cmake -S . -B build-san -DCMAKE_BUILD_TYPE=Debug -DPUZZLE_SANITIZE=ON
cmake --build build-san -j
ctest --test-dir build-san --output-on-failure

# Run one solution by hand, or the judge directly
./build/toll_route < testdata/toll_route/01_sample.in
./build/puzzle_judge testdata build
```

## Results (Linux, GCC 14.2, CMake 3.31)

- Release build: no compiler warnings with `-Wall -Wextra -Wpedantic -Wconversion -Wshadow`. `ctest`: 2/2 passed — library unit tests (1,193 checks) and the local judge (32/32 input files passed across 7 problems).
- ASan + UBSan debug build: `ctest` 2/2 passed, no sanitizer reports.
