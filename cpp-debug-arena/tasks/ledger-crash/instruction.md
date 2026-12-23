# Fix the ledger replay

`/app` holds `ledger`, a small C++20 program that replays a transaction log and prints one `name balance` line per account.

- `OPEN name [parent]` opens an account, optionally under an existing parent.
- `POST name amount` adds an amount to the account and to every ancestor.
- The report lists the largest balance first. Accounts with equal balances are listed in name order.

A customer reports that `./ledger customer.log` crashes, hangs or prints wrong totals, while small logs work. Find the cause and fix the program so that every valid log gives a correct report.

Rules:

- Keep `make` producing `/app/ledger`, and keep the command line, the input format and the output format.
- Logs can hold tens of thousands of accounts. Do not add a limit.
- The program must have no undefined behavior. It will be rebuilt with AddressSanitizer and UndefinedBehaviorSanitizer.

`gdb`, the sanitizers and Python 3 are installed. There is no network access.
