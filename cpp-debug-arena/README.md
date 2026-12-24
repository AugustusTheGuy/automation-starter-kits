# cpp-debug-arena

A dependency-free C++20 debugging arena: five small programs with seeded, documented bugs, each with a corrected version and tests. Sanitizer builds (ASan + UBSan, and TSan for the race) check that the fixed versions are clean and that each seeded bug is actually caught.

Built in December 2026 as a demonstration. It needs only GCC or Clang with C++20 and CMake 3.20+.

## Cases

| # | Bug | Seeded defect | Fix | How it is diagnosed |
|---|---|---|---|---|
| 01 | Off-by-one | `for (i = 0; i <= a.size(); ++i)` reads `a[n]` | Loop while `i < a.size()` | ASan reports `heap-buffer-overflow` in `sum`, 0 bytes after the vector's buffer. |
| 02 | Iterator invalidation | `v.erase(it)` inside a loop that then does `++it` | `it = v.erase(it);` else `++it;` (or `std::erase_if`) | ASan reports `heap-buffer-overflow` in `remove_negatives`: after the last element is erased, `++it` steps over `end()` and the loop runs on. The element shifted into the erased place is also skipped. |
| 03 | Signed overflow | `(lo + hi) / 2` overflows `int` near `INT_MAX` | `std::midpoint(lo, hi)` | UBSan prints `runtime error: signed integer overflow`. The plain build compiles the buggy version with `-fwrapv`, which defines overflow as wrap-around, so the wrong midpoint is reproducible. |
| 04 | Dangling reference | Returning `const std::string&` to a local variable | Return the string by value | Both compilers warn (`-Wreturn-local-addr` in GCC, `-Wreturn-stack-address` in Clang). At run time GCC returns a null reference, which UBSan reports; Clang returns the dead stack slot, which ASan reports as `stack-use-after-scope`. |
| 05 | Data race | Plain `long counter` incremented by several threads | `std::atomic<long>` with `fetch_add` | TSan reports `ThreadSanitizer: data race` at the increment. Without TSan the total is usually too small, but a correct total would not prove that the race is absent. |

Each case lives in [`cases/`](cases) as `buggy.cpp` and `fixed.cpp`. Both are compiled with the same checks, [`tests/test_case.cpp`](tests/test_case.cpp).

## Build and test

```bash
cd cpp-debug-arena

# Plain build: 5 fixed versions + a check that the overflow bug gives a wrong answer
cmake -S . -B build
cmake --build build -j
ctest --test-dir build --output-on-failure

# ASan + UBSan: fixed versions must pass, and bugs 01-04 must be caught
cmake -S . -B build-asan -DARENA_SANITIZER=address
cmake --build build-asan -j
ctest --test-dir build-asan --output-on-failure

# TSan: fixed versions must pass, and the data race must be reported
cmake -S . -B build-tsan -DARENA_SANITIZER=thread
cmake --build build-tsan -j
ctest --test-dir build-tsan --output-on-failure

# Inspect one bug yourself
./build-asan/02_iterator_invalidation_buggy
./build-tsan/05_data_race_buggy
```

The "buggy caught" tests use [`tests/expect_bug.cmake`](tests/expect_bug.cmake): they pass only if the buggy program fails and its output matches the expected diagnosis.

Warnings are errors, except the one that case 04 exists to show. `-DARENA_WERROR=OFF` turns that off for compilers with newer warnings.

## A complete agent task

[`tasks/ledger-crash/`](tasks/ledger-crash) packages a harder, two-defect bug as a task for a coding agent: Docker environment, instructions, grader, reference solution, and proof that the grader rejects four partial fixes.

## Results (Linux, 2026-12-23, CMake 3.28)

The same with GCC 13.3 and Clang 18.1:

- Plain build: `ctest` 6/6 passed.
- ASan + UBSan build: `ctest` 9/9 passed (5 fixed versions clean, 4 seeded bugs caught).
- TSan build: `ctest` 6/6 passed (5 fixed versions clean, data race caught).
- The only compiler warning is the intended one on `04_dangling_reference/buggy.cpp`.
