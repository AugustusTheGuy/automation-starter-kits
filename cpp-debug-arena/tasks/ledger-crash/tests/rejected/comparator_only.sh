# Fixes the ordering but leaves the dangling pointers.
sed -i 's/if (a->balance >= b->balance) return true;/if (a->balance != b->balance) return a->balance > b->balance;/' ledger.cpp
