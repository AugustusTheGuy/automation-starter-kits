package relay

import (
	"fmt"
	"io"
	"net/http"
	"sort"
	"strconv"
	"sync"
	"time"
)

// Bucket bounds in seconds. 0.1 is there because the latency objective is 100 ms.
var latencyBuckets = []float64{0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10}

// histogram is a Prometheus histogram of request time, one series per status code.
type histogram struct {
	mu     sync.Mutex
	byCode map[int]*series
}

type series struct {
	counts [12]uint64 // len(latencyBuckets) + the overflow bucket
	sum    float64
	total  uint64
}

func (h *histogram) observe(code int, d time.Duration) {
	v := d.Seconds()
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.byCode == nil {
		h.byCode = map[int]*series{}
	}
	s := h.byCode[code]
	if s == nil {
		s = &series{}
		h.byCode[code] = s
	}
	s.counts[sort.SearchFloat64s(latencyBuckets, v)]++
	s.sum += v
	s.total++
}

func (h *histogram) write(w io.Writer) {
	h.mu.Lock()
	defer h.mu.Unlock()
	fmt.Fprintln(w, "# TYPE relay_request_duration_seconds histogram")
	codes := make([]int, 0, len(h.byCode))
	for c := range h.byCode {
		codes = append(codes, c)
	}
	sort.Ints(codes)
	for _, c := range codes {
		s, cum := h.byCode[c], uint64(0)
		for i, le := range latencyBuckets {
			cum += s.counts[i]
			fmt.Fprintf(w, "relay_request_duration_seconds_bucket{code=\"%d\",le=\"%s\"} %d\n", c, strconv.FormatFloat(le, 'g', -1, 64), cum)
		}
		fmt.Fprintf(w, "relay_request_duration_seconds_bucket{code=\"%d\",le=\"+Inf\"} %d\n", c, s.total)
		fmt.Fprintf(w, "relay_request_duration_seconds_sum{code=\"%d\"} %g\n", c, s.sum)
		fmt.Fprintf(w, "relay_request_duration_seconds_count{code=\"%d\"} %d\n", c, s.total)
	}
}

// recorder remembers the status code a handler wrote.
type recorder struct {
	http.ResponseWriter
	code int
}

func (r *recorder) WriteHeader(code int) {
	r.code = code
	r.ResponseWriter.WriteHeader(code)
}
