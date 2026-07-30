package aqoe_test

import (
	"strings"
	"sync"
	"testing"

	"aqoe"
)

// ── Mock infrastructure ───────────────────────────────────────────────────────

type mock struct {
	mu         sync.Mutex
	queue      []mockResp
	lastMethod string
	lastURL    string
	lastAuth   string
	lastBody   string
}

type mockResp struct {
	status int
	body   string
}

func (m *mock) push(status int, body string) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.queue = append(m.queue, mockResp{status, body})
}

func (m *mock) fn() aqoe.HTTPFunc {
	return func(method, url string, headers map[string]string, body string) (int, string, error) {
		m.mu.Lock()
		defer m.mu.Unlock()
		m.lastMethod = method
		m.lastURL = url
		m.lastAuth = headers["Authorization"]
		if m.lastAuth == "" {
			m.lastAuth = headers["X-License-Key"]
		}
		m.lastBody = body
		if len(m.queue) == 0 {
			return 200, "{}", nil
		}
		r := m.queue[0]
		m.queue = m.queue[1:]
		return r.status, r.body, nil
	}
}

func newClient(m *mock) *aqoe.Client {
	return aqoe.NewWithTransport("http://localhost:8000", "aqoe_test_key", m.fn())
}

// ── Tests ─────────────────────────────────────────────────────────────────────

func TestComputeHappyPath(t *testing.T) {
	m := &mock{}
	m.push(200, `{"probability":0.9375,"engine":"rust_native","computation_ms":0.05}`)
	c := newClient(m)
	r, err := c.Compute(100, 1.0)
	if err != nil {
		t.Fatal(err)
	}
	if r.Engine != "rust_native" {
		t.Errorf("engine: got %q", r.Engine)
	}
	if m.lastMethod != "POST" {
		t.Errorf("method: got %q", m.lastMethod)
	}
	if !strings.Contains(m.lastURL, "/api/v1/optimize") {
		t.Errorf("URL missing /api/v1/optimize: %s", m.lastURL)
	}
	if !strings.Contains(m.lastAuth, "Bearer") {
		t.Errorf("auth header missing Bearer: %s", m.lastAuth)
	}
}

func TestComputeUnauthorized(t *testing.T) {
	m := &mock{}
	m.push(401, `{"detail":"unauthorized"}`)
	c := newClient(m)
	_, err := c.Compute(100, 1.0)
	if err == nil {
		t.Fatal("expected error")
	}
	ae, ok := err.(*aqoe.AqoeError)
	if !ok || ae.Status != 401 {
		t.Errorf("expected AqoeError{401}, got %v", err)
	}
}

func TestLicenseKeyAuth(t *testing.T) {
	m := &mock{}
	m.push(200, `{"probability":0.9,"engine":"wasm","computation_ms":1.0}`)
	c := aqoe.NewWithTransport("http://localhost:8000", "STARTER-TEST-KEY", m.fn())
	c.Compute(10, 1.0) //nolint:errcheck
	if m.lastAuth != "STARTER-TEST-KEY" {
		t.Errorf("X-License-Key: got %q", m.lastAuth)
	}
}

func TestScreenHappyPath(t *testing.T) {
	m := &mock{}
	m.push(200, `{"hits":5}`)
	c := newClient(m)
	r, err := c.Screen([]string{"CC(=O)O", "c1ccccc1"}, "ACE2", 5)
	if err != nil {
		t.Fatal(err)
	}
	if r.Hits != 5 {
		t.Errorf("hits: got %d", r.Hits)
	}
	if m.lastMethod != "POST" {
		t.Errorf("method: %s", m.lastMethod)
	}
	if !strings.Contains(m.lastURL, "/pharma/screen-smiles") {
		t.Errorf("URL: %s", m.lastURL)
	}
	if !strings.Contains(m.lastBody, "ACE2") {
		t.Error("body missing target protein")
	}
}

func TestAdmetHappyPath(t *testing.T) {
	m := &mock{}
	m.push(200, `{"admet":{}}`)
	c := newClient(m)
	if err := c.Admet("CC(=O)O"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastBody, "CC(=O)O") {
		t.Error("body missing SMILES")
	}
}

func TestHealthDirectURL(t *testing.T) {
	m := &mock{}
	m.push(200, `{"status":"ok"}`)
	c := newClient(m)
	if err := c.Health(); err != nil {
		t.Fatal(err)
	}
	if m.lastURL != "http://localhost:8000/health" {
		t.Errorf("health URL must not contain /api/v1: %s", m.lastURL)
	}
}

func TestCreditsHappyPath(t *testing.T) {
	m := &mock{}
	m.push(200, `{"balance":100.0}`)
	c := newClient(m)
	if _, err := c.Credits(); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/developer/credits") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestBenchmarkHappyPath(t *testing.T) {
	m := &mock{}
	m.push(200, `{"throughput_ops_sec":197000000}`)
	c := newClient(m)
	if _, err := c.Benchmark(); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/benchmark/quick") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestDeveloperCreateKey(t *testing.T) {
	m := &mock{}
	m.push(201, `{"key_id":"k1","key":"aqoe_live_xxx"}`)
	c := newClient(m)
	r, err := c.DeveloperCreateKey("MyKey", "starter", "live")
	if err != nil {
		t.Fatal(err)
	}
	if r.KeyID != "k1" {
		t.Errorf("key_id: got %q", r.KeyID)
	}
	if m.lastMethod != "POST" {
		t.Errorf("method: %s", m.lastMethod)
	}
	if !strings.Contains(m.lastURL, "/developer/keys") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestDeveloperListKeys(t *testing.T) {
	m := &mock{}
	m.push(200, `{"keys":[]}`)
	c := newClient(m)
	if err := c.DeveloperListKeys(); err != nil {
		t.Fatal(err)
	}
	if m.lastMethod != "GET" {
		t.Errorf("method: %s", m.lastMethod)
	}
}

func TestDeveloperRevokeKey(t *testing.T) {
	m := &mock{}
	m.push(200, `{"status":"revoked"}`)
	c := newClient(m)
	if err := c.DeveloperRevokeKey("k1"); err != nil {
		t.Fatal(err)
	}
	if m.lastMethod != "DELETE" {
		t.Errorf("method: %s", m.lastMethod)
	}
	if !strings.Contains(m.lastURL, "/developer/keys/k1") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestDeveloperKeyUsage(t *testing.T) {
	m := &mock{}
	m.push(200, `{"calls":42}`)
	c := newClient(m)
	if err := c.DeveloperKeyUsage("k1"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/developer/keys/k1/usage") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestDeveloperTiers(t *testing.T) {
	m := &mock{}
	m.push(200, `{"tiers":[]}`)
	c := newClient(m)
	if err := c.DeveloperTiers(); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/developer/tiers") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestDeveloperWebhookStats(t *testing.T) {
	m := &mock{}
	m.push(200, `{"total":10}`)
	c := newClient(m)
	if err := c.DeveloperWebhookStats(); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/developer/webhooks/stats") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestDeveloperWebhookEvents(t *testing.T) {
	m := &mock{}
	m.push(200, `{"events":[]}`)
	c := newClient(m)
	if err := c.DeveloperWebhookEvents(5); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/developer/webhooks/events") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestOptimizeLogistics(t *testing.T) {
	m := &mock{}
	m.push(200, `{"result":"ok"}`)
	c := newClient(m)
	if err := c.Optimize(`{"items":1}`, "logistics"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/logistics/optimize") {
		t.Errorf("URL: %s", m.lastURL)
	}
}

func TestRateLimit429(t *testing.T) {
	m := &mock{}
	m.push(429, `{"detail":"rate limit"}`)
	c := newClient(m)
	_, err := c.Compute(10, 1.0)
	ae, ok := err.(*aqoe.AqoeError)
	if !ok || ae.Status != 429 {
		t.Errorf("expected AqoeError{429}, got %v", err)
	}
}

func TestCiteReturnsAPA(t *testing.T) {
	m := &mock{}
	c := newClient(m)
	r := c.Cite()
	if !strings.Contains(r.APA, "Mironov") {
		t.Error("APA missing author")
	}
	if !strings.Contains(r.APA, "2026") {
		t.Error("APA missing year")
	}
	if !strings.Contains(r.BibTeX, "mironov2026absolute") {
		t.Error("BibTeX missing key")
	}
}

func TestVersionConstant(t *testing.T) {
	if !strings.HasPrefix(aqoe.Version, "1.") {
		t.Errorf("Version: got %q", aqoe.Version)
	}
}

func TestScreenEmptyCompoundsError(t *testing.T) {
	m := &mock{}
	c := newClient(m)
	_, err := c.Screen([]string{}, "ACE2", 5)
	if err == nil {
		t.Fatal("expected error for empty compounds slice")
	}
}
