// Package relay is a Go port of the webhook relay in this repo (webhook-relay/, java-relay/).
//
// Contract (same as java-relay): POST / accepts a JSON object up to 1,000,000 bytes, appends a
// JSON-lines row, GET /health reports status, a KILL file makes / and /health return 503, and an
// optional bearer token guards writes. Added here: HMAC-SHA256 body signatures, Idempotency-Key
// de-duplication, and optional forwarding to a downstream URL with retries and backoff.
package relay

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// MaxBody is the largest accepted request body in bytes.
const MaxBody = 1_000_000

// SignatureHeader carries "sha256=<hex HMAC of the raw body>" when HMACSecret is set.
const SignatureHeader = "X-Relay-Signature"

// Config holds the relay settings. Zero values disable the optional features.
type Config struct {
	OutPath     string        // JSON-lines log file, or "-" for stdout
	KillPath    string        // if this file exists, / and /health return 503
	Token       string        // optional bearer token for POST
	HMACSecret  string        // optional HMAC-SHA256 secret for POST bodies
	ForwardURL  string        // optional downstream URL to forward accepted bodies to
	Retry       RetryPolicy   // forwarding retry policy
	IdemTTL     time.Duration // how long an Idempotency-Key is remembered (default 24h)
	IdemMax     int           // max remembered keys in the default in-memory store (default 10000)
	Store       Store         // where Idempotency-Keys are kept (default: in memory, one process only)
	MaxInFlight int64         // memory for bodies being processed, in bytes (default 12 MiB)
	Client      *http.Client  // HTTP client for forwarding (default 10s timeout)
}

// Server is an http.Handler implementing the relay.
type Server struct {
	cfg          Config
	logMu        sync.Mutex // serializes log writes
	draining     atomic.Bool
	lastStoreLog atomic.Int64
	bodies       budget
	latency      histogram

	requests, accepted, rejected, replays, forwardFailures, storeErrors, shed atomic.Int64
}

// New builds a Server with defaults applied.
func New(cfg Config) *Server {
	if cfg.IdemTTL <= 0 {
		cfg.IdemTTL = 24 * time.Hour
	}
	if cfg.IdemMax <= 0 {
		cfg.IdemMax = 10000
	}
	if cfg.Client == nil {
		cfg.Client = &http.Client{Timeout: 10 * time.Second}
	}
	if cfg.Retry.MaxAttempts <= 0 {
		cfg.Retry = DefaultRetry()
	}
	cfg.Token = strings.TrimSpace(cfg.Token)
	if cfg.Store == nil {
		cfg.Store = NewMemoryStore(cfg.IdemTTL, cfg.IdemMax)
	}
	if cfg.MaxInFlight <= 0 {
		cfg.MaxInFlight = 12 << 20
	}
	return &Server{cfg: cfg, bodies: budget{max: cfg.MaxInFlight}}
}

// Drain makes /readyz fail so load balancers stop sending new requests before shutdown.
// Requests that still arrive are served normally.
func (s *Server) Drain() { s.draining.Store(true) }

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method == http.MethodPost {
		rec := &recorder{ResponseWriter: w, code: 200}
		start := time.Now()
		defer func() { s.latency.observe(rec.code, time.Since(start)) }()
		w = rec
	}
	switch {
	case r.Method == http.MethodGet && r.URL.Path == "/livez":
		// Only says the process can answer. It never checks the kill switch or the database:
		// restarting the container would fix neither.
		writeJSON(w, 200, map[string]any{"ok": true})
	case r.Method == http.MethodGet && r.URL.Path == "/readyz":
		// The database is left out on purpose. Every replica shares it, so checking it here
		// would take all of them out of the load balancer at once.
		switch {
		case s.draining.Load():
			writeJSON(w, 503, map[string]any{"ok": false, "error": "draining"})
		case s.killed():
			writeJSON(w, 503, map[string]any{"ok": false, "error": "killed"})
		default:
			writeJSON(w, 200, map[string]any{"ok": true})
		}
	case r.Method == http.MethodGet && (r.URL.Path == "/" || r.URL.Path == "/health"):
		if s.killed() {
			writeJSON(w, 503, map[string]any{"ok": false, "error": "killed"})
			return
		}
		writeJSON(w, 200, map[string]any{"ok": true})
	case r.Method == http.MethodGet && r.URL.Path == "/metrics":
		s.metrics(w)
	case r.Method == http.MethodPost && r.URL.Path == "/":
		s.post(w, r)
	default:
		writeJSON(w, 404, map[string]any{"ok": false, "error": "not found"})
	}
}

func (s *Server) killed() bool {
	if s.cfg.KillPath == "" {
		return false
	}
	_, err := os.Stat(s.cfg.KillPath)
	return err == nil
}

func (s *Server) fail(w http.ResponseWriter, code int, msg string) {
	s.rejected.Add(1)
	writeJSON(w, code, map[string]any{"ok": false, "error": msg})
}

func (s *Server) post(w http.ResponseWriter, r *http.Request) {
	s.requests.Add(1)
	if s.killed() {
		s.fail(w, 503, "killed")
		return
	}
	if s.cfg.Token != "" {
		want := []byte("Bearer " + s.cfg.Token)
		if subtle.ConstantTimeCompare(want, []byte(r.Header.Get("Authorization"))) != 1 {
			s.fail(w, 401, "unauthorized")
			return
		}
	}
	if r.ContentLength > MaxBody {
		s.fail(w, 413, "body too large")
		return
	}
	size := r.ContentLength
	if size < 0 { // chunked: the size is unknown, so assume the largest
		size = MaxBody
	}
	if !s.bodies.take(size) {
		s.shed.Add(1)
		w.Header().Set("Retry-After", "1")
		w.Header().Set("Connection", "close") // the body is never read
		if size > smallBody {
			s.fail(w, 429, "too many large requests at once")
		} else {
			s.fail(w, 503, "overloaded")
		}
		return
	}
	defer s.bodies.give(size)
	var buf bytes.Buffer
	buf.Grow(int(size) + bytes.MinRead) // one allocation; growing step by step needs up to three times as much
	_, err := buf.ReadFrom(io.LimitReader(r.Body, MaxBody+1))
	raw := buf.Bytes()
	if err != nil {
		s.fail(w, 400, "unreadable body")
		return
	}
	if len(raw) > MaxBody {
		s.fail(w, 413, "body too large")
		return
	}
	if s.cfg.HMACSecret != "" && !VerifySignature(s.cfg.HMACSecret, raw, r.Header.Get(SignatureHeader)) {
		s.fail(w, 401, "bad signature")
		return
	}
	if len(bytes.TrimSpace(raw)) == 0 {
		raw = []byte("{}")
	}
	var obj map[string]any
	if err := json.Unmarshal(raw, &obj); err != nil || obj == nil {
		if json.Valid(raw) {
			s.fail(w, 400, "json object required")
		} else {
			s.fail(w, 400, "invalid json")
		}
		return
	}

	key := strings.TrimSpace(r.Header.Get("Idempotency-Key"))
	var claim Claim
	if key != "" {
		if len(key) > 200 {
			s.fail(w, 400, "idempotency key too long")
			return
		}
		prev, c, err := s.cfg.Store.Claim(r.Context(), key)
		if err != nil {
			// Fail closed: accepting the request without the store could process it twice.
			if r.Context().Err() == nil {
				s.storeErrors.Add(1)
				// The reason, once a second: an outage must not turn into a flood of logs.
				if now := time.Now().Unix(); s.lastStoreLog.Swap(now) != now {
					log.Printf("idempotency store unavailable: %v", err)
				}
				w.Header().Set("Retry-After", "2")
				s.fail(w, 503, "idempotency store unavailable")
				return
			}
			s.fail(w, 503, "request canceled")
			return
		}
		if c == nil {
			s.replays.Add(1)
			w.Header().Set("Idempotent-Replay", "true")
			writeRaw(w, 200, prev)
			return
		}
		claim = c
		defer claim.Release()
	}

	row := map[string]any{"ok": true, "echo": echo(obj["text"])}
	if key != "" {
		row["idempotency_key"] = key
	}
	code := 200
	if s.cfg.ForwardURL != "" {
		attempts, ferr := Do(r.Context(), s.cfg.Retry, func() error { return s.forward(r, raw) })
		row["forwarded"] = ferr == nil
		row["attempts"] = attempts
		if ferr != nil {
			s.forwardFailures.Add(1)
			row["ok"] = false
			row["error"] = ferr.Error()
			code = 502
		}
	}
	if err := s.appendRow(row); err != nil {
		s.fail(w, 500, "write failed")
		return
	}
	body, _ := json.Marshal(row)
	if code == 200 {
		s.accepted.Add(1)
		if claim != nil {
			// Failures are not remembered, so a retry with the same key gets another attempt.
			// If saving fails the work is already done, so the caller still gets its 200. A
			// later retry with this key would then be processed again.
			if err := claim.Complete(body); err != nil {
				s.storeErrors.Add(1)
				log.Printf("idempotency key not saved: %v", err)
			}
		}
	}
	writeRaw(w, code, body)
}

// forward sends the raw body downstream. 5xx, 429 and network errors are retryable; other 4xx are not.
func (s *Server) forward(r *http.Request, raw []byte) error {
	req, err := http.NewRequestWithContext(r.Context(), http.MethodPost, s.cfg.ForwardURL, bytes.NewReader(raw))
	if err != nil {
		return Permanent(err)
	}
	req.Header.Set("Content-Type", "application/json")
	if k := r.Header.Get("Idempotency-Key"); k != "" {
		req.Header.Set("Idempotency-Key", k)
	}
	resp, err := s.cfg.Client.Do(req)
	if err != nil {
		return err
	}
	io.Copy(io.Discard, io.LimitReader(resp.Body, 1<<16))
	resp.Body.Close()
	switch {
	case resp.StatusCode < 300:
		return nil
	case resp.StatusCode == 429 || resp.StatusCode >= 500:
		return fmt.Errorf("downstream status %d", resp.StatusCode)
	default:
		return Permanent(fmt.Errorf("downstream status %d", resp.StatusCode))
	}
}

func (s *Server) appendRow(row map[string]any) error {
	if s.cfg.OutPath == "" {
		return nil
	}
	b, err := json.Marshal(row)
	if err != nil {
		return err
	}
	s.logMu.Lock()
	defer s.logMu.Unlock()
	if s.cfg.OutPath == "-" { // stdout, for platforms that collect container logs
		_, err := os.Stdout.Write(append(b, '\n'))
		return err
	}
	f, err := os.OpenFile(s.cfg.OutPath, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		return err
	}
	_, werr := f.Write(append(b, '\n'))
	cerr := f.Close()
	return errors.Join(werr, cerr)
}

func (s *Server) metrics(w http.ResponseWriter) {
	w.Header().Set("Content-Type", "text/plain; version=0.0.4")
	fmt.Fprintf(w, "# TYPE relay_post_requests_total counter\nrelay_post_requests_total %d\n", s.requests.Load())
	fmt.Fprintf(w, "# TYPE relay_accepted_total counter\nrelay_accepted_total %d\n", s.accepted.Load())
	fmt.Fprintf(w, "# TYPE relay_rejected_total counter\nrelay_rejected_total %d\n", s.rejected.Load())
	fmt.Fprintf(w, "# TYPE relay_idempotent_replays_total counter\nrelay_idempotent_replays_total %d\n", s.replays.Load())
	fmt.Fprintf(w, "# TYPE relay_forward_failures_total counter\nrelay_forward_failures_total %d\n", s.forwardFailures.Load())
	fmt.Fprintf(w, "# TYPE relay_shed_total counter\nrelay_shed_total %d\n", s.shed.Load())
	fmt.Fprintf(w, "# TYPE relay_store_errors_total counter\nrelay_store_errors_total %d\n", s.storeErrors.Load())
	s.latency.write(w)
}

// Sign returns the SignatureHeader value for body under secret.
func Sign(secret string, body []byte) string {
	m := hmac.New(sha256.New, []byte(secret))
	m.Write(body)
	return "sha256=" + hex.EncodeToString(m.Sum(nil))
}

// VerifySignature checks header against the HMAC-SHA256 of body in constant time.
func VerifySignature(secret string, body []byte, header string) bool {
	got, ok := strings.CutPrefix(strings.TrimSpace(header), "sha256=")
	if !ok {
		return false
	}
	gotB, err := hex.DecodeString(got)
	if err != nil {
		return false
	}
	m := hmac.New(sha256.New, []byte(secret))
	m.Write(body)
	return hmac.Equal(gotB, m.Sum(nil))
}

func echo(v any) string {
	var s string
	switch t := v.(type) {
	case nil:
		s = ""
	case string:
		s = t
	default:
		b, _ := json.Marshal(t)
		s = string(b)
	}
	if r := []rune(s); len(r) > 200 {
		s = string(r[:200])
	}
	return s
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	b, _ := json.Marshal(v)
	writeRaw(w, code, b)
}

func writeRaw(w http.ResponseWriter, code int, b []byte) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	w.Write(b)
}
