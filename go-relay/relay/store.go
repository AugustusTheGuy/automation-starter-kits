package relay

import (
	"context"
	"sync"
	"time"
)

// Store remembers the response to each successful Idempotency-Key.
type Store interface {
	// Claim reserves key for the caller, or returns the stored response with a nil Claim. If
	// another request holds the key, it waits for that request or for ctx to end.
	Claim(ctx context.Context, key string) (body []byte, c Claim, err error)
}

// Claim is a reserved key. Release must always be called; after Complete it does nothing.
type Claim interface {
	Complete(body []byte) error
	Release()
}

// MemoryStore keeps keys in one process. Replicas do not share it, so run one replica with it.
type MemoryStore struct {
	ttl  time.Duration
	max  int
	now  func() time.Time
	mu   sync.Mutex // guards done and inFlight
	done map[string]stored
	// inFlight holds a channel per key being processed, closed when it finishes.
	inFlight map[string]chan struct{}
}

type stored struct {
	body []byte
	at   time.Time
}

// NewMemoryStore keeps up to max keys, each for ttl.
func NewMemoryStore(ttl time.Duration, max int) *MemoryStore {
	return &MemoryStore{ttl: ttl, max: max, now: time.Now, done: map[string]stored{}, inFlight: map[string]chan struct{}{}}
}

// Claim implements Store.
func (m *MemoryStore) Claim(ctx context.Context, key string) ([]byte, Claim, error) {
	for {
		m.mu.Lock()
		if v, ok := m.done[key]; ok {
			if m.now().Sub(v.at) <= m.ttl {
				m.mu.Unlock()
				return v.body, nil, nil
			}
			delete(m.done, key)
		}
		busy, ok := m.inFlight[key]
		if !ok {
			m.inFlight[key] = make(chan struct{})
			m.mu.Unlock()
			return nil, &memoryClaim{m: m, key: key}, nil
		}
		m.mu.Unlock()
		select {
		case <-busy:
		case <-ctx.Done():
			return nil, nil, ctx.Err()
		}
	}
}

type memoryClaim struct {
	m    *MemoryStore
	key  string
	once sync.Once
}

func (c *memoryClaim) Complete(body []byte) error {
	c.m.remember(c.key, stored{body: body, at: c.m.now()})
	return nil
}

func (c *memoryClaim) Release() {
	c.once.Do(func() {
		c.m.mu.Lock()
		defer c.m.mu.Unlock()
		close(c.m.inFlight[c.key])
		delete(c.m.inFlight, c.key)
	})
}

func (m *MemoryStore) remember(key string, v stored) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if len(m.done) >= m.max {
		// Evict expired keys first, then the oldest one.
		var oldestK string
		var oldestT time.Time
		for k, e := range m.done {
			if m.now().Sub(e.at) > m.ttl {
				delete(m.done, k)
				continue
			}
			if oldestK == "" || e.at.Before(oldestT) {
				oldestK, oldestT = k, e.at
			}
		}
		if len(m.done) >= m.max && oldestK != "" {
			delete(m.done, oldestK)
		}
	}
	m.done[key] = v
}
