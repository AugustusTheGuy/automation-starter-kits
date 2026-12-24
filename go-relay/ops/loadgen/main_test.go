package main

import (
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
	"time"

	"github.com/AugustusTheGuy/automation-starter-kits/go-relay/relay"
)

func run(t *testing.T, h http.Handler, sinkURL string) *report {
	t.Helper()
	srv := httptest.NewServer(h)
	defer srv.Close()
	s := &sender{url: srv.URL, secret: "k", run: "t", client: srv.Client()}
	r := s.send(100, 500*time.Millisecond, 10)
	r.check(sinkURL, "t")
	return r
}

func TestHealthyRelayLosesAndDuplicatesNothing(t *testing.T) {
	down := httptest.NewServer(newSink())
	defer down.Close()
	r := run(t, relay.New(relay.Config{HMACSecret: "k", ForwardURL: down.URL}), down.URL)
	if r.Events != 50 || r.Requests != 55 || r.FailedReq != 0 || *r.Lost != 0 || *r.Duplicated != 0 {
		t.Fatalf("%+v lost %d dup %d", r, *r.Lost, *r.Duplicated)
	}
}

// The checks must be able to fail: this relay acknowledges everything, drops one event in five
// and forwards duplicates.
func TestBrokenRelayIsCaught(t *testing.T) {
	down := httptest.NewServer(newSink())
	defer down.Close()
	var n atomic.Int32
	r := run(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if n.Add(1)%5 == 0 {
			return
		}
		req, _ := http.NewRequest("POST", down.URL, nil)
		req.Header.Set("Idempotency-Key", r.Header.Get("Idempotency-Key"))
		if resp, err := http.DefaultClient.Do(req); err == nil {
			resp.Body.Close()
		}
	}), down.URL)
	if *r.Lost == 0 || *r.Duplicated == 0 {
		t.Fatalf("lost %d, duplicated %d: the report missed it", *r.Lost, *r.Duplicated)
	}
}

func TestRetriesAreCountedAsFailedRequests(t *testing.T) {
	down := httptest.NewServer(newSink())
	defer down.Close()
	var n atomic.Int32
	r := run(t, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if n.Add(1) <= 5 {
			w.WriteHeader(503)
		}
	}), down.URL)
	if r.FailedReq != 5 || r.GaveUp != 0 || r.Codes["503"] != 5 {
		t.Fatalf("%+v", r)
	}
}

func TestQuantile(t *testing.T) {
	v := []float64{4, 1, 3, 2}
	if quantile(v, .5) != 2 || quantile(v, .95) != 4 || quantile(nil, .5) != 0 || v[0] != 4 {
		t.Fatal(quantile(v, .5), quantile(v, .95), v)
	}
}
