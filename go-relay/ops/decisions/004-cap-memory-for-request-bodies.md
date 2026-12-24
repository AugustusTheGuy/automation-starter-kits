# 4. Cap the memory for request bodies

**Problem.** A signature covers the body, so the relay must read the whole body before it knows who sent it. 100 large unsigned requests at once killed every pod ([incident](../incidents/001-large-requests.md)).

**Options**
- **Raise the memory limit:** moves the threshold. The attacker sends more.
- **Limit the number of connections:** also holds back the thousands of small, normal events.
- **Limit the bytes:** each request reserves its size before it is read, and gives it back when done.

**Decision.** A 12 MiB budget per pod. Bodies over 64 KiB may use at most three quarters of it, so normal events always have room. Large requests above that get 429 before they are read.

**Price.** A legitimate sender of many large events at once has to retry. Bodies of unknown size (chunked) count as the maximum.
