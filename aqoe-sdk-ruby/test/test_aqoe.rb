# frozen_string_literal: true

require "minitest/autorun"
require_relative "../lib/aqoe"

class TestAqoeClient < Minitest::Test
  BASE = "http://localhost:8000"

  def setup
    @mock_q = []
    @last   = {}
    @mock   = ->(method, url, headers, body) do
      @last = { method: method, url: url,
                auth: headers["Authorization"] || headers["X-License-Key"] || "",
                body: body }
      @mock_q.empty? ? [200, "{}"] : @mock_q.shift
    end
    @c  = Aqoe.new_client(base_url: BASE, api_key: "aqoe_test_key", http_fn: @mock)
    @c2 = Aqoe.new_client(base_url: BASE, api_key: "legacy_key",    http_fn: @mock)
  end

  def push(status, body)
    @mock_q << [status, body]
  end

  # ── Tests ──────────────────────────────────────────────────────────────────

  def test_version
    assert_equal "1.0.0", Aqoe::VERSION
  end

  def test_auth_bearer
    push 200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}'
    @c.compute(1000)
    assert_equal "Bearer aqoe_test_key", @last[:auth]
  end

  def test_auth_x_license_key
    push 200, '{"probability":0.5,"engine":"wasm","computation_ms":2.0}'
    @c2.compute(100)
    assert_equal "legacy_key", @last[:auth]
  end

  def test_compute_result
    push 200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}'
    r = @c.compute(1000)
    assert_in_delta 0.9375,       r[:probability]
    assert_equal   "rust_native", r[:engine]
    assert_in_delta 1.5,          r[:computation_ms]
  end

  def test_compute_error
    push 402, ""
    assert_raises(Aqoe::AqoeError) { @c.compute(100) }
  end

  def test_compute_url
    push 200, '{"probability":0.5,"engine":"wasm","computation_ms":0.8}'
    @c.compute(500)
    assert_includes @last[:url],    "/api/v1/optimize"
    assert_equal    "POST",         @last[:method]
  end

  def test_screen_result
    # 2026-08-22 fix: this mock used to fake "hits" as a bare integer
    # ('{"hits":5}'), matching the SDK's old, wrong `hits:` int key -- the
    # real /pharma/screen-smiles response's "hits" is an array of compound
    # objects, including nested sub-objects (pains_alert), which the old
    # mock never exercised at all.
    push 200, '{"hits":[' \
      '{"id":"c0","smiles":"CC","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},' \
      '{"id":"c1","smiles":"CCO","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}' \
      ']}'
    r = @c.screen(%w[CC CCO c1ccccc1], "EGFR")
    assert_equal 2, r[:hit_count]
    assert_includes r[:hits_json], '"candidate_score":0.58'
    assert_equal "POST", @last[:method]
  end

  def test_screen_empty_error
    assert_raises(ArgumentError) { @c.screen([], "EGFR") }
  end

  def test_admet_success
    push 200, "{}"
    assert_nil @c.admet("CC(=O)O")
    assert_equal "POST", @last[:method]
  end

  def test_admet_empty_error
    assert_raises(ArgumentError) { @c.admet("") }
  end

  def test_health_direct_url
    push 200, "{}"
    @c.health
    assert_equal "#{BASE}/health", @last[:url]
  end

  def test_health_error
    push 503, ""
    assert_raises(Aqoe::AqoeError) { @c.health }
  end

  def test_credits_balance
    push 200, '{"balance":42.5}'
    r = @c.credits
    assert_in_delta 42.5,  r[:balance]
    assert_equal    "GET", @last[:method]
  end

  def test_benchmark_throughput
    push 200, '{"throughput_ops_sec":1234567.0}'
    r = @c.benchmark
    assert_in_delta 1_234_567.0, r[:throughput_ops_sec]
  end

  def test_developer_create_key
    push 201, '{"key_id":"kid1","key":"aqoe_live_xyz"}'
    r = @c.developer_create_key("my-app")
    assert_equal "kid1",          r[:key_id]
    assert_equal "aqoe_live_xyz", r[:key]
    assert_equal "POST",          @last[:method]
  end

  def test_developer_list_keys
    push 200, "{}"
    assert_nil @c.developer_list_keys
    assert_equal "GET", @last[:method]
  end

  def test_developer_revoke_key
    push 204, ""
    assert_nil @c.developer_revoke_key("kid1")
    assert_equal   "DELETE", @last[:method]
    assert_includes @last[:url], "kid1"
  end

  def test_developer_webhook_events
    push 200, "{}"
    assert_nil @c.developer_webhook_events(15)
    assert_includes @last[:url], "limit=15"
  end

  def test_cite_strings
    r = @c.cite
    assert_includes r[:apa],    "Mironov"
    assert_includes r[:bibtex], "mironov2026absolute"
  end

  def test_connection_error
    bad = Aqoe.new_client(base_url: BASE, api_key: "aqoe_key",
                           http_fn: ->(_m, _u, _h, _b) { [0, ""] })
    assert_raises(Aqoe::AqoeError) { bad.compute(100) }
  end

  # ── Compliance ─────────────────────────────────────────────────────────────

  def test_compliance_assess_sends_system_id_and_domain
    push 200, '{"assessment_id":"a-1"}'
    r = @c.compliance_assess(system_id: "sys-1", domain: "pharma")
    assert_includes @last[:url],  "/compliance/article9/assess"
    assert_includes @last[:body], '"system_id":"sys-1"'
    assert_includes @last[:body], '"domain":"pharma"'
    refute_includes @last[:body], "description"
    assert_includes r[:raw_json], "a-1"
  end

  def test_compliance_report_and_gap_analysis_use_assessment_id
    push 200, '{"status":"ok"}'
    @c.compliance_report("assess-1")
    assert_includes @last[:url], "/compliance/article9/report/assess-1"
    push 200, '{"status":"ok"}'
    @c.compliance_gap_analysis("assess-1")
    assert_includes @last[:url], "/compliance/article9/gap-analysis/assess-1"
  end

  def test_compliance_data_provenance_check_requires_domain
    push 200, '{"status":"ok"}'
    @c.compliance_data_provenance_check(
      dataset_id: "ds-1", domain: "pharma",
      extra_fields: { design_choices: "a real, sufficiently long design rationale",
                      quality_attestation: true }
    )
    assert_includes @last[:body], '"dataset_id":"ds-1"'
    assert_includes @last[:body], '"domain":"pharma"'
    assert_includes @last[:body], '"quality_attestation":true'
    refute_includes @last[:body], "collection_origin_and_purpose"
  end

  def test_compliance_human_oversight_check_defaults_biometric_false
    push 200, '{"status":"ok"}'
    @c.compliance_human_oversight_check(
      system_id: "sys-1", domain: "pharma",
      extra_fields: { monitoring_and_anomaly_detection: "real-time drift monitor" }
    )
    assert_includes @last[:body], '"involves_biometric_identification":false'
    assert_includes @last[:body], '"monitoring_and_anomaly_detection":"real-time drift monitor"'
  end

  def test_compliance_engine_consensus_check_sends_n_qubits
    push 200, '{"consensus":true}'
    @c.compliance_engine_consensus_check(53)
    assert_includes @last[:url],  "/compliance/engine-consensus/check"
    assert_includes @last[:body], '"n_qubits":53'
  end
end
