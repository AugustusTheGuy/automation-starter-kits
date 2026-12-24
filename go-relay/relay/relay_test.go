package relay

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func noSleep(context.Context, time.Duration) error { return nil }

func newTest(t *testing.T, mod func(*Config)) (*Server, Config) {
	t.Helper()
	d := t.TempDir()
	cfg := Config{OutPath: filepath.Join(d, "runs.jsonl"), KillPath: filepath.Join(d, "KILL"),
		Retry: RetryPolicy{MaxAttempts: 3, BaseDelay: time.Millisecond, MaxDelay: time.Millisecond, Sleep: noSleep}}
	if mod != nil {
		mod(&cfg)
	}
	return New(cfg), cfg
}

func do(h http.Handler, method, body string, hdr map[string]string) *httptest.ResponseRecorder {
	r := httptest.NewRequest(method, "/", strings.NewReader(body))
	for k, v := range hdr {
		r.Header.Set(k, v)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w
}

func rows(t *testing.T, path string) []map[string]any {
	t.Helper()
	f, err := os.Open(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil
	}
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	var out []map[string]any
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		var m map[string]any
		if err := json.Unmarshal(sc.Bytes(), &m); err != nil {
			t.Fatal(err)
		}
		out = append(out, m)
	}
	return out
}

func TestPostValidation(t *testing.T) {
	cases := []struct {
		name, body string
		code       int
		errMsg     string
	}{
		{"object", `{"text":"hi"}`, 200, ""},
		{"empty body is {}", "", 200, ""},
		{"invalid json", "not json", 400, "invalid json"},
		{"array", "[1,2]", 400, "json object required"},
		{"string", `"x"`, 400, "json object required"},
		{"trailing data", `{"a":1}{"b":2}`, 400, "invalid json"},
		{"trailing brace", `{"a":1}}`, 400, "invalid json"},
		{"trailing bracket", `{"a":1}]`, 400, "invalid json"},
		{"trailing space", "{\"a\":1} \n", 200, ""},
		{"null", "null", 400, "json object required"},
		{"too large", `{"text":"` + strings.Repeat("a", MaxBody) + `"}`, 413, "body too large"},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			s, _ := newTest(t, nil)
			w := do(s, "POST", tc.body, nil)
			if w.Code != tc.code {
				t.Fatalf("code %d want %d: %s", w.Code, tc.code, w.Body)
			}
			if tc.errMsg != "" && !strings.Contains(w.Body.String(), tc.errMsg) {
				t.Fatalf("body %s missing %q", w.Body, tc.errMsg)
			}
		})
	}
}

func TestEchoTruncatedAndLogged(t *testing.T) {
	s, cfg := newTest(t, nil)
	w := do(s, "POST", `{"text":"`+strings.Repeat("é", 300)+`"}`, nil)
	if w.Code != 200 {
		t.Fatal(w.Code)
	}
	r := rows(t, cfg.OutPath)
	if len(r) != 1 || len([]rune(r[0]["echo"].(string))) != 200 {
		t.Fatalf("rows %v", r)
	}
}

func TestHealthAndKill(t *testing.T) {
	s, cfg := newTest(t, nil)
	if w := do(s, "GET", "", nil); w.Code != 200 {
		t.Fatal(w.Code)
	}
	os.WriteFile(cfg.KillPath, nil, 0o644)
	for _, m := range []string{"GET", "POST"} {
		if w := do(s, m, "{}", nil); w.Code != 503 {
			t.Fatalf("%s: %d", m, w.Code)
		}
	}
	if len(rows(t, cfg.OutPath)) != 0 {
		t.Fatal("killed relay wrote a row")
	}
}

func TestBearerToken(t *testing.T) {
	s, _ := newTest(t, func(c *Config) { c.Token = "t0k" })
	if w := do(s, "POST", "{}", nil); w.Code != 401 {
		t.Fatal(w.Code)
	}
	if w := do(s, "POST", "{}", map[string]string{"Authorization": "Bearer wrong"}); w.Code != 401 {
		t.Fatal(w.Code)
	}
	if w := do(s, "POST", "{}", map[string]string{"Authorization": "Bearer t0k"}); w.Code != 200 {
		t.Fatal(w.Code)
	}
}

func TestHMAC(t *testing.T) {
	const secret = "test-secret"
	s, _ := newTest(t, func(c *Config) { c.HMACSecret = secret })
	body := `{"text":"signed"}`
	cases := []struct {
		name, sig string
		code      int
	}{
		{"valid", Sign(secret, []byte(body)), 200},
		{"missing", "", 401},
		{"wrong secret", Sign("other", []byte(body)), 401},
		{"tampered body sig", Sign(secret, []byte(body+" ")), 401},
		{"no prefix", strings.TrimPrefix(Sign(secret, []byte(body)), "sha256="), 401},
		{"not hex", "sha256=zz", 401},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if w := do(s, "POST", body, map[string]string{SignatureHeader: tc.sig}); w.Code != tc.code {
				t.Fatalf("code %d want %d", w.Code, tc.code)
			}
		})
	}
}

func TestIdempotencyReplay(t *testing.T) {
	s, cfg := newTest(t, nil)
	h := map[string]string{"Idempotency-Key": "evt-1"}
	a := do(s, "POST", `{"text":"first"}`, h)
	b := do(s, "POST", `{"text":"second"}`, h)
	if a.Code != 200 || b.Code != 200 || a.Body.String() != b.Body.String() {
		t.Fatalf("a=%d %s b=%d %s", a.Code, a.Body, b.Code, b.Body)
	}
	if b.Header().Get("Idempotent-Replay") != "true" {
		t.Fatal("missing replay header")
	}
	if n := len(rows(t, cfg.OutPath)); n != 1 {
		t.Fatalf("logged %d rows, want 1", n)
	}
	if c := do(s, "POST", `{"text":"x"}`, map[string]string{"Idempotency-Key": "evt-2"}); c.Code != 200 || c.Header().Get("Idempotent-Replay") != "" {
		t.Fatal("different key replayed")
	}
}

// Duplicates that arrive while the first request is still being forwarded must not be forwarded again.
func TestIdempotencyConcurrentDuplicates(t *testing.T) {
	const dup = 8
	var hits atomic.Int32
	started, finish := make(chan struct{}), make(chan struct{})
	down := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if hits.Add(1) == 1 {
			close(started)
		}
		<-finish
	}))
	defer down.Close()
	s, cfg := newTest(t, func(c *Config) { c.ForwardURL = down.URL })
	h := map[string]string{"Idempotency-Key": "same"}
	results := make(chan *httptest.ResponseRecorder, dup)
	go func() { results <- do(s, "POST", `{"text":"x"}`, h) }()
	<-started
	for i := 1; i < dup; i++ {
		go func() { results <- do(s, "POST", `{"text":"x"}`, h) }()
	}
	time.Sleep(50 * time.Millisecond) // let the duplicates arrive while the first is in flight
	close(finish)
	replays := 0
	for i := 0; i < dup; i++ {
		w := <-results
		if w.Code != 200 {
			t.Fatalf("code %d: %s", w.Code, w.Body)
		}
		if w.Header().Get("Idempotent-Replay") == "true" {
			replays++
		}
	}
	if hits.Load() != 1 || replays != dup-1 || len(rows(t, cfg.OutPath)) != 1 {
		t.Fatalf("hits %d replays %d rows %d", hits.Load(), replays, len(rows(t, cfg.OutPath)))
	}
	if n := len(s.cfg.Store.(*MemoryStore).inFlight); n != 0 {
		t.Fatalf("%d keys still reserved", n)
	}
}

// A failed forward must not be replayed: the sender's retry gets a new attempt.
func TestIdempotencyFailureCanBeRetried(t *testing.T) {
	var up atomic.Bool
	down := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !up.Load() {
			w.WriteHeader(503)
		}
	}))
	defer down.Close()
	s, _ := newTest(t, func(c *Config) { c.ForwardURL = down.URL })
	h := map[string]string{"Idempotency-Key": "evt-9"}
	if w := do(s, "POST", "{}", h); w.Code != 502 {
		t.Fatal(w.Code)
	}
	up.Store(true)
	if w := do(s, "POST", "{}", h); w.Code != 200 || w.Header().Get("Idempotent-Replay") != "" {
		t.Fatalf("retry after a failure: code %d replay %q", w.Code, w.Header().Get("Idempotent-Replay"))
	}
	if w := do(s, "POST", "{}", h); w.Code != 200 || w.Header().Get("Idempotent-Replay") != "true" {
		t.Fatalf("success was not remembered: code %d", w.Code)
	}
}

func TestIdempotencyWaitEndsWithTheRequest(t *testing.T) {
	s, _ := newTest(t, nil)
	if _, c, err := s.cfg.Store.Claim(context.Background(), "k"); c == nil || err != nil {
		t.Fatal(c, err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	r := httptest.NewRequest("POST", "/", strings.NewReader("{}")).WithContext(ctx)
	r.Header.Set("Idempotency-Key", "k")
	w := httptest.NewRecorder()
	s.ServeHTTP(w, r)
	if w.Code != 503 {
		t.Fatal(w.Code)
	}
}

func TestIdempotencyTTLAndEviction(t *testing.T) {
	s, cfg := newTest(t, func(c *Config) { c.IdemTTL = time.Minute; c.IdemMax = 2 })
	now := time.Unix(1_800_000_000, 0)
	m := s.cfg.Store.(*MemoryStore)
	m.now = func() time.Time { return now }
	do(s, "POST", "{}", map[string]string{"Idempotency-Key": "k"})
	now = now.Add(2 * time.Minute)
	if w := do(s, "POST", "{}", map[string]string{"Idempotency-Key": "k"}); w.Header().Get("Idempotent-Replay") != "" {
		t.Fatal("expired key replayed")
	}
	for _, k := range []string{"a", "b", "c"} {
		now = now.Add(time.Second)
		do(s, "POST", "{}", map[string]string{"Idempotency-Key": k})
	}
	if len(m.done) > 2 {
		t.Fatalf("map grew to %d", len(m.done))
	}
	if n := len(rows(t, cfg.OutPath)); n != 5 {
		t.Fatalf("rows %d", n)
	}
}

func TestForwardRetriesThenSucceeds(t *testing.T) {
	var hits atomic.Int32
	down := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if hits.Add(1) < 3 {
			w.WriteHeader(503)
			return
		}
		if r.Header.Get("Idempotency-Key") != "fw-1" {
			t.Errorf("idempotency key not forwarded")
		}
		w.WriteHeader(200)
	}))
	defer down.Close()
	s, cfg := newTest(t, func(c *Config) { c.ForwardURL = down.URL })
	w := do(s, "POST", `{"text":"go"}`, map[string]string{"Idempotency-Key": "fw-1"})
	if w.Code != 200 || hits.Load() != 3 {
		t.Fatalf("code %d hits %d", w.Code, hits.Load())
	}
	r := rows(t, cfg.OutPath)
	if r[0]["attempts"].(float64) != 3 || r[0]["forwarded"] != true {
		t.Fatalf("row %v", r[0])
	}
	// replay must not forward again
	do(s, "POST", `{"text":"go"}`, map[string]string{"Idempotency-Key": "fw-1"})
	if hits.Load() != 3 {
		t.Fatal("replay forwarded again")
	}
}

func TestForwardGivesUp(t *testing.T) {
	var hits atomic.Int32
	down := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { hits.Add(1); w.WriteHeader(500) }))
	defer down.Close()
	s, cfg := newTest(t, func(c *Config) { c.ForwardURL = down.URL })
	if w := do(s, "POST", "{}", nil); w.Code != 502 {
		t.Fatal(w.Code)
	}
	if hits.Load() != 3 {
		t.Fatalf("hits %d want 3", hits.Load())
	}
	if r := rows(t, cfg.OutPath); r[0]["ok"] != false {
		t.Fatalf("failure row not logged: %v", r)
	}
}

func TestForwardNoRetryOn4xx(t *testing.T) {
	var hits atomic.Int32
	down := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { hits.Add(1); w.WriteHeader(422) }))
	defer down.Close()
	s, _ := newTest(t, func(c *Config) { c.ForwardURL = down.URL })
	if w := do(s, "POST", "{}", nil); w.Code != 502 || hits.Load() != 1 {
		t.Fatalf("code %d hits %d", w.Code, hits.Load())
	}
}

func TestRetryBackoffAndContext(t *testing.T) {
	p := RetryPolicy{MaxAttempts: 5, BaseDelay: 100 * time.Millisecond, MaxDelay: 300 * time.Millisecond}
	want := []time.Duration{100, 200, 300, 300}
	for i, w := range want {
		if got := p.Backoff(i + 1); got != w*time.Millisecond {
			t.Fatalf("backoff(%d)=%v want %v", i+1, got, w*time.Millisecond)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	n, err := Do(ctx, p, func() error { return errors.New("boom") })
	if n != 1 || !errors.Is(err, context.Canceled) {
		t.Fatalf("n=%d err=%v", n, err)
	}
}

func TestMetrics(t *testing.T) {
	s, _ := newTest(t, nil)
	do(s, "POST", "{}", nil)
	do(s, "POST", "bad", nil)
	r := httptest.NewRequest("GET", "/metrics", nil)
	w := httptest.NewRecorder()
	s.ServeHTTP(w, r)
	for _, want := range []string{"relay_post_requests_total 2", "relay_accepted_total 1", "relay_rejected_total 1"} {
		if !strings.Contains(w.Body.String(), want) {
			t.Fatalf("metrics missing %q:\n%s", want, w.Body)
		}
	}
}

func get(h http.Handler, path string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("GET", path, nil))
	return w
}

func TestProbes(t *testing.T) {
	s, cfg := newTest(t, nil)
	if get(s, "/livez").Code != 200 || get(s, "/readyz").Code != 200 {
		t.Fatal("a healthy relay must be live and ready")
	}
	if err := os.WriteFile(cfg.KillPath, nil, 0o600); err != nil {
		t.Fatal(err)
	}
	// Restarting the container would not lift the kill switch, so it must stay live.
	if get(s, "/livez").Code != 200 || get(s, "/readyz").Code != 503 {
		t.Fatal("killed relay: want live but not ready")
	}
	os.Remove(cfg.KillPath)
	s.Drain()
	if get(s, "/livez").Code != 200 || get(s, "/readyz").Code != 503 {
		t.Fatal("draining relay: want live but not ready")
	}
	if w := do(s, "POST", "{}", nil); w.Code != 200 {
		t.Fatalf("draining relay must finish late requests, got %d", w.Code)
	}
}

type downStore struct{}

func (downStore) Claim(context.Context, string) ([]byte, Claim, error) {
	return nil, nil, errors.New("connection refused")
}

func TestStoreDownFailsClosedButOnlyForKeyedRequests(t *testing.T) {
	s, cfg := newTest(t, func(c *Config) { c.Store = downStore{} })
	w := do(s, "POST", "{}", map[string]string{"Idempotency-Key": "k"})
	if w.Code != 503 || w.Header().Get("Retry-After") == "" {
		t.Fatalf("keyed request: code %d, headers %v", w.Code, w.Header())
	}
	if n := len(rows(t, cfg.OutPath)); n != 0 {
		t.Fatalf("processed %d requests without the store", n)
	}
	if w := do(s, "POST", "{}", nil); w.Code != 200 {
		t.Fatalf("request without a key: %d", w.Code)
	}
	if get(s, "/readyz").Code != 200 {
		t.Fatal("a shared database outage must not make every replica unready")
	}
	if m := get(s, "/metrics").Body.String(); !strings.Contains(m, "relay_store_errors_total 1") {
		t.Fatal(m)
	}
}

func TestLatencyHistogram(t *testing.T) {
	var h histogram
	h.observe(200, 3*time.Millisecond)
	h.observe(200, 100*time.Millisecond) // on a bucket edge: le means "less than or equal"
	h.observe(200, time.Minute)
	h.observe(503, time.Millisecond)
	var b strings.Builder
	h.write(&b)
	for _, want := range []string{
		`_bucket{code="200",le="0.005"} 1`, `_bucket{code="200",le="0.05"} 1`, `_bucket{code="200",le="0.1"} 2`,
		`_bucket{code="200",le="10"} 2`, `_bucket{code="200",le="+Inf"} 3`, `_count{code="200"} 3`, `_count{code="503"} 1`,
	} {
		if !strings.Contains(b.String(), want) {
			t.Errorf("missing %q in:\n%s", want, b.String())
		}
	}
}

// slowBody hands out its first byte, then waits, like a sender that never finishes.
type slowBody struct{ started, finish chan struct{} }

func (b *slowBody) Read(p []byte) (int, error) {
	select {
	case <-b.started:
		<-b.finish
		return 0, io.EOF
	default:
		close(b.started)
		p[0] = '{'
		return 1, nil
	}
}

func TestLargeBodiesCannotUseAllTheMemory(t *testing.T) {
	s, _ := newTest(t, func(c *Config) { c.MaxInFlight = 4_000_000 })
	finish := make(chan struct{})
	post := func(n int64, body io.Reader) *httptest.ResponseRecorder {
		r := httptest.NewRequest("POST", "/", body)
		r.ContentLength = n
		w := httptest.NewRecorder()
		s.ServeHTTP(w, r)
		return w
	}
	var wg sync.WaitGroup
	for range 3 { // three quarters of the budget
		b := &slowBody{make(chan struct{}), finish}
		wg.Go(func() { post(MaxBody, b) })
		<-b.started
	}
	if w := post(MaxBody, strings.NewReader("{}")); w.Code != 429 || w.Header().Get("Retry-After") == "" {
		t.Fatalf("fourth large body: %d", w.Code)
	}
	if w := post(-1, strings.NewReader("{}")); w.Code != 429 {
		t.Fatalf("body of unknown size: %d", w.Code)
	}
	if w := post(2, strings.NewReader("{}")); w.Code != 200 {
		t.Fatalf("a normal event must still get in: %d", w.Code)
	}
	close(finish)
	wg.Wait()
	if s.bodies.used != 0 {
		t.Fatalf("%d bytes never given back", s.bodies.used)
	}
	if w := post(MaxBody, strings.NewReader("{}")); w.Code != 200 {
		t.Fatalf("after the slow senders left: %d", w.Code)
	}
}
