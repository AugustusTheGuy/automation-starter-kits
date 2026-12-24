// Package pgstore keeps Idempotency-Keys in PostgreSQL, so every replica of the relay sees them.
package pgstore

import (
	"context"
	"crypto/rand"
	_ "embed"
	"errors"
	"os"
	"strings"
	"sync"
	"time"

	"github.com/AugustusTheGuy/automation-starter-kits/go-relay/relay"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

// ErrLostClaim means another replica took the key over because this one stopped renewing it.
var ErrLostClaim = errors.New("idempotency claim was taken over")

// Store implements relay.Store.
//
// A claim is a lease that the holder keeps renewing. If a pod dies while it holds a key, the
// lease runs out and the next retry can take the key, so a crash never blocks a key for good.
type Store struct {
	pool    *pgxpool.Pool
	ttl     time.Duration // how long a finished key is remembered
	lease   time.Duration // how long a claim lasts without renewal
	timeout time.Duration // limit for one database call
}

// Open connects to the database in url. It does not fail when the database is down: the relay
// should start anyway and answer 503 for keyed requests until the database is back.
//
// passwordFile may be empty. Otherwise it is read for every new connection, so a password that is
// rotated while the relay runs is picked up without a restart.
func Open(ctx context.Context, url, passwordFile string, ttl time.Duration) (*Store, error) {
	cfg, err := pgxpool.ParseConfig(url)
	if err != nil {
		return nil, err
	}
	cfg.ConnConfig.ConnectTimeout = 2 * time.Second
	cfg.HealthCheckPeriod = 5 * time.Second
	cfg.PingTimeout = time.Second
	if passwordFile != "" {
		cfg.BeforeConnect = func(_ context.Context, c *pgx.ConnConfig) error {
			b, err := os.ReadFile(passwordFile)
			c.Password = strings.TrimRight(string(b), "\r\n")
			return err
		}
	}
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, err
	}
	return &Store{pool: pool, ttl: ttl, lease: 10 * time.Second, timeout: 2 * time.Second}, nil
}

// Close closes the connection pool.
func (s *Store) Close() { s.pool.Close() }

// Migrate creates the table. It is safe to run on every release.
func (s *Store) Migrate(ctx context.Context) error {
	_, err := s.pool.Exec(ctx, schema)
	return err
}

// Purge deletes finished keys older than the TTL and abandoned claims.
func (s *Store) Purge(ctx context.Context) (int64, error) {
	tag, err := s.pool.Exec(ctx, `
		DELETE FROM idempotency_keys
		WHERE (done_at IS NOT NULL AND done_at < now() - $1::interval)
		   OR (done_at IS NULL AND lease_until < now() - $1::interval)`, s.ttl)
	return tag.RowsAffected(), err
}

// Claim implements relay.Store.
func (s *Store) Claim(ctx context.Context, key string) ([]byte, relay.Claim, error) {
	owner := rand.Text()
	wait := 20 * time.Millisecond
	for {
		won, body, err := s.try(ctx, key, owner)
		switch {
		case err != nil:
			return nil, nil, err
		case won:
			c := &claim{s: s, key: key, owner: owner, stop: make(chan struct{})}
			go c.renew()
			return nil, c, nil
		case body != nil:
			return body, nil, nil
		}
		// Another request holds the key, on this replica or another one.
		select {
		case <-ctx.Done():
			return nil, nil, ctx.Err()
		case <-time.After(wait):
		}
		wait = min(wait*2, 250*time.Millisecond)
	}
}

// try takes the key if it is new, expired or abandoned. Otherwise it returns the stored response,
// or nil while the holder is still working.
func (s *Store) try(ctx context.Context, key, owner string) (won bool, body []byte, err error) {
	ctx, cancel := context.WithTimeout(ctx, s.timeout)
	defer cancel()
	// One statement, so two replicas can never both win: the second one waits on the row lock,
	// then sees the first one's lease.
	err = s.pool.QueryRow(ctx, `
		INSERT INTO idempotency_keys AS k (key, owner, lease_until)
		VALUES ($1, $2, now() + $3::interval)
		ON CONFLICT (key) DO UPDATE
		   SET owner = excluded.owner, lease_until = excluded.lease_until, body = NULL, done_at = NULL
		 WHERE (k.done_at IS NULL AND k.lease_until < now())
		    OR k.done_at < now() - $4::interval
		RETURNING true`, key, owner, s.lease, s.ttl).Scan(&won)
	if err == nil {
		return true, nil, nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return false, nil, err
	}
	err = s.pool.QueryRow(ctx, `SELECT body FROM idempotency_keys WHERE key = $1`, key).Scan(&body)
	if errors.Is(err, pgx.ErrNoRows) { // released between the two statements
		return false, nil, nil
	}
	return false, body, err
}

type claim struct {
	s          *Store
	key, owner string
	stop       chan struct{}
	once       sync.Once
	saved      bool
}

// renew extends the lease until the claim is completed or released.
func (c *claim) renew() {
	t := time.NewTicker(c.s.lease / 3)
	defer t.Stop()
	for {
		select {
		case <-c.stop:
			return
		case <-t.C:
			// A failed renewal is not fatal. The next tick tries again, and Complete notices if
			// another replica took the key in the meantime.
			_, _ = c.exec(`UPDATE idempotency_keys SET lease_until = now() + $3::interval
				WHERE key = $1 AND owner = $2 AND done_at IS NULL`, c.s.lease)
		}
	}
}

func (c *claim) Complete(body []byte) error {
	n, err := c.exec(`UPDATE idempotency_keys SET body = $3, done_at = now()
		WHERE key = $1 AND owner = $2 AND done_at IS NULL`, body)
	if err != nil {
		return err
	}
	if n == 0 {
		return ErrLostClaim
	}
	c.saved = true
	return nil
}

func (c *claim) Release() {
	c.once.Do(func() {
		close(c.stop)
		if !c.saved {
			// If this fails the lease simply runs out.
			_, _ = c.exec(`DELETE FROM idempotency_keys WHERE key = $1 AND owner = $2 AND done_at IS NULL`)
		}
	})
}

// exec uses its own context: the claim has to be settled even if the client went away.
func (c *claim) exec(sql string, extra ...any) (int64, error) {
	ctx, cancel := context.WithTimeout(context.Background(), c.s.timeout)
	defer cancel()
	tag, err := c.s.pool.Exec(ctx, sql, append([]any{c.key, c.owner}, extra...)...)
	return tag.RowsAffected(), err
}
