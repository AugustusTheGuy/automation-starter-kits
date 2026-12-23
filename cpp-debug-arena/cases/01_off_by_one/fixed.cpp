// Fixed: iterate strictly below size(); also handles the empty vector (sum 0).
#include <cstddef>
#include <vector>

long long sum(const std::vector<int>& a) {
    long long s = 0;
    for (std::size_t i = 0; i < a.size(); ++i) s += a[i];
    return s;
}
