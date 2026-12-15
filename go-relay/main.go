// Command go-relay serves the webhook relay. Settings come from the environment:
// PORT (8080), OUT_SHEET (runs.jsonl), KILL_FILE (KILL), RELAY_TOKEN, RELAY_HMAC_SECRET,
// FORWARD_URL, FORWARD_MAX_ATTEMPTS (4), BIND (0.0.0.0).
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
)

func env(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

func main() {
	retry := relay.DefaultRetry()
	if n, err := strconv.Atoi(os.Getenv("FORWARD_MAX_ATTEMPTS")); err == nil && n > 0 {
		retry.MaxAttempts = n
	}
	h := relay.New(relay.Config{
		OutPath:    env("OUT_SHEET", "runs.jsonl"),
		KillPath:   env("KILL_FILE", "KILL"),
		Token:      os.Getenv("RELAY_TOKEN"),
		HMACSecret: os.Getenv("RELAY_HMAC_SECRET"),
		ForwardURL: os.Getenv("FORWARD_URL"),
		Retry:      retry,
	})
	addr := env("BIND", "0.0.0.0") + ":" + env("PORT", "8080")
	srv := &http.Server{Addr: addr, Handler: h, ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 30 * time.Second}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	go func() {
		<-ctx.Done()
		sctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		srv.Shutdown(sctx)
	}()
	log.Printf("go-relay listening on %s", addr)
	if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		log.Fatalf("cannot listen on %s: %v (set PORT to a free port)", addr, err)
	}
}
