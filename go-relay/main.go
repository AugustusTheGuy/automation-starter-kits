// Command go-relay serves the webhook relay. Settings come from the environment:
// PORT (8080), OUT_SHEET (runs.jsonl, or - for stdout), KILL_FILE (KILL), RELAY_TOKEN,
// RELAY_HMAC_SECRET, FORWARD_URL, FORWARD_MAX_ATTEMPTS (4), BIND (0.0.0.0),
// MAX_INFLIGHT_BYTES (12582912, memory for bodies being processed),
// DATABASE_URL (PostgreSQL store for Idempotency-Keys; needed for more than one replica),
// DATABASE_PASSWORD_FILE (overrides the URL's password; read again for every new connection) and
// DRAIN_DELAY (0s; how long to keep serving after SIGTERM while load balancers catch up).
//
// "go-relay migrate" creates the database table and exits.
package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"syscall"
	"time"

	"github.com/AugustusTheGuy/automation-starter-kits/go-relay/relay"
	"github.com/AugustusTheGuy/automation-starter-kits/go-relay/relay/pgstore"
)

func env(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

const idemTTL = 24 * time.Hour

func main() {
	var store relay.Store // nil means in memory
	if url := os.Getenv("DATABASE_URL"); url != "" {
		pg, err := pgstore.Open(context.Background(), url, os.Getenv("DATABASE_PASSWORD_FILE"), idemTTL)
		if err != nil {
			// The parse error can quote the URL, which holds the password.
			log.Fatal("DATABASE_URL is not a valid PostgreSQL URL")
		}
		defer pg.Close()
		store = pg
		if len(os.Args) > 1 && os.Args[1] == "migrate" {
			ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
			defer cancel()
			if err := pg.Migrate(ctx); err != nil {
				log.Fatalf("migrate: %v", err)
			}
			log.Print("migrate: done")
			return
		}
		go purge(pg)
	} else if len(os.Args) > 1 {
		log.Fatal("set DATABASE_URL to run migrate")
	}
	drainDelay, err := time.ParseDuration(env("DRAIN_DELAY", "0s"))
	if err != nil {
		log.Fatalf("DRAIN_DELAY: %v", err)
	}
	retry := relay.DefaultRetry()
	if n, err := strconv.Atoi(os.Getenv("FORWARD_MAX_ATTEMPTS")); err == nil && n > 0 {
		retry.MaxAttempts = n
	}
	inFlight, err := strconv.ParseInt(env("MAX_INFLIGHT_BYTES", "0"), 10, 64)
	if err != nil {
		log.Fatalf("MAX_INFLIGHT_BYTES: %v", err)
	}
	h := relay.New(relay.Config{
		OutPath:     env("OUT_SHEET", "runs.jsonl"),
		KillPath:    env("KILL_FILE", "KILL"),
		Token:       os.Getenv("RELAY_TOKEN"),
		HMACSecret:  os.Getenv("RELAY_HMAC_SECRET"),
		ForwardURL:  os.Getenv("FORWARD_URL"),
		Retry:       retry,
		IdemTTL:     idemTTL,
		Store:       store,
		MaxInFlight: inFlight,
	})
	addr := env("BIND", "0.0.0.0") + ":" + env("PORT", "8080")
	srv := &http.Server{Addr: addr, Handler: h, ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 30 * time.Second}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	stopped := make(chan struct{})
	go func() {
		defer close(stopped)
		<-ctx.Done()
		h.Drain()
		time.Sleep(drainDelay)
		sctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		defer cancel()
		if err := srv.Shutdown(sctx); err != nil {
			log.Printf("shutdown: %v", err)
		}
	}()
	log.Printf("go-relay listening on %s", addr)
	if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		log.Fatalf("cannot listen on %s: %v (set PORT to a free port)", addr, err)
	}
	<-stopped // ListenAndServe returns at once; wait for open requests to finish
}

// purge removes old keys every hour. Running it on every replica is harmless.
func purge(pg *pgstore.Store) {
	for range time.Tick(time.Hour) {
		ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
		if n, err := pg.Purge(ctx); err != nil {
			log.Printf("purge: %v", err)
		} else if n > 0 {
			log.Printf("purge: removed %d keys", n)
		}
		cancel()
	}
}
