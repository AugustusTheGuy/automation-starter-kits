// Command loadgen sends signed webhooks at a fixed rate and checks what came out the other end.
//
//	loadgen sink                              receives forwarded events and counts them per key
//	loadgen send -url U -sink S -rate 50 ...  sends events, retries failures, prints a JSON report
//	loadgen flood -url U -clients 100 -kb 900 opens many large requests at once, unsigned
//
// The rate is open-loop: a slow relay does not slow the sender down, so an outage shows up as
// failures and not as a quiet pause.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/AugustusTheGuy/automation-starter-kits/go-relay/relay"
)

func main() {
	if len(os.Args) > 1 && os.Args[1] == "sink" {
		log.Fatal(http.ListenAndServe(":8081", newSink()))
	}
	if len(os.Args) > 1 && os.Args[1] == "flood" {
		flood(os.Args[2:])
		return
	}
	fs := flag.NewFlagSet("send", flag.ExitOnError)
	url := fs.String("url", "http://localhost:8080/", "relay URL")
	sinkURL := fs.String("sink", "", "sink URL, to check deliveries (optional)")
	rate := fs.Int("rate", 50, "events per second")
	dur := fs.Duration("duration", 30*time.Second, "how long to send")
	dup := fs.Int("dup-every", 10, "send every Nth event twice at once, to test de-duplication")
	run := fs.String("run", fmt.Sprint(time.Now().Unix()), "run id, a prefix for keys")
	if len(os.Args) < 2 || os.Args[1] != "send" {
		log.Fatal("usage: loadgen sink | loadgen send [flags] | loadgen flood [flags]")
	}
	fs.Parse(os.Args[2:])
	s := &sender{url: *url, secret: os.Getenv("RELAY_HMAC_SECRET"), run: *run,
		// No keep-alive: many separate senders, so every request picks a pod again.
		client: &http.Client{Timeout: 3 * time.Second, Transport: &http.Transport{DisableKeepAlives: true}}}
	if err := s.waitReady(30 * time.Second); err != nil {
		log.Fatal(err)
	}
	rep := s.send(*rate, *dur, *dup)
	if *sinkURL != "" {
		rep.check(*sinkURL, *run)
	}
	json.NewEncoder(os.Stdout).Encode(rep)
}

// flood is a hostile or broken sender: large bodies, many at once, no valid signature.
func flood(args []string) {
	fs := flag.NewFlagSet("flood", flag.ExitOnError)
	url := fs.String("url", "http://localhost:8080/", "relay URL")
	clients := fs.Int("clients", 100, "requests open at the same time")
	kb := fs.Int("kb", 900, "body size")
	dur := fs.Duration("duration", 20*time.Second, "how long")
	fs.Parse(args)
	body := `{"text":"` + strings.Repeat("x", *kb*1024) + `"}`
	client := &http.Client{Timeout: 10 * time.Second, Transport: &http.Transport{DisableKeepAlives: true}}
	codes, mu, end := map[int]int{}, sync.Mutex{}, time.Now().Add(*dur)
	var wg sync.WaitGroup
	for range *clients {
		wg.Go(func() {
			for time.Now().Before(end) {
				code := 0
				if resp, err := client.Post(*url, "application/json", strings.NewReader(body)); err == nil {
					resp.Body.Close()
					code = resp.StatusCode
				}
				mu.Lock()
				codes[code]++
				mu.Unlock()
			}
		})
	}
	wg.Wait()
	json.NewEncoder(os.Stdout).Encode(codes)
}

// ---- sink ----

type sink struct {
	mu   sync.Mutex
	seen map[string]int
}

func newSink() *sink { return &sink{seen: map[string]int{}} }

func (s *sink) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if r.Method == http.MethodPost {
		s.seen[r.Header.Get("Idempotency-Key")]++
		return
	}
	run := r.URL.Query().Get("run") + "-"
	out := map[string]int{}
	for k, n := range s.seen {
		if strings.HasPrefix(k, run) {
			out[k] = n
		}
	}
	json.NewEncoder(w).Encode(out)
}

// ---- sender ----

type sender struct {
	url, secret, run string
	client           *http.Client
	mu               sync.Mutex
	attempts         []attempt
	acked            []string
	gaveUp           int
}

type attempt struct {
	at   time.Time
	took time.Duration
	code int // 0 means no HTTP answer
}

type report struct {
	Start       time.Time          `json:"start"`
	Events      int                `json:"events"`
	Requests    int                `json:"requests"`
	FailedReq   int                `json:"failed_requests"`
	SuccessRate float64            `json:"request_success_rate"`
	GaveUp      int                `json:"events_given_up"`
	Lost        *int               `json:"events_lost,omitempty"`       // acknowledged but never delivered
	Duplicated  *int               `json:"events_duplicated,omitempty"` // delivered more than once
	Codes       map[string]int     `json:"codes"`
	LatencyMS   map[string]float64 `json:"latency_ms"`
	PerSecond   []second           `json:"per_second"`
	acked       []string
}

type second struct {
	T      int     `json:"t"`
	OK     int     `json:"ok"`
	Failed int     `json:"failed"`
	P95    float64 `json:"p95_ms"`
}

// waitReady waits for five good answers in a row. A new pod needs a moment before the cluster's
// network policy knows its address, and that is not the relay's fault.
func (s *sender) waitReady(limit time.Duration) error {
	good := 0
	for end := time.Now().Add(limit); time.Now().Before(end); time.Sleep(100 * time.Millisecond) {
		resp, err := s.client.Get(s.url + "readyz")
		if err != nil {
			good = 0
			continue
		}
		resp.Body.Close()
		if good++; resp.StatusCode == 200 && good >= 5 {
			return nil
		}
	}
	return fmt.Errorf("%s did not become reachable in %v", s.url, limit)
}

func (s *sender) send(rate int, dur time.Duration, dupEvery int) *report {
	start := time.Now()
	var wg sync.WaitGroup
	total := int(dur.Seconds() * float64(rate))
	gap := time.Second / time.Duration(rate)
	for i := range total {
		time.Sleep(time.Until(start.Add(time.Duration(i) * gap)))
		key := fmt.Sprintf("%s-%d", s.run, i)
		copies := 1
		if dupEvery > 0 && i%dupEvery == 0 {
			copies = 2
		}
		for c := range copies {
			wg.Go(func() { s.deliver(key, c == 0) })
		}
	}
	wg.Wait()
	return s.report(start, total)
}

// deliver behaves like a real webhook sender: it retries with the same key for about 30 seconds.
func (s *sender) deliver(key string, count bool) {
	wait := 250 * time.Millisecond
	for range 12 {
		if s.once(key) == 200 {
			if count {
				s.mu.Lock()
				s.acked = append(s.acked, key)
				s.mu.Unlock()
			}
			return
		}
		time.Sleep(wait)
		wait = min(wait*2, 4*time.Second)
	}
	if count {
		s.mu.Lock()
		s.gaveUp++
		s.mu.Unlock()
	}
}

func (s *sender) once(key string) int {
	body := []byte(`{"text":"` + key + `"}`)
	req, _ := http.NewRequest(http.MethodPost, s.url, strings.NewReader(string(body)))
	req.Header.Set("Idempotency-Key", key)
	if s.secret != "" {
		req.Header.Set(relay.SignatureHeader, relay.Sign(s.secret, body))
	}
	a := attempt{at: time.Now()}
	if resp, err := s.client.Do(req); err == nil {
		io.Copy(io.Discard, resp.Body)
		resp.Body.Close()
		a.code = resp.StatusCode
	}
	a.took = time.Since(a.at)
	s.mu.Lock()
	s.attempts = append(s.attempts, a)
	s.mu.Unlock()
	return a.code
}

func (s *sender) report(start time.Time, events int) *report {
	r := &report{Start: start, Events: events, Requests: len(s.attempts), GaveUp: s.gaveUp, Codes: map[string]int{}, acked: s.acked}
	var ok []float64
	bySec := map[int][]attempt{}
	last := 0
	for _, a := range s.attempts {
		r.Codes[fmt.Sprint(a.code)]++
		sec := int(a.at.Sub(start).Seconds())
		last = max(last, sec)
		bySec[sec] = append(bySec[sec], a)
		if a.code == 200 {
			ok = append(ok, ms(a.took))
		} else {
			r.FailedReq++
		}
	}
	r.SuccessRate = 1 - float64(r.FailedReq)/float64(max(1, r.Requests))
	r.LatencyMS = map[string]float64{"p50": quantile(ok, .5), "p95": quantile(ok, .95), "p99": quantile(ok, .99)}
	for t := range last + 1 {
		sec, lat := second{T: t}, []float64{}
		for _, a := range bySec[t] {
			if a.code == 200 {
				sec.OK++
				lat = append(lat, ms(a.took))
			} else {
				sec.Failed++
			}
		}
		sec.P95 = quantile(lat, .95)
		r.PerSecond = append(r.PerSecond, sec)
	}
	return r
}

// check compares what the relay acknowledged with what the sink received.
func (r *report) check(sinkURL, run string) {
	resp, err := http.Get(sinkURL + "?run=" + run)
	if err != nil {
		log.Fatalf("sink: %v", err)
	}
	defer resp.Body.Close()
	var got map[string]int
	if err := json.NewDecoder(resp.Body).Decode(&got); err != nil {
		log.Fatalf("sink: %v", err)
	}
	lost, dup := 0, 0
	for _, k := range r.acked {
		if got[k] == 0 {
			lost++
		}
	}
	for _, n := range got {
		if n > 1 {
			dup++
		}
	}
	r.Lost, r.Duplicated = &lost, &dup
}

func ms(d time.Duration) float64 { return float64(d.Microseconds()) / 1000 }

// quantile uses the nearest-rank method.
func quantile(v []float64, q float64) float64 {
	if len(v) == 0 {
		return 0
	}
	v = slices.Clone(v)
	slices.Sort(v)
	i := int(q*float64(len(v))+0.999999) - 1
	return v[min(max(i, 0), len(v)-1)]
}
