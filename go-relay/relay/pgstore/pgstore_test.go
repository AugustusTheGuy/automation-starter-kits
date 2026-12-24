package pgstore

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/AugustusTheGuy/automation-starter-kits/go-relay/relay"
)

var bg = context.Background()

// open returns a store on a real PostgreSQL server, as one replica would have.
func open(t *testing.T) *Store {
	t.Helper()
	url := os.Getenv("TEST_DATABASE_URL")
	if url == "" {
		if os.Getenv("CI") != "" {
			t.Fatal("TEST_DATABASE_URL must be set in CI")
		}
		t.Skip("set TEST_DATABASE_URL to run")
	}
	s, err := Open(bg, url, "", time.Hour)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.Close)
	if err := s.Migrate(bg); err != nil {
		t.Fatal(err)
	}
	return s
}

func mustClaim(t *testing.T, s *Store, key string) *claim {
	t.Helper()
	_, c, err := s.Claim(bg, key)
	if err != nil || c == nil {
		t.Fatalf("claim %q: %v, %v", key, c, err)
	}
	return c.(*claim)
}

func TestReplayOnAnotherReplica(t *testing.T) {
	a, b, key := open(t), open(t), t.Name()+time.Now().String()
	c := mustClaim(t, a, key)
	if err := c.Complete([]byte(`{"ok":true}`)); err != nil {
		t.Fatal(err)
	}
	c.Release() // must not delete a finished key
	body, again, err := b.Claim(bg, key)
	if err != nil || again != nil || string(body) != `{"ok":true}` {
		t.Fatalf("got %q, %v, %v", body, again, err)
	}
}

func TestReleaseLetsARetryIn(t *testing.T) {
	a, b, key := open(t), open(t), t.Name()+time.Now().String()
	mustClaim(t, a, key).Release()
	mustClaim(t, b, key).Release()
}

func TestWaitingEndsWithTheRequest(t *testing.T) {
	a, b, key := open(t), open(t), t.Name()+time.Now().String()
	defer mustClaim(t, a, key).Release()
	ctx, cancel := context.WithTimeout(bg, 100*time.Millisecond)
	defer cancel()
	if _, c, err := b.Claim(ctx, key); c != nil || !errors.Is(err, context.DeadlineExceeded) {
		t.Fatalf("got %v, %v", c, err)
	}
}

// A pod that dies stops renewing. The key must become free, and the dead pod's late answer,
// if it was only frozen, must not overwrite the new one.
func TestCrashedHolderIsReplaced(t *testing.T) {
	a, b, key := open(t), open(t), t.Name()+time.Now().String()
	a.lease = 300 * time.Millisecond
	dead := mustClaim(t, a, key)
	dead.once.Do(func() { close(dead.stop) }) // stop renewing without releasing
	start := time.Now()
	next := mustClaim(t, b, key)
	if waited := time.Since(start); waited < 200*time.Millisecond || waited > 3*time.Second {
		t.Fatalf("took over after %v", waited)
	}
	if err := dead.Complete([]byte("old")); !errors.Is(err, ErrLostClaim) {
		t.Fatalf("late Complete: %v", err)
	}
	if err := next.Complete([]byte("new")); err != nil {
		t.Fatal(err)
	}
	next.Release()
	if body, _, _ := a.Claim(bg, key); string(body) != "new" {
		t.Fatalf("stored %q", body)
	}
}

func TestLongWorkKeepsItsClaim(t *testing.T) {
	a, b, key := open(t), open(t), t.Name()+time.Now().String()
	a.lease = 300 * time.Millisecond
	c := mustClaim(t, a, key)
	ctx, cancel := context.WithTimeout(bg, time.Second) // over three leases
	defer cancel()
	if _, stolen, _ := b.Claim(ctx, key); stolen != nil {
		t.Fatal("a renewed claim was taken over")
	}
	if err := c.Complete([]byte("x")); err != nil {
		t.Fatal(err)
	}
	c.Release()
}

func TestExpiredKeyIsForgottenAndPurged(t *testing.T) {
	s, key := open(t), t.Name()+time.Now().String()
	c := mustClaim(t, s, key)
	if err := c.Complete([]byte("x")); err != nil {
		t.Fatal(err)
	}
	c.Release()
	if _, err := s.pool.Exec(bg, `UPDATE idempotency_keys SET done_at = now() - interval '2 hours' WHERE key = $1`, key); err != nil {
		t.Fatal(err)
	}
	mustClaim(t, s, key).Release()
	if _, err := s.pool.Exec(bg, `INSERT INTO idempotency_keys VALUES ($1, 'x', now(), 'x', now() - interval '2 hours')`, key); err != nil {
		t.Fatal(err)
	}
	if n, err := s.Purge(bg); err != nil || n < 1 {
		t.Fatalf("purged %d, %v", n, err)
	}
}

// Three replicas, sixty concurrent copies of one event: the downstream system sees it once.
func TestConcurrentDuplicatesAcrossReplicas(t *testing.T) {
	var hits atomic.Int32
	down := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		hits.Add(1)
		time.Sleep(100 * time.Millisecond)
	}))
	defer down.Close()
	var replicas []*relay.Server
	for range 3 {
		replicas = append(replicas, relay.New(relay.Config{Store: open(t), ForwardURL: down.URL}))
	}
	key := t.Name() + time.Now().String()
	var replays atomic.Int32
	var wg sync.WaitGroup
	for i := range 60 {
		wg.Go(func() {
			r := httptest.NewRequest("POST", "/", strings.NewReader(`{"text":"x"}`))
			r.Header.Set("Idempotency-Key", key)
			w := httptest.NewRecorder()
			replicas[i%3].ServeHTTP(w, r)
			if w.Code != 200 {
				t.Errorf("code %d: %s", w.Code, w.Body)
			}
			if w.Header().Get("Idempotent-Replay") == "true" {
				replays.Add(1)
			}
		})
	}
	wg.Wait()
	if hits.Load() != 1 || replays.Load() != 59 {
		t.Fatalf("downstream hits %d, replays %d", hits.Load(), replays.Load())
	}
}

func TestDatabaseDownFailsFast(t *testing.T) {
	s, err := Open(bg, "postgres://x:x@127.0.0.1:1/x?sslmode=disable", "", time.Hour)
	if err != nil {
		t.Fatalf("Open must not need a live database: %v", err)
	}
	defer s.Close()
	start := time.Now()
	if _, c, err := s.Claim(bg, "k"); c != nil || err == nil {
		t.Fatal("claimed a key without a database")
	}
	if d := time.Since(start); d > 3*time.Second {
		t.Fatalf("took %v", d)
	}
}

func TestRotatedPassword(t *testing.T) {
	open(t) // skips without a database
	u, err := url.Parse(os.Getenv("TEST_DATABASE_URL"))
	if err != nil {
		t.Fatal(err)
	}
	password, _ := u.User.Password()
	u.User = url.User(u.User.Username())
	file := filepath.Join(t.TempDir(), "password")
	write := func(p string) {
		if err := os.WriteFile(file, []byte(p+"\n"), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	write("no longer valid")
	s, err := Open(bg, u.String(), file, time.Hour)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.Close)
	if _, _, err := s.Claim(bg, t.Name()); err == nil {
		t.Fatal("the old password still works, so this test proves nothing")
	}
	write(password)
	mustClaim(t, s, t.Name()+time.Now().String()).Release()
}
