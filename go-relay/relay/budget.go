package relay

import "sync"

// smallBody is the size up to which a request may use the whole budget.
const smallBody = 64 << 10

// budget caps the memory held by request bodies that are being processed. Signatures can only be
// checked after a body is read, so without a cap anyone can exhaust the memory with large
// requests. Large bodies may use three quarters of it; the rest stays free for normal events.
type budget struct {
	mu   sync.Mutex
	max  int64
	used int64
}

// take reserves n bytes, or reports false when there is no room.
func (b *budget) take(n int64) bool {
	limit := b.max
	if n > smallBody {
		limit = b.max / 4 * 3
	}
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.used+n > limit {
		return false
	}
	b.used += n
	return true
}

func (b *budget) give(n int64) {
	b.mu.Lock()
	b.used -= n
	b.mu.Unlock()
}
