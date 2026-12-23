# cpp-debug-arena

A dependency-free C++20 debugging arena: five small programs with seeded, documented bugs, each with a corrected version and tests. Sanitizer builds (ASan + UBSan, and TSan for the race) check that the fixed versions are clean and that each seeded bug is actually caught.

Built in December 2026 as a demonstration. It needs only a C++20 compiler (GCC or Clang) and CMake 3.16+.

## Cases

| # | Bug | Seeded defect | Fix | How it is diagnosed |
|---|---|---|---|---|
| 01 | Off-by-one | `for (i = 0; i <= a.size(); ++i)` reads `a[n]` | Loop while `i < a.size()` | ASan reports an out-of-bounds access (on the empty-vector test the read goes through a null data pointer, so it shows as a SEGV with the source line). Without sanitizers the program crashes. |
| 02 | Iterator invalidation | `v.erase(it)` inside a loop that then does `++it` | `it = v.erase(it);` else `++it;` (or `std::erase_if`) | ASan reports `heap-buffer-overflow` in `remove_negatives`; the test result is also wrong because the element shifted into place is skipped. |
| 03 | Signed overflow | `(lo + hi) / 2` overflows `int` near `INT_MAX` | `lo + (hi - lo) / 2`, widened to `long long` | UBSan prints `runtime error: signed integer overflow`; without sanitizers the midpoint test fails (`CHECK failed`). GCC wraps here, so the bug shows as a wrong answer rather than a crash. |
| 04 | Dangling reference | Returning `const std::string&` to a local variable | Return the string by value | The compiler warns `reference to local variable 's' returned [-Wreturn-local-addr]`; at run time UBSan reports a reference bound to a null pointer (GCC returns null for the dead local) and the program crashes. |
| 05 | Data race | Plain `long counter` incremented by several threads | `std::atomic<long>` with `fetch_add` | TSan reports `WARNING: ThreadSanitizer: data race` at the increment. Without TSan the total is usually too small and the test fails, but a passing run would not prove absence of the race. |

Each case lives in [`cases/`](cases) as `buggy.cpp` and `fixed.cpp`. The shared test driver is [`tests/test_fixed.cpp`](tests/test_fixed.cpp).

## Build and test

```bash
cd cpp-debug-arena

# Plain build: 5 fixed-version test suites + a check that the overflow bug gives a wrong answer
cmake -S . -B build
cmake --build build -j
ctest --test-dir build --output-on-failure

# ASan + UBSan: fixed suites must pass, and bugs 01-04 must be caught
cmake -S . -B build-asan -DARENA_SANITIZER=address
cmake --build build-asan -j
ctest --test-dir build-asan --output-on-failure

# TSan: fixed suites must pass, and the data race must be reported
cmake -S . -B build-tsan -DARENA_SANITIZER=thread
cmake --build build-tsan -j
ctest --test-dir build-tsan --output-on-failure

# Inspect one bug yourself
./build-asan/02_iterator_invalidation_buggy
./build-tsan/05_data_race_buggy
```

The "buggy caught" tests use [`tests/expect_bug.cmake`](tests/expect_bug.cmake): they pass only if the buggy program exits non-zero and its output matches the expected sanitizer message.

## Results (Linux, GCC 14.2, CMake 3.31)

- Plain build: `ctest` 6/6 passed.
- ASan + UBSan build: `ctest` 9/9 passed (5 fixed suites clean, 4 seeded bugs caught).
- TSan build: `ctest` 6/6 passed (5 fixed suites clean, data race caught).
- The only compiler warning is the intended `-Wreturn-local-addr` on `04_dangling_reference/buggy.cpp`.
