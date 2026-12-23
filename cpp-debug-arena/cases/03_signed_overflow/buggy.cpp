// Bug: signed integer overflow (undefined behaviour). lo + hi overflows int when
// both are large, e.g. searching near INT_MAX.
int midpoint(int lo, int hi) {
    return (lo + hi) / 2;  // BUG: lo + hi may exceed INT_MAX
}

// Index of x in sorted a[0..n), or -1.
int binary_search_index(const int* a, int n, int x) {
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        int mid = midpoint(lo, hi);
        if (a[mid] == x) return mid;
        if (a[mid] < x) lo = mid + 1;
        else hi = mid - 1;
    }
    return -1;
}
