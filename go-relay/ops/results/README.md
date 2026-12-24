# Failure drill results

Written by `gameday.py report` from the JSON files here. Do not edit by hand.

| Drill | Events | Failed requests | Last failure after | Events lost | Delivered twice | p95 | First alert |
|---|---|---|---|---|---|---|---|
| One relay pod is killed without warning (`pod-kill`) | 4,500 | 0 of 4,950 | - | 0 | 0 | 22 ms | none |
| A normal release replaces every pod (`good-release`) | 6,000 | 0 of 6,600 | - | 0 | 0 | 22 ms | none |
| A node is emptied for maintenance (`node-drain`) | 6,000 | 0 of 6,600 | - | 0 | 0 | 22 ms | none |
| A node loses power (`node-loss`) | 10,500 | 2,358 of 13,908 | 17.5 s | 0 | 0 | 22 ms | NodeNotReady, 35.6 s |
| A release with a wrong setting never becomes ready (`bad-release`) | 7,500 | 0 of 8,250 | - | 0 | 0 | 22 ms | none |
| An unsigned sender opens 100 large requests at once (`large-bodies`) | 6,000 | 0 of 6,600 | - | 0 | 0 | 28 ms | RelayRefusingLargeRequests, 20.7 s |
| Traffic rises to seven times normal (`surge`) | 7,500 | 0 of 8,250 | - | 0 | 0 | 22 ms | none |
| The database is down for 30 seconds (`database-outage`) | 7,500 | 16,209 of 24,459 | 37.5 s | 0 | 0 | 2014 ms | RelayStoreUnavailable, 22.4 s |
