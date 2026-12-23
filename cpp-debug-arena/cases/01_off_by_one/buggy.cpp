// Bug: off-by-one. The loop condition uses <= so it reads a[n], one past the end.
#include <cstddef>
#include <vector>

long long sum(const std::vector<int>& a) {
    long long s = 0;
    for (std::size_t i = 0; i <= a.size(); ++i) s += a[i];  // BUG: should be i < a.size()
    return s;
}
