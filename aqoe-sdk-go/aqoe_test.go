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
	// 2026-08-22 fix: this mock used to fake "hits" as a bare integer
	// (`{"hits":5}`), matching the SDK's old, wrong `Hits int` field --
	// the real /pharma/screen-smiles response's "hits" is an array of
	// compound objects (api/routes/pharma.py's ScreenHit). The old mock
	// encoded the same wrong assumption as the bug it should have caught.
	m := &mock{}
	m.push(200, `{"hits":[
		{"id":"c0","smiles":"CC(=O)O","binding_energy_kcal_mol":-7.2,"ic50_nm":1200.5,
		 "pic50":5.92,"drug_potency_class":"MODERATE","qed_score":0.61,"sa_score":2.3,
		 "lipinski_compliant":true,"drug_size_class":"SMALL","oral_bioavailability_class":"HIGH",
		 "selectivity_index":3.1,"herg_risk":"LOW","cyp3a4_risk":"LOW","tpsa_estimate_A2":37.3,
		 "candidate_score":0.58},
		{"id":"c1","smiles":"c1ccccc1","binding_energy_kcal_mol":-5.1,"ic50_nm":9800.0,
		 "pic50":5.01,"drug_potency_class":"WEAK","qed_score":0.42,"sa_score":1.9,
		 "lipinski_compliant":true,"drug_size_class":"SMALL","oral_bioavailability_class":"HIGH",
		 "selectivity_index":1.4,"herg_risk":"LOW","cyp3a4_risk":"MEDIUM","tpsa_estimate_A2":0.0,
		 "candidate_score":0.31}
	]}`)
	c := newClient(m)
	r, err := c.Screen([]string{"CC(=O)O", "c1ccccc1"}, "ACE2", 5)
	if err != nil {
		t.Fatal(err)
	}
	if len(r.Hits) != 2 {
		t.Fatalf("hits: got %d, want 2", len(r.Hits))
	}
	if r.Hits[0].Smiles != "CC(=O)O" {
		t.Errorf("hits[0].Smiles: got %q", r.Hits[0].Smiles)
	}
	if r.Hits[0].CandidateScore != 0.58 {
		t.Errorf("hits[0].CandidateScore: got %v", r.Hits[0].CandidateScore)
	}
	if r.Hits[0].HergRisk != "LOW" {
		t.Errorf("hits[0].HergRisk: got %q", r.Hits[0].HergRisk)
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

// ── Compliance ───────────────────────────────────────────────────────────────

func TestComplianceAssessSendsSystemIDAndDomain(t *testing.T) {
	m := &mock{}
	m.push(200, `{"assessment_id":"a-1"}`)
	c := newClient(m)
	r, err := c.ComplianceAssess("sys-1", "pharma", 1023, true, true, 0.0001, "")
	if err != nil {
		t.Fatal(err)
	}
	if r["assessment_id"] != "a-1" {
		t.Errorf("assessment_id: got %v", r["assessment_id"])
	}
	if !strings.Contains(m.lastURL, "/compliance/article9/assess") {
		t.Errorf("URL: %s", m.lastURL)
	}
	if !strings.Contains(m.lastBody, `"system_id":"sys-1"`) {
		t.Errorf("body missing system_id: %s", m.lastBody)
	}
	if !strings.Contains(m.lastBody, `"domain":"pharma"`) {
		t.Errorf("body missing domain: %s", m.lastBody)
	}
	if strings.Contains(m.lastBody, "description") {
		t.Errorf("body should omit unset description: %s", m.lastBody)
	}
}

func TestComplianceReportAndGapAnalysisUseAssessmentID(t *testing.T) {
	m := &mock{}
	m.push(200, `{"status":"ok"}`)
	c := newClient(m)
	if _, err := c.ComplianceReport("assess-1"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/compliance/article9/report/assess-1") {
		t.Errorf("report URL: %s", m.lastURL)
	}
	m.push(200, `{"status":"ok"}`)
	if _, err := c.ComplianceGapAnalysis("assess-1"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/compliance/article9/gap-analysis/assess-1") {
		t.Errorf("gap-analysis URL: %s", m.lastURL)
	}
}

func TestComplianceDataProvenanceCheckRequiresDomain(t *testing.T) {
	m := &mock{}
	m.push(200, `{"status":"ok"}`)
	c := newClient(m)
	design := "a real, sufficiently long design rationale"
	quality := true
	_, err := c.ComplianceDataProvenanceCheck("ds-1", "pharma", aqoe.DataProvenanceCheckFields{
		DesignChoices:      &design,
		QualityAttestation: &quality,
	})
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastBody, `"dataset_id":"ds-1"`) {
		t.Errorf("body missing dataset_id: %s", m.lastBody)
	}
	if !strings.Contains(m.lastBody, `"domain":"pharma"`) {
		t.Errorf("body missing domain: %s", m.lastBody)
	}
	if !strings.Contains(m.lastBody, `"quality_attestation":true`) {
		t.Errorf("body missing quality_attestation: %s", m.lastBody)
	}
	if strings.Contains(m.lastBody, "collection_origin_and_purpose") {
		t.Errorf("body should omit unset field: %s", m.lastBody)
	}
}

func TestComplianceHumanOversightCheckDefaultsBiometricFalse(t *testing.T) {
	m := &mock{}
	m.push(200, `{"status":"ok"}`)
	c := newClient(m)
	monitoring := "real-time drift monitor"
	_, err := c.ComplianceHumanOversightCheck("sys-1", "pharma", false, aqoe.HumanOversightCheckFields{
		MonitoringAndAnomalyDetection: &monitoring,
	})
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastBody, `"involves_biometric_identification":false`) {
		t.Errorf("body missing biometric flag: %s", m.lastBody)
	}
	if !strings.Contains(m.lastBody, `"monitoring_and_anomaly_detection":"real-time drift monitor"`) {
		t.Errorf("body missing monitoring field: %s", m.lastBody)
	}
}

func TestComplianceEngineConsensusCheckSendsNQubits(t *testing.T) {
	m := &mock{}
	m.push(200, `{"consensus":true}`)
	c := newClient(m)
	if _, err := c.ComplianceEngineConsensusCheck(53); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(m.lastURL, "/compliance/engine-consensus/check") {
		t.Errorf("URL: %s", m.lastURL)
	}
	if !strings.Contains(m.lastBody, `"n_qubits":53`) {
		t.Errorf("body missing n_qubits: %s", m.lastBody)
	}
}
