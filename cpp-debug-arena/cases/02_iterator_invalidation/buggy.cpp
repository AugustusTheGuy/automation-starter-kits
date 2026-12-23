// Bug: iterator invalidation. vector::erase invalidates 'it', and the loop then
// evaluates ++it on the invalidated iterator (and skips the element shifted in).
#include <vector>

void remove_negatives(std::vector<int>& v) {
    for (auto it = v.begin(); it != v.end(); ++it) {
        if (*it < 0) v.erase(it);  // BUG: it is invalid after erase
    }
}
