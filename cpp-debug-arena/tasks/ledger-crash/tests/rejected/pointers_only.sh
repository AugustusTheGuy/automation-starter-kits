# Fixes the dangling pointers but leaves a comparator that is not a strict weak ordering.
sed -i 's/std::vector<Account> accounts_;/std::deque<Account> accounts_;/; s/#include <vector>/#include <deque>\n#include <vector>/' ledger.hpp
