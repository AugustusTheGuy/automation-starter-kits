// Fixed: std::midpoint (C++20) never overflows and rounds towards its first argument.
// Before C++20 the usual form is lo + (hi - lo) / 2, which is safe here because 0 <= lo <= hi,
// but hi - lo itself overflows if lo can be very negative.
#include <numeric>

int midpoint(int lo, int hi) {
    return std::midpoint(lo, hi);
}

int binary_search_index(const int* a, int n, int x) {
    int lo = 0, hi = n - 1;  // n == 0: hi == -1, loop never runs
    while (lo <= hi) {
        int mid = midpoint(lo, hi);
        if (a[mid] == x) return mid;
        if (a[mid] < x) lo = mid + 1;
        else hi = mid - 1;
    }
    return -1;
}
