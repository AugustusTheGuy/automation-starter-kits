// Fixed: compute the midpoint as lo + (hi - lo) / 2, which never overflows when
// 0 <= lo <= hi. Widen to long long as a second line of defence.
int midpoint(int lo, int hi) {
    return static_cast<int>(lo + (static_cast<long long>(hi) - lo) / 2);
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
