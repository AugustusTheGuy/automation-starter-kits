# java-relay

Spring Boot 4 port of `webhook-relay/glue.py`. `POST /` checks the body size (`MAX_BODY = 1000000`), requires a single JSON object, and appends one JSON line. Requests with chunked transfer encoding are read and limited the same way. `GET /` and `GET /health` return `{"ok": true}`. `GET /actuator/health` is Spring Actuator. A `KILL` file makes `/` and `/health` return 503. `glue.py` does not check that file; this port adds that guard.

Default listen port is 8080, not 8787.

## Test

```bash
mvn test    # needs JDK 21
```

The image is described in `Dockerfile`. It is a multi-stage build: Maven packages the jar, then a Java 21 JRE image runs it. The local tag used on 2026-11-13 was `java-relay:local`.

`GET /` and `GET /health` stay open. When `RELAY_TOKEN` is unset, `POST /` stays open, which is what the original tests cover. When `RELAY_TOKEN` is set, `POST /` requires `Authorization: Bearer` and a missing or wrong token returns 401. A public instance sets that variable so the internet cannot append to the log.

## Verified

- 2026-12-23, JDK 21, Spring Boot 4.2.1: `mvn test` ran 5 tests, all passing (echo and log, bad JSON, body limit, chunked bodies, truncation by code point, `KILL`, bearer token). The packaged jar was also started and checked with curl, including a chunked POST.
- 2026-11-13: the image was built and run locally. `GET /health` returned `{"ok":true}`, `GET /actuator/health` returned `{"status":"UP"}`, and `POST /` with `{"text":"ping"}` returned `{"ok":true,"echo":"ping"}`. CI repeats the build and smoke test (job `docker`).
