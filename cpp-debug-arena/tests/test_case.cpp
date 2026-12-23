// Test driver. Each executable links exactly one case, selected by an ARENA_*
// compile definition, in either its buggy or its fixed version. The same checks run on both:
// the fixed version must pass them and the buggy version must not.
#include <climits>
#include <iostream>
#include <string>
#include <vector>

#ifdef ARENA_SUM
long long sum(const std::vector<int>&);
#endif
#ifdef ARENA_ERASE
void remove_negatives(std::vector<int>&);
#endif
#ifdef ARENA_MID
int midpoint(int, int);
int binary_search_index(const int*, int, int);
#endif
#ifdef ARENA_LABEL
std::string describe(int);
#endif
#ifdef ARENA_RACE
long parallel_count(int, long);
#endif

#if !defined(ARENA_SUM) && !defined(ARENA_ERASE) && !defined(ARENA_MID) && !defined(ARENA_LABEL) && !defined(ARENA_RACE)
#error "no case selected: define one of the ARENA_* macros"
#endif

static int checks = 0, failures = 0;
#define CHECK(c)                                                            \
    do {                                                                    \
        ++checks;                                                           \
        if (!(c)) {                                                         \
            ++failures;                                                     \
            std::cerr << "CHECK failed: " #c " (line " << __LINE__ << ")\n"; \
        }                                                                   \
    } while (0)

int main() {
#ifdef ARENA_SUM
    CHECK(sum({1, 2, 3}) == 6);  // first, so that ASan reports a read just past a real buffer
    CHECK(sum({7}) == 7);
    CHECK(sum({}) == 0);
    CHECK(sum({INT_MAX, INT_MAX}) == 2LL * INT_MAX);
    CHECK(sum({-5, 5}) == 0);
#endif
#ifdef ARENA_ERASE
    {
        std::vector<int> v{1, -1, -2, 3, -3};
        remove_negatives(v);
        CHECK((v == std::vector<int>{1, 3}));  // two negatives in a row, and one at the end
        std::vector<int> all{-1, -2};
        remove_negatives(all);
        CHECK(all.empty());
        std::vector<int> none{1, 2};
        remove_negatives(none);
        CHECK((none == std::vector<int>{1, 2}));
        std::vector<int> empty;
        remove_negatives(empty);
        CHECK(empty.empty());
    }
#endif
#ifdef ARENA_MID
    CHECK(midpoint(0, 10) == 5);
    CHECK(midpoint(INT_MAX - 1, INT_MAX) == INT_MAX - 1);
    CHECK(midpoint(INT_MAX, INT_MAX) == INT_MAX);
    {
        std::vector<int> a(1000);
        for (int i = 0; i < 1000; ++i) a[static_cast<std::size_t>(i)] = 2 * i;
        CHECK(binary_search_index(a.data(), 1000, 998) == 499);
        CHECK(binary_search_index(a.data(), 1000, 0) == 0);
        CHECK(binary_search_index(a.data(), 1000, 1998) == 999);
        CHECK(binary_search_index(a.data(), 1000, 7) == -1);
        CHECK(binary_search_index(a.data(), 1000, -1) == -1);
        CHECK(binary_search_index(a.data(), 1000, 1999) == -1);
        CHECK(binary_search_index(a.data(), 1, 0) == 0);
        CHECK(binary_search_index(a.data(), 0, 7) == -1);
    }
#endif
#ifdef ARENA_LABEL
    CHECK(describe(0) == "[status-ok-with-a-long-enough-text]");
    CHECK(describe(1) == "[status-failed-with-a-long-text]");
#endif
#ifdef ARENA_RACE
    CHECK(parallel_count(4, 100000) == 400000);
    CHECK(parallel_count(1, 0) == 0);
    CHECK(parallel_count(0, 10) == 0);
#endif
    std::cout << "debug-arena checks: " << checks - failures << "/" << checks << " passed\n";
    return failures == 0 ? 0 : 1;
}
