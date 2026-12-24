# The audit service is evicted every few minutes

`audit` writes a log file next to its data. Its pods keep getting evicted. Raising the limit helped for a day last month, and then it came back. The last lines of the log must stay readable in `/data/audit.log`.
