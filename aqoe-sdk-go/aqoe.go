// Package aqoe provides a Go client for the AQOE API.
// Author: Mironov Mykhailo Viktorovych
// RealityForge Ω-7 MAXIMA | ULTRA-SECRET
//
// No external dependencies — uses only the Go standard library.
// Injectable HTTP transport via HTTPFunc for testing and custom runtimes.
package aqoe

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
)

// Version of this SDK.
const Version = "1.0.0"

const apiEndpoint = "/api/v1"

// HTTPFunc is the injectable HTTP transport.
// Returns (statusCode, responseBody, error); on connection failure return (0, "", err).
type HTTPFunc func(method, url string, headers map[string]string, body string) (int, string, error)

// Client holds AQOE connection settings.
type Client struct {
	BaseURL string
	APIKey  string
	HTTP    HTTPFunc
}

// New creates a Client backed by the default net/http transport.
func New(baseURL, apiKey string) *Client {
	return &Client{BaseURL: baseURL, APIKey: apiKey, HTTP: defaultHTTP}
}

// NewWithTransport creates a Client with a custom HTTP function.
func NewWithTransport(baseURL, apiKey string, fn HTTPFunc) *Client {
	return &Client{BaseURL: baseURL, APIKey: apiKey, HTTP: fn}
}

func defaultHTTP(method, url string, headers map[string]string, body string) (int, string, error) {
	req, err := http.NewRequest(method, url, strings.NewReader(body))
	if err != nil {
		return 0, "", err
	}
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return 0, "", err
	}
	defer resp.Body.Close()
	b, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(b), nil
}

func (c *Client) authHeaders() map[string]string {
	h := map[string]string{"Content-Type": "application/json"}
	if strings.HasPrefix(c.APIKey, "aqoe_") {
		h["Authorization"] = "Bearer " + c.APIKey
	} else {
		h["X-License-Key"] = c.APIKey
	}
	return h
}

func (c *Client) do(method, path, body string) (int, string, error) {
	return c.HTTP(method, c.BaseURL+apiEndpoint+path, c.authHeaders(), body)
}

// AqoeError carries the HTTP status code returned by the API.
type AqoeError struct{ Status int }

func (e *AqoeError) Error() string { return fmt.Sprintf("aqoe: HTTP %d", e.Status) }

// ── Result types ──────────────────────────────────────────────────────────────

// ComputeResult is returned by Compute.
type ComputeResult struct {
	Probability   float64 `json:"probability"`
	Engine        string  `json:"engine"`
	ComputationMs float64 `json:"computation_ms"`
}

// ScreenHit is one compound result from a /pharma/screen-smiles call.
// Field names mirror ScreenHit in api/routes/pharma.py.
type ScreenHit struct {
	ID                       string   `json:"id"`
	Smiles                   string   `json:"smiles"`
	BindingEnergyKcalMol     float64  `json:"binding_energy_kcal_mol"`
	Ic50Nm                   float64  `json:"ic50_nm"`
	Pic50                    float64  `json:"pic50"`
	DrugPotencyClass         string   `json:"drug_potency_class"`
	QedScore                 float64  `json:"qed_score"`
	SaScore                  *float64 `json:"sa_score"`
	LipinskiCompliant        bool     `json:"lipinski_compliant"`
	DrugSizeClass            string   `json:"drug_size_class"`
	OralBioavailabilityClass string   `json:"oral_bioavailability_class"`
	SelectivityIndex         float64  `json:"selectivity_index"`
	HergRisk                 string   `json:"herg_risk"`
	Cyp3a4Risk               string   `json:"cyp3a4_risk"`
	TpsaEstimateA2           float64  `json:"tpsa_estimate_A2"`
	CandidateScore           float64  `json:"candidate_score"`
}

// ScreenResult is returned by Screen.
//
// 2026-08-22 fix: Hits used to be a bare `int`, so json.Unmarshal always
// failed on the real API's array-of-objects response (400+ compounds
// worth of real binding/potency/toxicity data, discarded), silently
// leaving Hits at its zero value 0 because the unmarshal error was
// explicitly ignored (`//nolint:errcheck`) -- every real call through
// this SDK reported zero hits regardless of what the API actually found.
type ScreenResult struct {
	Hits []ScreenHit `json:"hits"`
}

// CreditsResult is returned by Credits.
type CreditsResult struct {
	Balance float64 `json:"balance"`
}

// BenchmarkResult is returned by Benchmark.
type BenchmarkResult struct {
	ThroughputOpsSec float64 `json:"throughput_ops_sec"`
}

// CertifyResult is returned by Certify.
type CertifyResult struct {
	Status          string `json:"status"`
	PipelineTimeMs  float64 `json:"pipeline_time_ms"`
	Engine          string `json:"engine"`
}

// DevKeyResult is returned by DeveloperCreateKey.
type DevKeyResult struct {
	KeyID string `json:"key_id"`
	Key   string `json:"key"`
}

// CiteResult holds APA and BibTeX citation strings.
type CiteResult struct {
	APA    string
	BibTeX string
}

// ── Core API ──────────────────────────────────────────────────────────────────

// Compute calls POST /api/v1/optimize.
func (c *Client) Compute(qubits int, target float64) (*ComputeResult, error) {
	body := fmt.Sprintf(`{"qubits":%d,"target":%g}`, qubits, target)
	status, resp, err := c.do("POST", "/optimize", body)
	if err != nil {
		return nil, err
	}
	if status != 200 {
		return nil, &AqoeError{status}
	}
	var r ComputeResult
	json.Unmarshal([]byte(resp), &r) //nolint:errcheck
	return &r, nil
}

// Screen calls POST /api/v1/pharma/screen-smiles.
func (c *Client) Screen(compounds []string, targetProtein string, topHits int) (*ScreenResult, error) {
	if len(compounds) == 0 {
		return nil, fmt.Errorf("aqoe: compounds must be non-empty")
	}
	quoted := make([]string, len(compounds))
	for i, s := range compounds {
		quoted[i] = `"` + s + `"`
	}
	body := fmt.Sprintf(`{"compounds":[%s],"target_protein":%q,"top_hits":%d}`,
		strings.Join(quoted, ","), targetProtein, topHits)
	status, resp, err := c.do("POST", "/pharma/screen-smiles", body)
	if err != nil {
		return nil, err
	}
	if status != 200 {
		return nil, &AqoeError{status}
	}
	var r ScreenResult
	if err := json.Unmarshal([]byte(resp), &r); err != nil {
		return nil, fmt.Errorf("aqoe: decoding screen response: %w", err)
	}
	return &r, nil
}

// Admet calls POST /api/v1/pharma/admet-smiles.
func (c *Client) Admet(smiles string) error {
	if smiles == "" {
		return fmt.Errorf("aqoe: smiles required")
	}
	body := fmt.Sprintf(`{"smiles":%q}`, smiles)
	status, _, err := c.do("POST", "/pharma/admet-smiles", body)
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// Optimize calls POST /api/v1/{module}/optimize.
func (c *Client) Optimize(problemJSON, module string) error {
	if module == "" {
		module = "logistics"
	}
	body := fmt.Sprintf(`{"problem":%s,"module":%q}`, problemJSON, module)
	status, _, err := c.do("POST", "/"+module+"/optimize", body)
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// Certify calls POST /api/v1/synergy/certified-nas.
// paramBudget must be >= 1000. taskType defaults to "nlp" when empty.
func (c *Client) Certify(paramBudget int, taskType string) (*CertifyResult, error) {
	if paramBudget < 1000 {
		return nil, fmt.Errorf("aqoe: param_budget must be >= 1000")
	}
	if taskType == "" {
		taskType = "nlp"
	}
	body := fmt.Sprintf(`{"param_budget":%d,"task_type":%q,"target":"balanced","eu_ai_act_compliance":true}`,
		paramBudget, taskType)
	status, resp, err := c.do("POST", "/synergy/certified-nas", body)
	if err != nil {
		return nil, err
	}
	if status != 200 {
		return nil, &AqoeError{status}
	}
	var r CertifyResult
	json.Unmarshal([]byte(resp), &r) //nolint:errcheck
	return &r, nil
}

// Health calls GET /health (no /api/v1 prefix).
func (c *Client) Health() error {
	status, _, err := c.HTTP("GET", c.BaseURL+"/health", c.authHeaders(), "")
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// Credits calls GET /api/v1/developer/credits.
func (c *Client) Credits() (*CreditsResult, error) {
	status, resp, err := c.do("GET", "/developer/credits", "")
	if err != nil {
		return nil, err
	}
	if status != 200 {
		return nil, &AqoeError{status}
	}
	var r CreditsResult
	json.Unmarshal([]byte(resp), &r) //nolint:errcheck
	return &r, nil
}

// Benchmark calls GET /api/v1/benchmark/quick.
func (c *Client) Benchmark() (*BenchmarkResult, error) {
	status, resp, err := c.do("GET", "/benchmark/quick", "")
	if err != nil {
		return nil, err
	}
	if status != 200 {
		return nil, &AqoeError{status}
	}
	var r BenchmarkResult
	json.Unmarshal([]byte(resp), &r) //nolint:errcheck
	return &r, nil
}

// ── Developer API ─────────────────────────────────────────────────────────────

// DeveloperCreateKey calls POST /api/v1/developer/keys.
func (c *Client) DeveloperCreateKey(name, tier, environment string) (*DevKeyResult, error) {
	body := fmt.Sprintf(`{"name":%q,"tier":%q,"environment":%q}`, name, tier, environment)
	status, resp, err := c.do("POST", "/developer/keys", body)
	if err != nil {
		return nil, err
	}
	if status != 200 && status != 201 {
		return nil, &AqoeError{status}
	}
	var r DevKeyResult
	json.Unmarshal([]byte(resp), &r) //nolint:errcheck
	return &r, nil
}

// DeveloperListKeys calls GET /api/v1/developer/keys.
func (c *Client) DeveloperListKeys() error {
	status, _, err := c.do("GET", "/developer/keys", "")
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// DeveloperRevokeKey calls DELETE /api/v1/developer/keys/{keyID}.
func (c *Client) DeveloperRevokeKey(keyID string) error {
	status, _, err := c.do("DELETE", "/developer/keys/"+keyID, "")
	if err != nil {
		return err
	}
	if status != 200 && status != 204 {
		return &AqoeError{status}
	}
	return nil
}

// DeveloperKeyUsage calls GET /api/v1/developer/keys/{keyID}/usage.
func (c *Client) DeveloperKeyUsage(keyID string) error {
	status, _, err := c.do("GET", "/developer/keys/"+keyID+"/usage", "")
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// DeveloperTiers calls GET /api/v1/developer/tiers.
func (c *Client) DeveloperTiers() error {
	status, _, err := c.do("GET", "/developer/tiers", "")
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// DeveloperWebhookStats calls GET /api/v1/developer/webhooks/stats.
func (c *Client) DeveloperWebhookStats() error {
	status, _, err := c.do("GET", "/developer/webhooks/stats", "")
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// DeveloperWebhookEvents calls GET /api/v1/developer/webhooks/events?limit=N.
func (c *Client) DeveloperWebhookEvents(limit int) error {
	path := fmt.Sprintf("/developer/webhooks/events?limit=%d", limit)
	status, _, err := c.do("GET", path, "")
	if err != nil {
		return err
	}
	if status != 200 {
		return &AqoeError{status}
	}
	return nil
}

// ── Citation ──────────────────────────────────────────────────────────────────

// Cite returns APA and BibTeX citation strings for the AQOE engine.
func (c *Client) Cite() CiteResult {
	return CiteResult{
		APA: fmt.Sprintf(
			"Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude Amplification Engine [AQOE]. %s/api/v1",
			c.BaseURL,
		),
		BibTeX: strings.Join([]string{
			"@misc{mironov2026absolute,",
			"  author = {Mironov, Mykhailo Viktorovych},",
			"  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},",
			"  year   = {2026}",
			"}",
		}, "\n"),
	}
}
