# automation-starter-kits

[![CI](https://github.com/AugustusTheGuy/automation-starter-kits/actions/workflows/ci.yml/badge.svg)](https://github.com/AugustusTheGuy/automation-starter-kits/actions/workflows/ci.yml)

Small, self-contained tools — Python, Go, Java, Rust and TypeScript services, an Anchor (Solana) program, and two C++20 algorithm and debugging kits — built with a focus on safe defaults: dry-run first, kill switches, read-only chain access, and no private keys in code.

## Highlights

- **Kubernetes reliability, measured** — [`go-relay/ops/`](go-relay/ops) runs a Go service in a local cluster and breaks it eight ways under live traffic. [Results](go-relay/ops/results/README.md), [incident reports](go-relay/ops/incidents), alerts and runbooks. [`k8s-debug-arena/`](k8s-debug-arena): eight broken clusters with a grader that rejects 21 tempting wrong fixes.
- **C++20 algorithms and debugging** — [`cpp-puzzle-lab/`](cpp-puzzle-lab): a contest library, seven solved problems and a local judge. [`cpp-debug-arena/`](cpp-debug-arena): five seeded bugs, each caught by a sanitizer and fixed. CI builds both with GCC and Clang, warnings as errors, under ASan, UBSan and TSan.
- **Solana program in Anchor** — [`solana-watch-registry/`](solana-watch-registry) stores a watch list. Four tests run in CI against a local validator: init and add, second-signer rejection, duplicate-PDA rejection, pause and remove. An earlier build of the same interface is on devnet: [`Cy8SDx…557a3`](https://explorer.solana.com/address/Cy8SDxDGjFoxsiYvePXq67pdfiLgfJurcqUaTPD557a3?cluster=devnet).
- **Read-only Python watcher** — `solana-wallet-alerts/alert.py --registry` reads that list with `getProgramAccounts` + memcmp; never opens a keypair. Covered by the offline tests below.
- **Vite + TypeScript Phantom wallet page** — [`solana-watch-registry/app/`](solana-watch-registry/app) simulates every instruction before the sign button enables. `vitest` → 7 passed, Playwright → 1 passed, with the wallet provider and RPC mocked.

## Where to look first

| If you are reviewing for | Start with |
|---|---|
| Algorithms, data structures, complexity | [`cpp-puzzle-lab/include/puzzle/puzzle.hpp`](cpp-puzzle-lab/include/puzzle/puzzle.hpp), [`cpp-puzzle-lab/problems/`](cpp-puzzle-lab/problems) and the brute-force cross-checks in [`tests/test_lib.cpp`](cpp-puzzle-lab/tests/test_lib.cpp) |
| Debugging unfamiliar code | [`cpp-debug-arena/`](cpp-debug-arena): each bug, how it was diagnosed and how it was fixed |
| Backend and concurrency | [`go-relay/relay/relay.go`](go-relay/relay/relay.go) (idempotency under concurrent duplicates, HMAC, retries), [`java-relay/`](java-relay), [`relay-events-pg/`](relay-events-pg) |
| Blockchain | [`solana-watch-registry/`](solana-watch-registry) (Anchor), [`evm-watch-registry/`](evm-watch-registry) (Solidity), [`solana-wallet-alerts-rs/`](solana-wallet-alerts-rs) (Rust) |
| LLM agents and evals | [`llm-agent-guarded/`](llm-agent-guarded) (tool loop, eval gate, approval), [`kit-mcp-server/`](kit-mcp-server) |
| Front end | [`relay-console/`](relay-console) (Next.js, React), [`solana-watch-registry/app/`](solana-watch-registry/app) (Vite, wallet) |
| Reliability, Kubernetes, AWS | [`go-relay/ops/`](go-relay/ops), [`k8s-debug-arena/`](k8s-debug-arena), [`cloud-deploy/aws-eks/`](cloud-deploy/aws-eks) (Terraform for EKS and RDS, not deployed yet) |
| Infrastructure and CI | [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`cloud-deploy/`](cloud-deploy) (Terraform), [`go-relay/deploy/`](go-relay/deploy) (Helm) |

## Kits

| Folder | What it does | Stack |
|---|---|---|
| [`web-scraper/`](web-scraper) | Config-driven scraper: CSS-selector fields, list items, next-page following, block/challenge-page and HTTP-error detection, retries of network errors with backoff, CSV output. Optional Playwright engine for JavaScript sites. | httpx, BeautifulSoup/lxml, pydantic, tenacity, Playwright (optional) |
| [`webhook-relay/`](webhook-relay) | Minimal webhook receiver: `POST /` accepts JSON, appends a result row (or a failure row) to a JSON-lines log, `GET /health`. Body-size limit, JSON validation, clear error if the port is taken. | Python standard library |
| [`livekit-command-bridge/`](livekit-command-bridge) | Phrase table that maps short spoken or typed text to remote-control commands. No network code. | Python standard library |
| [`llm-agent-guarded/`](llm-agent-guarded) | Answers a question over local `.txt` docs through any OpenAI-compatible chat endpoint, with a human approval gate, step limit, cost cap and a JSON-lines trace. Runs as a dry run when no key is set. | httpx |
| [`solana-wallet-alerts/`](solana-wallet-alerts) | Watches public Solana addresses over RPC and sends Telegram alerts for new signatures. Base58 pubkey validation, `MIN_SOL` and mint-allowlist filters, 7-day seen-signature store, `KILL` file. | httpx, python-telegram-bot |
| [`solana-paper-watcher/`](solana-paper-watcher) | Alert agent with RPC fallback, optional paper quote from Jupiter's public quote API, coordinated-activity flag across watched wallets, structured JSON log. Refuses to start with `LIVE=1`. | httpx, asyncio |
| [`solana-paper-dashboard/`](solana-paper-dashboard) | Local web dashboard (`127.0.0.1:8765`) that records paper positions for new signatures on watched addresses. | Python `http.server`, httpx |
| [`solana-watch-registry/`](solana-watch-registry) | Anchor program that stores watch targets. `alert.py --registry` reads them. `app/` is a devnet page that simulates before sign. | Anchor 1.2, Vite, TypeScript |
| [`java-relay/`](java-relay) | Spring Boot port of the webhook relay: size limit, JSON object check, JSON-lines log, health, Actuator, KILL file. | Java 21, Spring Boot 4, Maven |
| [`solana-wallet-alerts-rs/`](solana-wallet-alerts-rs) | Rust port of the watch alerter, including `--registry`. Read-only RPC client. No key. | Rust, tokio, reqwest |

<!-- skills-index:start -->
## Demonstration builds (December 2026)

Added in December 2026 as demonstrations of specific skills. Each folder's README lists what was run and the measured results. None of these have production users.

| Skill | Where | What it shows |
|---|---|---|
| CI/CD (GitHub Actions) | [`.github/workflows/`](.github/workflows) | `ci.yml` runs Python (unittest + pytest), Rust (`cargo test`), Java (`mvn test`), TypeScript (`tsc`, `vitest`, Playwright), the Anchor program on a local validator and a Docker build + smoke test of `java-relay`; `audit.yml` checks every lockfile against advisory databases weekly; `release.yml` pushes images to GHCR on a `v*` tag with the built-in `GITHUB_TOKEN`. Validated with `actionlint` 1.7.12. |
| Go | [`go-relay/`](go-relay) | Go port of the webhook relay with HMAC-SHA256 signatures, Idempotency-Key replay that also holds for concurrent duplicates, forwarding with capped exponential backoff + jitter, Prometheus metrics, a PostgreSQL store shared by several replicas, distroless Dockerfile. `go test -race` passes: 90.6% coverage of the relay, 93.8% of the store against a real PostgreSQL 17. |
| LLM evals, monitoring, FastAPI | [`llm-agent-guarded/`](llm-agent-guarded) | Schema-validated tool-calling loop with guards; 25-case labeled eval set with schema-valid rate, tool-choice accuracy, refusal and injection metrics and a CI regression gate; FastAPI service with `/healthz`, human-approval endpoint and Prometheus `/metrics`. 18 pytest tests pass for these parts; offline baseline scores 0.96 tool-choice, 0.88 task accuracy. |
| MCP (Model Context Protocol) | [`kit-mcp-server/`](kit-mcp-server) | MCP server on the official Python SDK exposing five read-only kit tools (relay health, log tail, HMAC signing, address validation, guarded doc Q&A). 9 tests pass, including an end-to-end stdio session. |
| React / Next.js | [`relay-console/`](relay-console) | Next.js 16 App Router + TypeScript dashboard over the relay log: server component, client filter/search table, two route handlers. 6 vitest/RTL tests pass, `tsc` clean, `next build` succeeds. |
| Slack bot (Bolt, Block Kit) | [`llm-agent-guarded/slack_bot.py`](llm-agent-guarded/slack_bot.py) | Mention → guarded agent → held answer with Approve/Reject buttons, approver allow-list, Bolt signature verification. 7 tests with signed requests and a fake Slack API pass. Setup: [`SLACK_SETUP.md`](llm-agent-guarded/SLACK_SETUP.md). Not yet installed in a real workspace. |
| Kubernetes, Helm | [`go-relay/deploy/`](go-relay/deploy) | Hardened Helm chart + plain manifests for go-relay; CI deploys it to a kind cluster and smoke-tests it through the Service. `helm lint` and `kubeconform -strict` pass. |
| Reliability engineering | [`go-relay/ops/`](go-relay/ops) | Local k3d cluster with Prometheus, Alertmanager and Grafana; objectives with burn-rate alerts and rule tests; eight scripted failure drills under live traffic; incident reports, runbooks and decision records. |
| Kubernetes debugging | [`k8s-debug-arena/`](k8s-debug-arena) | Eight broken setups with tickets, solutions and a grader. Self-test on real clusters (k3s and kind): 38 of 38 correct (22 wrong fixes and 8 unfixed states rejected for the expected reason, 8 solutions accepted). |
| AWS EKS, RDS (IaC) | [`cloud-deploy/aws-eks/`](cloud-deploy/aws-eks) | Terraform for a three-layer network, EKS, RDS PostgreSQL, least-privilege pod identities, budgets and alarms, with scripts to deploy, collect evidence and prove a complete teardown. `terraform test` 11/11 with a simulated provider. Not deployed to a live account yet. |
| Google Cloud, AWS (IaC) | [`cloud-deploy/`](cloud-deploy) | Terraform for go-relay on Cloud Run (Artifact Registry, Secret Manager, dedicated runtime SA, Workload Identity Federation for keyless CI) and on AWS ECS Express Mode (immutable scanned ECR, Secrets Manager, scoped execution role, GitHub OIDC deploy role, optional CloudWatch 5xx alarm), plus a manual deploy workflow and a post-deploy smoke test. `terraform test` with mocked providers: 5/5 (GCP) and 8/8 (AWS) pass; smoke test passes against a local relay. Not deployed to a live account. |
| Postgres performance | [`relay-events-pg/`](relay-events-pg) | Monthly-partitioned event table, targeted (incl. partial) indexes, 10M-row synthetic load and `EXPLAIN ANALYZE` before/after on Postgres 17: medians went from 465 ms → 0.055 ms, 404 ms → 0.056 ms and 36 ms → 0.2 ms on one VM with warm caches. CI reruns it at 200k rows. `migrate.py` adds the indexes online: on 10M rows the slowest concurrent insert took 56 ms, against 22.9 s during a plain build. |
| Packaged CLI | [`relaykit-cli/`](relaykit-cli) | Dependency-free Python CLI (`relaykit sign/verify/send/stats`) with a `pyproject.toml` console entry point. 11 tests pass; wheel + sdist build and pass `twine check`. Not published to PyPI. |
| Solidity (Foundry) | [`evm-watch-registry/`](evm-watch-registry) | EVM port of the Anchor watch registry with per-authority access control, duplicate rejection, pause, events and custom errors. `forge test`: 8 passed incl. a 1,000-run fuzz test. Not deployed. |
| OCR | [`ocr-ingest/`](ocr-ingest) | Tesseract OCR over 200 synthetic invoices with scan-like noise → pydantic-validated fields: 168/200 documents fully correct (field accuracy 0.89–0.995), 200/200 on clean renders; output feeds the agent's doc loader. 7 tests pass. |
| Kafka, ClickHouse, Temporal (lab) | [`pipeline-lab/`](pipeline-lab) | Relay events → Redpanda → ClickHouse (MergeTree + materialized-view rollup); the approval gate as a Temporal workflow with signals, timeout and retries. 12 tests pass (ClickHouse SQL in chdb, workflows in Temporal's time-skipping test server). CI runs the docker-compose stack end to end. |
| C++ (algorithms) | [`cpp-puzzle-lab/`](cpp-puzzle-lab) | Dependency-free C++20: header-only contest library (range-checked input, binary search, two pointers, union-find, Fenwick and segment trees, BFS/Dijkstra, DP), 7 original problems with constraints and complexity, and a fork/exec local judge. `ctest` 6/6 with GCC and Clang, also under ASan + UBSan: unit tests against brute force, every expected output confirmed by an independent solver, malformed inputs, maximum-size inputs, and tests of the judge itself. |
| C++ (debugging, sanitizers) | [`cpp-debug-arena/`](cpp-debug-arena) | Dependency-free C++20: 5 seeded bugs (off-by-one, iterator invalidation, signed overflow, dangling reference, data race) with corrected versions and diagnosis notes. `ctest` with GCC and Clang: 6/6 plain, 9/9 under ASan + UBSan, 6/6 under TSan; the sanitizer runs also assert that each seeded bug is caught. [`tasks/ledger-crash/`](cpp-debug-arena/tasks/ledger-crash) is a complete agent task: Docker environment, instructions, grader and reference solution, with four wrong fixes the grader must reject. |
<!-- skills-index:end -->

None of the Solana tools hold, ask for, or sign with a private key. They read public chain data only.

## Quick start

```bash
cd webhook-relay && python glue.py            # then: curl -XPOST localhost:8787 -d '{"text":"hi"}'
cd web-scraper && pip install -r requirements.txt && python scraper.py   # edit config.json first
cd solana-wallet-alerts && cp .env.example .env   # set WATCH_ADDRESSES, then:
pip install -r requirements.txt && set -a && . ./.env && set +a && python alert.py
```

See each folder's `README.md` or `SETUP.md` for setup steps.

## Tests

```bash
pip install httpx beautifulsoup4 lxml "pydantic>=2" tenacity python-telegram-bot
python -m unittest discover -s tests -v
```

Offline smoke tests: every script compiles; the webhook relay is started on a free port and checked for `/health`, a valid POST, bad input and the log row; scraper challenge-page and HTTP-error handling; Solana pubkey validation; the registry reader against a mocked RPC; retry of failed Telegram alerts; secrets kept out of logs; the dashboard refusing other origins; and the paper watcher refusing `LIVE=1`.

## License

MIT
