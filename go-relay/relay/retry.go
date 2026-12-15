package relay

import (
	"context"
	"errors"
	"math/rand/v2"
	"time"
)

// RetryPolicy is capped exponential backoff with full jitter.
type RetryPolicy struct {
	MaxAttempts int
	BaseDelay   time.Duration
	MaxDelay    time.Duration
	// Sleep is replaceable in tests. It must return early with ctx.Err() if ctx ends.
	Sleep func(ctx context.Context, d time.Duration) error
}

// DefaultRetry tries 4 times with 200ms base and 5s cap.
func DefaultRetry() RetryPolicy {
	return RetryPolicy{MaxAttempts: 4, BaseDelay: 200 * time.Millisecond, MaxDelay: 5 * time.Second}
}

type permanent struct{ err error }

func (p permanent) Error() string { return p.err.Error() }
func (p permanent) Unwrap() error { return p.err }

// Permanent marks an error as not worth retrying.
func Permanent(err error) error { return permanent{err} }

// Backoff returns the upper bound of the wait before attempt n+1 (n starts at 1).
func (p RetryPolicy) Backoff(n int) time.Duration {
	d := p.BaseDelay << (n - 1)
	if d <= 0 || d > p.MaxDelay {
		d = p.MaxDelay
	}
	return d
}

// Do runs fn until it succeeds, returns a Permanent error, ctx ends, or attempts run out.
// It returns the number of attempts made and the last error.
func Do(ctx context.Context, p RetryPolicy, fn func() error) (int, error) {
	sleep := p.Sleep
	if sleep == nil {
		sleep = func(ctx context.Context, d time.Duration) error {
			t := time.NewTimer(d)
			defer t.Stop()
			select {
			case <-ctx.Done():
				return ctx.Err()
			case <-t.C:
				return nil
			}
		}
	}
	var err error
	for n := 1; n <= p.MaxAttempts; n++ {
		if err = fn(); err == nil {
			return n, nil
		}
		var perm permanent
		if errors.As(err, &perm) {
			return n, perm.err
		}
		if n == p.MaxAttempts {
			break
		}
		wait := time.Duration(rand.Int64N(int64(p.Backoff(n)) + 1))
		if serr := sleep(ctx, wait); serr != nil {
			return n, serr
		}
	}
	return p.MaxAttempts, err
}
