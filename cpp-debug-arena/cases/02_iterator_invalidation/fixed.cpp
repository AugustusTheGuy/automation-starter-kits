// Fixed: erase returns the iterator to the next element; advance only otherwise.
// Equivalent and simpler: std::erase_if(v, [](int x) { return x < 0; });
#include <vector>

void remove_negatives(std::vector<int>& v) {
    for (auto it = v.begin(); it != v.end();) {
        if (*it < 0) it = v.erase(it);
        else ++it;
    }
}
