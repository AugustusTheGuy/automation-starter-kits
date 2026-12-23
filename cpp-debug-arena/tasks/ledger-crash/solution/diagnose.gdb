# make -B CXXFLAGS="-std=c++20 -g -O0"   # keep every line steppable
# gdb -q -batch -x solution/diagnose.gdb --args ./ledger customer.log
# Stops each time an account's address is stored in by_name_, and prints where the accounts live.
# The address changes between stops, so the pointers stored earlier are dangling.
set pagination off
break ledger.cpp:12
commands
  silent
  printf "%d account(s), first account at %p\n", this->accounts_._M_impl._M_finish - this->accounts_._M_impl._M_start, this->accounts_._M_impl._M_start
  if this->accounts_._M_impl._M_finish - this->accounts_._M_impl._M_start < 5
    continue
  end
end
run
kill
